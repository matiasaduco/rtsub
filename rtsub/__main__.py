from __future__ import annotations

import logging
import sys
import traceback
from queue import Queue

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from .audio.base import AudioChunk
from .config import Settings
from .stt.transcriber import Transcriber, Transcript
from .ui.overlay import OverlayWindow
from .ui.settings_dialog import SettingsDialog

logging.basicConfig(level=logging.WARNING, format="[%(name)s] %(message)s")
logger = logging.getLogger("rtsub")
logger.setLevel(logging.DEBUG)


def _make_source(settings: Settings, q: "Queue[AudioChunk]"):
    if settings.source == "discord":
        from .audio.discord_bot import DiscordBotSource

        if not settings.discord_token or not settings.discord_channel_id:
            raise RuntimeError("Discord token y channel ID son obligatorios para la fuente discord.")
        return DiscordBotSource(q, settings.discord_token, settings.discord_channel_id)
    from .audio.loopback import LoopbackSource

    return LoopbackSource(q)


class _ErrorBridge(QObject):
    """Bridges worker-thread error callbacks to the main Qt thread via a signal."""
    error_occurred = pyqtSignal(str, str)

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self._app = app
        self.error_occurred.connect(self._show_and_quit)

    def emit_error(self, title: str, message: str) -> None:
        self.error_occurred.emit(title, message)

    def _show_and_quit(self, title: str, message: str) -> None:
        logger.error(f"{title}: {message}")
        QMessageBox.critical(None, title, message)
        self._app.quit()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    settings = Settings.load()

    dlg = SettingsDialog(settings)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return 0
    dlg.apply_to(settings)
    settings.save()

    overlay = OverlayWindow(font_size=settings.overlay_font_size)
    overlay.show()

    # Pre-import torch on the main thread to avoid DLL conflicts when worker
    # threads import it concurrently with other native libraries (soundcard).
    try:
        import torch  # noqa: F401
    except Exception:
        pass

    err_bridge = _ErrorBridge(app)
    audio_q: "Queue[AudioChunk]" = Queue(maxsize=200)

    def on_transcript(t: Transcript) -> None:
        overlay.push_transcript(t.text, t.speaker)

    def on_transcriber_error(error: Exception) -> None:
        """Callback para errores en el transcriber."""
        msg = f"Transcriber error:\n{error}\n\n{traceback.format_exc()}"
        logger.exception(msg)
        err_bridge.emit_error("rtsub \u2014 Transcriber error", msg)

    def on_audio_error(error: Exception) -> None:
        """Callback para errores en la fuente de audio."""
        msg = f"Audio source error:\n{error}\n\n{traceback.format_exc()}"
        logger.exception(msg)
        err_bridge.emit_error("rtsub \u2014 Audio source error", msg)

    transcriber = Transcriber(audio_q, on_transcript, on_error=on_transcriber_error, language=settings.language, model=settings.model)
    transcriber.start()

    try:
        source = _make_source(settings, audio_q)
        source.on_error = on_audio_error
        source.start()
    except Exception as e:
        err_bridge._show_and_quit("rtsub", f"No se pudo iniciar la fuente de audio:\n{e}")
        transcriber.stop()
        return 1

    app.aboutToQuit.connect(source.stop)
    app.aboutToQuit.connect(transcriber.stop)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
