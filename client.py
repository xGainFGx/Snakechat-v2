# Cliente principal SnakeChat: conexión WebSocket, Noise XX y bucle de eventos
import asyncio
import re
import struct
import urllib.request
import zlib
from collections import defaultdict
from typing import Any, Awaitable, Callable

import websockets
from cryptography.hazmat.primitives.asymmetric import x25519

from protobuf import HandshakeMessage
from crypto.keys import generate_x25519_keypair
from crypto.noise import NoiseTransport
from crypto.handshake import NoiseHandshakeState
from crypto.signal import SignalSessionManager
from state import PairingState, PreKeyStore
from binary import BinaryNode, decode_binary_node
from wapipeline.transport import send_node
from wapipeline.send_msg import send_msg, send_text
from wapipeline.reply_msg import reply_msg
from wapipeline.read_msg import read_msg
from wapipeline.typing import send_typing, stop_typing
from wapipeline.react_msg import react_msg
from wapipeline.connection import IncomingMessage, keepalive_loop
from wapipeline.handler import handle_node

WA_WS_URL = "wss://web.whatsapp.com/ws/chat"
WA_ORIGIN = "https://web.whatsapp.com"
WA_HEADER = b"WA\x06\x03"
WA_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
FALLBACK_WA_VERSION = (2, 3000, 1056109635)


class SnakeChatClient:

    def __init__(self, debug: bool = False):
        self.debug = debug
        self.wa_version = self._fetch_latest_wa_version()
        self.pairing = PairingState(self.wa_version)
        self.prekeys = PreKeyStore()
        self.signal: SignalSessionManager | None = None

        self._ws = None
        self._transport: NoiseTransport | None = None
        self._handlers: dict[str, list[Callable[..., Awaitable[Any]]]] = defaultdict(list)
        self._prekey_seq: int = 1

    def on(self, event: str):
        def decorator(func: Callable[..., Awaitable[Any]]):
            self._handlers[event].append(func)
            return func
        return decorator

    async def _emit(self, event: str, *args):
        for handler in self._handlers.get(event, []):
            try:
                await handler(*args)
            except Exception as e:
                print(f"[!] Error en handler de '{event}': {e}")

    @staticmethod
    def _fetch_latest_wa_version() -> tuple[int, int, int]:
        try:
            req = urllib.request.Request(
                "https://web.whatsapp.com/sw.js",
                headers={"User-Agent": WA_USER_AGENT},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                text = resp.read().decode("utf-8", errors="ignore")
            match = re.search(r'"client_revision"\s*:\s*(\d+)', text)
            if match:
                return (2, 3000, int(match.group(1)))
        except Exception:
            pass
        return FALLBACK_WA_VERSION

    @staticmethod
    def _build_frame(payload: bytes, include_header: bool = False) -> bytes:
        length_prefix = struct.pack(">I", len(payload))[1:]
        return (WA_HEADER + length_prefix + payload) if include_header else (length_prefix + payload)

    @staticmethod
    def _unpack_transport(raw_decrypted: bytes) -> bytes:
        if not raw_decrypted:
            return b""
        flags = raw_decrypted[0]
        data = raw_decrypted[1:]
        return zlib.decompress(data) if (flags & 2) else data

    # ------------------------------------------------------------------ #
    #  API pública                                                          #
    # ------------------------------------------------------------------ #

    async def send_node(self, node: BinaryNode):
        """Envía un BinaryNode raw (uso avanzado)."""
        await send_node(self._ws, self._transport, node, self.debug)

    async def send_msg(self, to_jid: str, text: str) -> str:
        """Envía texto a un chat individual o grupo."""
        return await send_msg(self._ws, self._transport, self.signal, to_jid, text, self.debug)

    # Alias de compatibilidad con la versión anterior
    async def send_text(self, to_jid: str, text: str) -> str:
        return await self.send_msg(to_jid, text)

    async def reply_msg(
        self,
        to_jid: str,
        text: str,
        quoted: Any = None,
        *,
        quoted_msg_id: str | None = None,
        quoted_sender: str | None = None,
        quoted_text: str | None = None,
    ) -> str:
        """Responde citando un mensaje (puedes pasar quoted=msg o campos sueltos)."""
        return await reply_msg(
            self._ws,
            self._transport,
            self.signal,
            to_jid,
            text,
            quoted=quoted,
            quoted_msg_id=quoted_msg_id,
            quoted_sender=quoted_sender,
            quoted_text=quoted_text,
            debug=self.debug,
        )

    async def read_msg(
        self,
        target: Any = None,
        sender_jid: str | None = None,
        chat_jid: str | None = None,
        *,
        msg_id: str | None = None,
    ) -> None:
        """Marca uno o varios mensajes como leídos (doble tick azul)."""
        await read_msg(
            self._ws,
            self._transport,
            target=target,
            sender_jid=sender_jid,
            chat_jid=chat_jid,
            debug=self.debug,
            msg_id=msg_id,
        )

    async def send_typing(self, to_jid: str, composing: bool = True) -> None:
        """Muestra el indicador 'escribiendo...' al destinatario."""
        await send_typing(self._ws, self._transport, to_jid, composing, self.debug)

    async def stop_typing(self, to_jid: str) -> None:
        """Oculta el indicador 'escribiendo...'."""
        await stop_typing(self._ws, self._transport, to_jid, self.debug)

    async def react_msg(
        self,
        to_jid: str,
        emoji: str,
        target: Any = None,
        *,
        target_msg_id: str | None = None,
        target_sender: str | None = None,
    ) -> str:
        """Reacciona a un mensaje con un emoji (puedes pasar target=msg o campos sueltos)."""
        return await react_msg(
            self._ws,
            self._transport,
            self.signal,
            to_jid,
            emoji,
            target=target,
            target_msg_id=target_msg_id,
            target_sender=target_sender,
            debug=self.debug,
        )

    # ------------------------------------------------------------------ #
    #  Bucle de conexión                                                    #
    # ------------------------------------------------------------------ #

    async def _connect_once(self) -> bool:
        mode = "LOGIN GUARDADO" if self.pairing.is_registered else "VINCULACIÓN QR"
        print(f"[*] Conectando a WhatsApp [{mode}]...")

        should_reconnect = False
        keepalive_task: asyncio.Task | None = None

        self.signal = SignalSessionManager(
            ident_priv_bytes=self.pairing.ident_priv_bytes,
            ident_pub_bytes=self.pairing.ident_pub_bytes,
            skey_priv_bytes=self.pairing.skey_priv_bytes,
            prekeys=self.prekeys,
        )

        async with websockets.connect(
            WA_WS_URL,
            origin=WA_ORIGIN,
            user_agent_header=WA_USER_AGENT,
            compression=None,
            ping_interval=None,
            ping_timeout=None,
        ) as ws:
            self._ws = ws

            ephemeral_priv, _, ephemeral_pub = generate_x25519_keypair()
            noise = NoiseHandshakeState()
            noise.start(WA_HEADER)
            noise.authenticate(ephemeral_pub)

            hello = HandshakeMessage()
            hello.client_hello.ephemeral = ephemeral_pub
            await ws.send(self._build_frame(hello.SerializeToString(), include_header=True))

            resp = await asyncio.wait_for(ws.recv(), timeout=10)
            if isinstance(resp, str):
                resp = resp.encode("latin-1")

            frame_len = int.from_bytes(resp[:3], "big")
            server_hello = HandshakeMessage()
            server_hello.ParseFromString(resp[3 : 3 + frame_len])
            sh = server_hello.server_hello

            noise.authenticate(sh.ephemeral)
            server_ephemeral_pub = x25519.X25519PublicKey.from_public_bytes(sh.ephemeral)
            noise.mix_key(ephemeral_priv.exchange(server_ephemeral_pub))

            server_static_bytes = noise.decrypt(sh.static)
            server_static_pub = x25519.X25519PublicKey.from_public_bytes(server_static_bytes)
            noise.mix_key(ephemeral_priv.exchange(server_static_pub))
            noise.decrypt(sh.payload)

            enc_static = noise.encrypt(self.pairing.static_pub)
            noise.mix_key(self.pairing.static_priv.exchange(server_ephemeral_pub))
            enc_payload = noise.encrypt(self.pairing.build_client_payload())

            finish_msg = HandshakeMessage()
            finish_msg.client_finish.static = enc_static
            finish_msg.client_finish.payload = enc_payload
            await ws.send(self._build_frame(finish_msg.SerializeToString(), include_header=False))

            self._transport = noise.finish()

            buffer = bytearray()

            try:
                while True:
                    chunk = await asyncio.wait_for(ws.recv(), timeout=90)
                    if isinstance(chunk, str):
                        chunk = chunk.encode("latin-1")
                    buffer.extend(chunk)

                    while len(buffer) >= 3:
                        length = int.from_bytes(buffer[:3], "big")
                        if len(buffer) < 3 + length:
                            break
                        encrypted_frame = bytes(buffer[3 : 3 + length])
                        del buffer[: 3 + length]

                        decrypted = self._transport.decrypt(encrypted_frame)
                        node = decode_binary_node(self._unpack_transport(decrypted))

                        if self.debug:
                            print(f"[<<< RECIBIDO] {node}")
                        await self._emit("node", node)

                        if node.tag == "success":
                            if keepalive_task is None:
                                keepalive_task = asyncio.create_task(
                                    keepalive_loop(ws, self._transport, self.debug)
                                )
                            await self._emit("ready", self.pairing.jid)
                            continue

                        reconnect = await handle_node(node, self)
                        if reconnect:
                            should_reconnect = True
                            return True

            except asyncio.TimeoutError:
                print("[*] Timeout esperando actividad.")
            except websockets.ConnectionClosed as e:
                print(f"[-] Conexión cerrada: {e}")
            finally:
                if keepalive_task is not None:
                    keepalive_task.cancel()
                self._ws = None
                self._transport = None

        return should_reconnect

    async def start(self):
        while True:
            should_reconnect = await self._connect_once()
            if not should_reconnect:
                break
            await asyncio.sleep(1)