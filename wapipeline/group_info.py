# wapipeline/group_info.py — Consulta completa de metadata y enlace de invitación de grupos (w:g2)
import asyncio
import os
from dataclasses import dataclass, field

from binary import BinaryNode
from .transport import base_jid, is_group, send_node


@dataclass
class GroupParticipant:
    jid: str
    base_jid: str
    role: str = "member"          # "member" | "admin" | "superadmin"
    lid: str | None = None
    phone_number: str | None = None
    phone: str | None = None
    device: str | None = None

    @property
    def is_admin(self) -> bool:
        return self.role in ("admin", "superadmin")


@dataclass
class GroupMetadata:
    jid: str
    subject: str = ""
    subject_owner: str | None = None
    subject_time: int | None = None
    creation: int | None = None
    owner: str | None = None
    desc: str | None = None
    desc_id: str | None = None
    desc_owner: str | None = None
    desc_time: int | None = None
    size: int = 0
    addressing_mode: str | None = None
    announce: bool = False              # True = solo admins pueden enviar mensajes
    restrict: bool = False              # True = solo admins pueden editar info del grupo
    locked: bool = False
    member_add_mode: str | None = None  # "admin_add" | "all_member_add"
    join_approval_mode: bool = False    # True = requiere aprobación de admin para entrar
    ephemeral_duration: int | None = None
    is_community: bool = False
    is_community_announce: bool = False
    linked_parent_jid: str | None = None
    incognito: bool = False
    bot_role: str | None = None         # "superadmin" | "admin" | "member" | None
    invite_code: str | None = None
    invite_link: str | None = None
    participants: list[GroupParticipant] = field(default_factory=list)
    raw_node: BinaryNode | None = None

    @property
    def is_bot_admin(self) -> bool:
        return self.bot_role in ("admin", "superadmin")

    @property
    def admins(self) -> list[GroupParticipant]:
        return [p for p in self.participants if p.is_admin]

    @property
    def superadmins(self) -> list[GroupParticipant]:
        return [p for p in self.participants if p.role == "superadmin"]


def _split_jid_parts(jid: str | None) -> tuple[str | None, str | None, str | None]:
    if not jid or "@" not in jid:
        return None, None, None
    user, server = jid.split("@", 1)
    if ":" in user:
        u_base, dev = user.split(":", 1)
        return u_base, dev, server
    return user, None, server


def _extract_phone(jid: str | None) -> str | None:
    u_base, _, server = _split_jid_parts(jid)
    return u_base if server == "s.whatsapp.net" else None


def parse_group_metadata(
    group_jid: str,
    response_node: BinaryNode,
    my_jids: list[str] | None = None,
) -> GroupMetadata:
    """Parsea un nodo IQ de respuesta w:g2 (<iq><group ...>...</group></iq>) a GroupMetadata."""
    group_node = response_node.get_child("group") if response_node.tag == "iq" else response_node
    if not group_node:
        raise ValueError(f"La respuesta para {group_jid} no contiene un nodo <group>.")

    attrs = group_node.attrs or {}

    def _int_attr(src: dict, name: str) -> int | None:
        val = src.get(name)
        if val is not None and str(val).isdigit():
            return int(val)
        return None

    desc_text: str | None = None
    desc_id: str | None = None
    desc_owner: str | None = None
    desc_time: int | None = None
    desc_node = group_node.get_child("description")
    if desc_node:
        desc_id = desc_node.attrs.get("id")
        desc_owner = desc_node.attrs.get("participant")
        desc_time = _int_attr(desc_node.attrs, "t")
        body_node = desc_node.get_child("body")
        if body_node and isinstance(body_node.content, bytes):
            desc_text = body_node.content.decode("utf-8", errors="replace")
        elif body_node and isinstance(body_node.content, str):
            desc_text = body_node.content
        elif isinstance(desc_node.content, bytes):
            desc_text = desc_node.content.decode("utf-8", errors="replace")
        elif isinstance(desc_node.content, str):
            desc_text = desc_node.content

    ephemeral_sec: int | None = None
    eph_node = group_node.get_child("ephemeral")
    if eph_node:
        ephemeral_sec = _int_attr(eph_node.attrs, "expiration")

    member_add_mode: str | None = None
    mam_node = group_node.get_child("member_add_mode")
    if mam_node:
        if isinstance(mam_node.content, bytes):
            member_add_mode = mam_node.content.decode("utf-8", errors="ignore")
        elif isinstance(mam_node.content, str):
            member_add_mode = mam_node.content

    join_approval = group_node.get_child("membership_approval_mode") is not None

    parent_node = group_node.get_child("linked_parent") or group_node.get_child("parent")
    linked_parent = parent_node.attrs.get("jid") if parent_node else None

    my_base_set = {base_jid(j) for j in (my_jids or []) if j}
    bot_role: str | None = None

    participants: list[GroupParticipant] = []
    for p_node in group_node.get_children("participant"):
        p_attrs = p_node.attrs or {}
        p_jid = p_attrs.get("jid") or p_attrs.get("phone_number") or ""
        if not p_jid:
            continue
        p_base = base_jid(p_jid)
        _, p_dev, _ = _split_jid_parts(p_jid)
        p_type = p_attrs.get("type", "")
        if p_type == "superadmin":
            role = "superadmin"
        elif p_type == "admin":
            role = "admin"
        else:
            role = "member"

        p_lid = p_attrs.get("lid") or (p_base if p_base.endswith("@lid") else None)
        p_pn = p_attrs.get("phone_number") or (p_base if p_base.endswith("@s.whatsapp.net") else None)
        p_phone = _extract_phone(p_pn or p_base)

        candidate_bases = {p_base}
        if p_lid:
            candidate_bases.add(base_jid(p_lid))
        if p_pn:
            candidate_bases.add(base_jid(p_pn))
        if my_base_set & candidate_bases:
            bot_role = role

        participants.append(
            GroupParticipant(
                jid=p_jid,
                base_jid=p_base,
                role=role,
                lid=p_lid,
                phone_number=p_pn,
                phone=p_phone,
                device=p_dev,
            )
        )

    size_val = _int_attr(attrs, "size")
    if size_val is None:
        size_val = len(participants)

    raw_id = attrs.get("id")
    resolved_jid = (
        f"{raw_id}@g.us" if raw_id and "@g.us" not in raw_id else (raw_id or base_jid(group_jid))
    )

    return GroupMetadata(
        jid=resolved_jid,
        subject=attrs.get("subject", ""),
        subject_owner=attrs.get("s_o"),
        subject_time=_int_attr(attrs, "s_t"),
        creation=_int_attr(attrs, "creation"),
        owner=attrs.get("creator"),
        desc=desc_text,
        desc_id=desc_id,
        desc_owner=desc_owner,
        desc_time=desc_time,
        size=size_val,
        addressing_mode=attrs.get("addressing_mode"),
        announce=group_node.get_child("announcement") is not None or attrs.get("announce") == "true",
        restrict=group_node.get_child("locked") is not None or attrs.get("restrict") == "true",
        locked=group_node.get_child("locked") is not None,
        member_add_mode=member_add_mode,
        join_approval_mode=join_approval,
        ephemeral_duration=ephemeral_sec,
        is_community=parent_node is not None or attrs.get("is_community") == "true",
        is_community_announce=attrs.get("is_default_sub_group") == "true"
        or group_node.get_child("default_sub_group") is not None,
        linked_parent_jid=linked_parent,
        incognito=group_node.get_child("incognito") is not None,
        bot_role=bot_role,
        participants=participants,
        raw_node=group_node,
    )


async def _send_iq_and_wait(
    ws,
    transport,
    pending_iqs: dict[str, asyncio.Future],
    iq_node: BinaryNode,
    debug: bool = False,
    timeout: float = 10.0,
) -> BinaryNode:
    iq_id = iq_node.attrs["id"]
    loop = asyncio.get_running_loop()
    fut: asyncio.Future = loop.create_future()
    pending_iqs[iq_id] = fut
    try:
        await send_node(ws, transport, iq_node, debug)
        return await asyncio.wait_for(fut, timeout=timeout)
    finally:
        pending_iqs.pop(iq_id, None)


async def request_group_invite_code(
    ws,
    transport,
    pending_iqs: dict[str, asyncio.Future],
    group_jid: str,
    debug: bool = False,
    timeout: float = 10.0,
) -> str | None:
    """Obtiene el código de invitación del grupo (solo disponible si el bot es admin)."""
    target_group = base_jid(group_jid)
    iq_node = BinaryNode(
        tag="iq",
        attrs={
            "id": "ginv-" + os.urandom(6).hex(),
            "to": target_group,
            "type": "get",
            "xmlns": "w:g2",
        },
        content=[BinaryNode(tag="invite")],
    )
    try:
        resp = await _send_iq_and_wait(ws, transport, pending_iqs, iq_node, debug, timeout)
        if resp.attrs.get("type") == "error":
            return None
        inv_node = resp.get_child("invite")
        if inv_node and inv_node.attrs.get("code"):
            return inv_node.attrs["code"]
    except Exception:
        return None
    return None


async def request_group_info(
    ws,
    transport,
    pending_iqs: dict[str, asyncio.Future],
    group_jid: str,
    my_jids: list[str] | None = None,
    include_invite: bool = True,
    debug: bool = False,
    timeout: float = 10.0,
) -> GroupMetadata:
    """Obtiene la metadata completa de un grupo y, si eres admin, su enlace de invitación."""
    if not ws or not transport:
        raise RuntimeError("No hay conexión activa con WhatsApp.")
    if not is_group(group_jid):
        raise ValueError(f"El JID '{group_jid}' no es un grupo (@g.us).")

    target_group = base_jid(group_jid)
    iq_node = BinaryNode(
        tag="iq",
        attrs={
            "id": "ginfo-" + os.urandom(6).hex(),
            "to": target_group,
            "type": "get",
            "xmlns": "w:g2",
        },
        content=[BinaryNode(tag="query", attrs={"request": "interactive"})],
    )

    response_node = await _send_iq_and_wait(ws, transport, pending_iqs, iq_node, debug, timeout)
    if response_node.attrs.get("type") == "error":
        raise RuntimeError(f"WhatsApp rechazó la consulta del grupo {target_group}: {response_node}")

    meta = parse_group_metadata(target_group, response_node, my_jids=my_jids)

    if include_invite and meta.is_bot_admin:
        code = await request_group_invite_code(ws, transport, pending_iqs, target_group, debug, timeout)
        if code:
            meta.invite_code = code
            meta.invite_link = f"https://chat.whatsapp.com/{code}"

    return meta