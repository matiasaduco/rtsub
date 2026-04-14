# rtsub — Real-time subtitles overlay

Subtítulos en tiempo real sobre cualquier aplicación (Discord, navegador, videollamadas…) usando Whisper local. Pensado como herramienta de accesibilidad para personas que no pueden oír el audio.

Dos fuentes de audio seleccionables:

- **loopback** — captura todo lo que suena en los altavoces del sistema. Funciona con cualquier app, sin integración específica. Sin etiquetas de hablante.
- **discord** — un bot se une a un canal de voz y recibe audio por usuario, permitiendo etiquetar quién habla.

STT: `faster-whisper` local (CPU o CUDA). UI: overlay PyQt6 frameless siempre encima.

## Plataformas soportadas

Funciona en **Windows** y **Linux**. En macOS, `loopback` requiere un dispositivo virtual (BlackHole, Loopback); el modo `discord` funciona sin cambios.

## Instalación

### Linux (Ubuntu/Debian)

```bash
sudo apt install python3-venv python3-pip \
  libportaudio2 libpulse-dev libsndfile1 libopus0

git clone <repo> rtsub && cd rtsub
python3 -m venv .venv && source .venv/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu torch torchaudio
pip install -e .
```

> **Nota:** `libpulse-dev` es necesario porque `soundcard` busca `libpulse.so` sin versión; el paquete runtime solo instala `libpulse.so.0`.

Para GPU NVIDIA, sustituye la línea de torch por la build CUDA que indique https://pytorch.org.

### Windows

1. Instala Python 3.11 o 3.12 desde https://www.python.org/downloads/windows/ marcando *"Add python.exe to PATH"*.
2. En PowerShell:
   ```powershell
   git clone <repo> rtsub
   cd rtsub
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -e .
   ```

Para GPU NVIDIA en Windows, instala antes `torch` con CUDA desde https://pytorch.org.

## Uso

```bash
python -m rtsub
```

Se abrirá un diálogo de configuración:

- **Fuente:** `loopback` o `discord`.
- **Modelo Whisper:** `auto` elige `medium` en GPU, `small` en CPU. Opciones: `tiny`, `base`, `small`, `medium`, `large-v3`.
- **Idioma:** vacío = auto-detect. O código ISO (`es`, `en`, `fr`…). El auto-detect es menos preciso; si sabes el idioma, fíjalo.
- **Discord token/channel ID:** solo si usas la fuente `discord`.

La config se guarda en:
- Windows: `%APPDATA%\rtsub\config.json`
- Linux: `~/.config/rtsub/config.json`

### Configurar el bot de Discord

1. Crea una aplicación en https://discord.com/developers/applications y añade un bot.
2. Activa los privileged intents: **Server Members** y **Message Content** (por defecto no hacen falta, pero el bot necesita los miembros del canal de voz para etiquetar).
3. En OAuth2 → URL Generator, selecciona scopes `bot` y `applications.commands`, y permisos `Connect` + `Speak` + `View Channels`.
4. Invita el bot a tu servidor con la URL generada.
5. En Discord, activa el modo desarrollador (Ajustes → Avanzado), haz clic derecho en el canal de voz y copia su ID.
6. Pega token y channel ID en el diálogo de rtsub.

> **Importante:** Discord prohíbe los self-bots. Un cliente de usuario normal no puede grabar audio; solo los bots oficiales pueden vía la API de voz.

## Arquitectura

```
AudioSource ──PCM 16k──▶ Transcriber ──texto+speaker──▶ OverlayWindow
 (loopback o             (faster-whisper               (PyQt6 frameless
  discord_bot)            + silero-vad)                 always-on-top)
```

Tres hilos desacoplados por colas. El overlay se mueve arrastrándolo y renderiza el texto con contorno estilo subtítulo de película.

## Limitaciones conocidas

- **Fullscreen exclusivo de juegos:** el overlay no se dibuja sobre apps en modo fullscreen exclusivo. Usa modo ventana o borderless.
- **WSL:** el loopback dentro de WSL captura el audio de PulseAudio de WSLg, no el de Windows. Para subtitular apps de Windows, instala rtsub en Python de Windows.
- **Wayland:** `always-on-top` y el posicionamiento global de ventanas está restringido. El overlay funciona, pero su comportamiento puede variar según el compositor.
- **Transcripciones parciales:** actualmente solo se emiten transcripciones finales (al detectar silencio o llenar el buffer de ~6s). Latencia típica: 1–2s en CPU con modelo `small`, <1s en GPU con `medium`.
- **Idiomas mixtos:** si una conversación alterna idiomas, fija uno en la config — el auto-detect por segmento reduce precisión.

## Desarrollo

Layout del paquete:

```
rtsub/
├── __main__.py          # diálogo de config + wiring de componentes
├── config.py            # Settings con load/save
├── audio/
│   ├── base.py          # AudioSource (ABC), AudioChunk
│   ├── loopback.py      # WASAPI (Windows) / monitor source (Linux)
│   └── discord_bot.py   # py-cord voice receive
├── stt/
│   └── transcriber.py   # faster-whisper + silero-vad streaming
└── ui/
    ├── overlay.py       # ventana frameless always-on-top
    └── settings_dialog.py
```
