# <p align="center">(En Desarrollo) SnakeChat WA 🐍</p> <p align="center"> <img src="src/logo.jpg" width="200px">
</p>

[![Whatsapp](https://img.shields.io/badge/Contacto-WhatsApp-%2322BC18)](https://wa.me/50557418454)
[![Support](https://img.shields.io/badge/Correo%20-Gmail-red)](allstarf123@gmail.com)

SnakeChat es un proyecto de API WebSocket basado en una conexión no oficial de WhatsApp Web, diseñado principalmente para ser utilizado en Python. No requiere tokens ni claves externas para funcionar. Soporta interacciones con WhatsApp Web y es totalmente compatible con WhatsApp Multi-Devices. Al mismo tiempo, se busca que la conexión proporcione la mayoría de las funciones operativas básicas para evitar el uso de varias bibliotecas y dependencias adicionales en tu proyecto.

### Información:
* **SnakeChat no requiere el uso de Selenium u otros navegadores que afecten la velocidad de respuesta, ya que basa su funcionamiento directamente en websockets, lo que genera una interfaz de usuario funcional basado en lenguaje Python. Esto también implica que el proyecto en cuestión que utilice SnakeChat no utilizará más de 1GB de RAM en recursos para su funcionamiento estandar, támbien permitiendo el uso de JID a diferencia de alternativas como Playwright/Puppeteer sino con los métodos mencionados anteriormente.**

### Funciones
| Compatibilidad con | Status | Ejemplo |
|---|:---:|---|
| Multidevice | ✅ | Vinculación MD |
| Chat privado y grupos | ✅ | Funciones disponibles |
| Leer mensajes | ✅ | Función de visto |
| Envío de mensajes de texto | ✅ | Text Message |
| Envío de mensajes de respuesta | ✅ | Reply Message |
| Información de usuario | ✅ | Name, LID, Status, etc. |
| Reacciones de mensajes | ✅ | Con todos los emoji |
| Estado: Escribiendo | ✅ | Simular escritura |
| Mencionar usuarios | ⏭️ | Próximamente... |
| Mencionar grupos | ⏭️ | Próximamente... |
| Enviar media (imagen/audio/documentos) | ⏭️ | Próximamente... |
| Enviar stickers (imagen/GIF) | ⏭️ | Próximamente... |
| Enviar video | ⏭️ | Próximamente... |
| Leer información de grupo | ⏭️ | Próximamente... |
| Leer eventos en tiempo real de grupo | ⏭️ | Próximamente... |
| Modificar grupos/participantes | ⏭️ | Próximamente... |
| Crear encuestas | ⏭️ | Próximamente... |
| Enviar botones | ⏭️ | Próximamente... |
| Enviar listas | ⏭️ | Próximamente... |
| Enviar contactos | ⏭️ | Próximamente... |


### Ejemplo de uso:
**Envio de mensajes:**
```python
await client.send_msg(chat_jid, "¡Hola Mundo!")
```
**Envio de respuesta de mensajes:**
```python
await client.reply_msg(chat_jid, "¡Hola Mundo!", quoted=umsg)
```
**Lectura de mensajess:**
```python
await client.read_msg(umsg)
```
**Reacción de mensajes:**
```python
await client.react_msg(chat_jid, "👍", target=umsg)
```

### Disclaimer 
Este proyecto no está afiliado, asociado, autorizado ni respaldado oficialmente por WhatsApp o sus empresas afiliadas. El sitio web oficial se encuentra en [whatsapp.com](https://www.whatsapp.com/).
"WhatsApp" y todas las marcas, logotipos e imágenes relacionadas son propiedad de sus respectivos titulares.
SnakeChat utiliza métodos de conexión no oficiales basados en WhatsApp Web. Su uso puede implicar riesgos, incluyendo restricciones o bloqueos temporales o permanentes de tu cuenta. No se garantiza un funcionamiento continuo ni la ausencia de consecuencias por parte de WhatsApp.
El uso de este proyecto es bajo tu propia responsabilidad. Los desarrolladores no se hacen responsables de posibles bloqueos, suspensiones o daños derivados de su utilización. Se recomienda utilizarlo de forma responsable y revisar los [Términos de servicio de WhatsApp](https://www.whatsapp.com/legal/terms-of-service/).

### Runea el ejemplo:
**Ver scripts de ejemplo: <a href="https://github.com/ToxiPain/snakechat/src/example/example.py">Examples</a>**
