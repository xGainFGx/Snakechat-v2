# wapipeline/send_msg.py — Envío de mensajes de texto plano
from protobuf import WAMessage
from .transport import is_group, relay_message


async def send_msg(ws, transport, signal_session, to_jid: str, text: str, debug: bool = False) -> str:
    """Envía texto a un chat individual o grupo."""
    wa_msg = WAMessage()
    wa_msg.conversation = text

    msg_id = await relay_message(
        ws=ws,
        transport=transport,
        signal_session=signal_session,
        to_jid=to_jid,
        wa_msg=wa_msg,
        msg_type="text",
        debug=debug,
    )
    destino = "GRUPO" if is_group(to_jid) else "CHAT"
    print(f"[>>> TEXTO ENVIADO ({destino}) a {to_jid}] {text!r} (id={msg_id})")
    return msg_id


async def send_text(ws, transport, signal_session, to_jid: str, text: str, debug: bool = False) -> str:
    return await send_msg(ws, transport, signal_session, to_jid, text, debug)