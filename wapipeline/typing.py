# wapipeline/typing.py — Indicador de escritura ("escribiendo..." / pausa)
from binary import BinaryNode
from .transport import base_jid, is_group, send_node


async def send_typing(
    ws,
    transport,
    to_jid: str,
    composing: bool = True,
    debug: bool = False,
) -> None:
    """Muestra u oculta el indicador 'escribiendo...' en la conversación."""
    group = is_group(to_jid)
    state_tag = "composing" if composing else "paused"

    node = BinaryNode(
        tag="chatstate",
        attrs={"to": base_jid(to_jid)},
        content=[BinaryNode(tag=state_tag)],
    )
    await send_node(ws, transport, node, debug)
    estado = "ESCRIBIENDO" if composing else "PAUSADO"
    destino = "GRUPO" if group else "CHAT"
    print(f"[>>> TYPING ({destino})] {estado} → {to_jid}")


async def stop_typing(ws, transport, to_jid: str, debug: bool = False) -> None:
    """Atajo para cancelar el indicador de escritura."""
    await send_typing(ws, transport, to_jid, composing=False, debug=debug)