# Ejemplo completo: funciones de SnakeChat
# Demuestra: send_msg, reply_msg, read_msg, typing, react_msg + info de umsg
# Funciona en chat individual (@s.whatsapp.net) y grupos (@g.us)
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from client import SnakeChatClient
from wapipeline.connection import IncomingMessage

client = SnakeChatClient(debug=False)


@client.on("ready")
async def on_ready(jid: str):
    print("\n" + "=" * 60)
    print(f"[+] SnakeChat listo y conectado como: {jid}")
    print("=" * 60 + "\n")


@client.on("message")
async def on_message(umsg: IncomingMessage):
    umsg_name = umsg.push_name or umsg.sender
    chat_jid = umsg.chat_jid          # grupo (@g.us) o JID del remitente
    tipo = "[GRUPO]" if umsg.is_group else "[CHAT]"

    print(f"{tipo} {umsg_name} ({umsg.sender}): {umsg.text}")

    if not umsg.text:
        return

    cmd = umsg.text.strip().lower()

    # ── !msg ─────────────────────────────────────────────────────────────────
    if cmd == "!msg":
        await client.send_msg(chat_jid, "¡Hola Mundo desde Snakechat! 🐍")

    # ── !reply ───────────────────────────────────────────────────────────────
    elif cmd == "!reply":
        await client.reply_msg(chat_jid, "¡Te estoy respondiendo con quote! 💬", quoted=umsg)

    # ── !read ────────────────────────────────────────────────────────────────
    elif cmd == "!read":
        await client.read_msg(umsg)

    # ── !typing ──────────────────────────────────────────────────────────────
    elif cmd == "!typing":
        await client.send_typing(chat_jid)
        await asyncio.sleep(3)
        await client.stop_typing(chat_jid)

    # ── !react ───────────────────────────────────────────────────────────────
    elif cmd == "!react":
        await client.react_msg(chat_jid, "👍", target=umsg)

    # ── !emoji <emoji> ───────────────────────────────────────────────────────
    elif cmd.startswith("!emoji "):
        emoji = umsg.text.strip()[7:].strip()
        if emoji:
            await client.react_msg(chat_jid, emoji, target=umsg)

    # ── !info ────────────────────────────────────────────────────────────────
    elif cmd == "!info":
        info_text = (
            "ℹ️ *Información del usuario y mensaje*\n\n"
            f"• *Nombre:* {umsg.push_name or 'No disponible'}\n"
            f"• *Sender:* {umsg.sender}\n"
            f"• *Sender base:* {umsg.sender_base}\n"
            f"• *Chat JID:* {umsg.chat_jid}\n"
            f"• *Es grupo:* {'Sí' if umsg.is_group else 'No'}\n"
            f"• *LID:* {umsg.lid or 'No disponible'}\n"
            f"• *JID (PN):* {umsg.jid or 'No disponible'}\n"
            f"• *Teléfono:* {umsg.phone or 'No disponible'}\n"
            f"• *Dispositivo:* {umsg.device or 'Principal'}\n"
            f"• *Modo:* {umsg.addressing_mode or 'No especificado'}\n"
            f"• *ID Mensaje:* {umsg.id}"
        )
        await client.send_msg(chat_jid, info_text)

    # ── !help ────────────────────────────────────────────────────────────────
    elif cmd == "!help":
        help_text = (
            "🐍 *SnakeChat – Comandos disponibles*\n\n"
            "• !msg       → mensaje de prueba\n"
            "• !reply     → reply citando tu mensaje\n"
            "• !read      → marcar tu mensaje como leído\n"
            "• !typing    → mostrar 'escribiendo...' 3 s\n"
            "• !react     → reaccionar con 👍\n"
            "• !emoji ❤️  → reaccionar con tu emoji elegido\n"
            "• !info      → mostrar datos de tu mensaje y perfil\n"
            "• !help      → este menú"
        )
        await client.send_msg(chat_jid, help_text)


if __name__ == "__main__":
    asyncio.run(client.start())