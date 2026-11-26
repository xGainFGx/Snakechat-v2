# Procesamiento de mensajes entrantes: extracción de texto, ACKs y presentación en consola
import struct
import time

from protobuf import WAMessage
from binary import BinaryNode
from crypto.keys import xeddsa_sign

def extract_text(raw_proto: bytes) -> str | None:
    msg = WAMessage()
    msg.ParseFromString(raw_proto)
    if msg.HasField("conversation"):
        return msg.conversation
    if msg.HasField("extended_text_message") and msg.extended_text_message.HasField("text"):
        return msg.extended_text_message.text
    return None

def print_incoming_message(node: BinaryNode, sender: str, text: str):
    push_name = node.attrs.get("notify", "")
    msg_id = node.attrs.get("id", "")
    label = f"{push_name} ({sender})" if push_name else sender
    print(f"[<<< MENSAJE de {label}] {text!r}  (id={msg_id})")

def build_ack(node: BinaryNode) -> BinaryNode:
    attrs = {
        "id": node.attrs.get("id", ""),
        "to": node.attrs.get("from", "s.whatsapp.net"),
        "class": node.tag,
    }
    if node.tag != "message" and "type" in node.attrs:
        attrs["type"] = node.attrs["type"]
    if "participant" in node.attrs:
        attrs["participant"] = node.attrs["participant"]
    return BinaryNode(tag="ack", attrs=attrs)

def build_retry_receipt(node: BinaryNode, pairing, prekeys) -> BinaryNode:
    msg_id = node.attrs.get("id", "")
    ts = node.attrs.get("t", str(int(time.time())))
    attrs = {"id": msg_id, "to": node.attrs.get("from", ""), "type": "retry", "t": ts}
    if "participant" in node.attrs:
        attrs["participant"] = node.attrs["participant"]

    key_id, key_pub = prekeys.generate_batch(1)[0]
    skey_sig = xeddsa_sign(pairing.ident_priv_bytes, b"\x05" + pairing.skey_pub_bytes)

    keys_children = [
        BinaryNode(tag="type", content=b"\x05"),
        BinaryNode(tag="identity", content=pairing.ident_pub_bytes),
        BinaryNode(tag="key", content=[
            BinaryNode(tag="id", content=struct.pack(">I", key_id)[1:]),
            BinaryNode(tag="value", content=key_pub),
        ]),
        BinaryNode(tag="skey", content=[
            BinaryNode(tag="id", content=struct.pack(">I", 1)[1:]),
            BinaryNode(tag="value", content=pairing.skey_pub_bytes),
            BinaryNode(tag="signature", content=skey_sig),
        ]),
    ]
    if pairing.account_bytes:
        keys_children.append(BinaryNode(tag="device-identity", content=pairing.account_bytes))

    return BinaryNode(
        tag="receipt",
        attrs=attrs,
        content=[
            BinaryNode(tag="retry", attrs={"v": "1", "count": "2", "id": msg_id, "t": ts}),
            BinaryNode(tag="registration", content=struct.pack(">I", pairing.reg_id)),
            BinaryNode(tag="keys", content=keys_children),
        ],
    )
