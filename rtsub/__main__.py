from __future__ import annotations

import sys
from queue import Queue

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from .audio.base import AudioChunk
from .config import Settings
from .stt.transcriber import Transcriber, Transcript
from .ui.overlay import OverlayWindow
from .ui.settings_dialog import SettingsDialog


def _make_source(settings: Settings, q: "Queue[AudioChunk]"):
    if settings.source == "discord":
        from .audio.discord_bot import DiscordBotSource

        if not settings.discord_token or not settings.discord_channel_id:
            raise RuntimeError("Discord token y channel ID son obligatorios para la fuente discord.")
        return DiscordBotSource(q, settings.discord_token, settings.discord_channel_id)
    from .audio.loopback import LoopbackSource

    return LoopbackSource(q)


def main() -> int:
    app = QApplication(sys.argv)
    settings = Settings.load()

    dlg = SettingsDialog(settings)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return 0
    dlg.apply_to(settings)
    settings.save()

    overlay = OverlayWindow(font_size=settings.overlay_font_size)
    overlay.show()

    audio_q: "Queue[AudioChunk]" = Queue(maxsize=200)

    def on_transcript(t: Transcript) -> None:
        overlay.push_transcript(t.text, t.speaker)

    transcriber = Transcriber(audio_q, on_transcript, language=settings.language, model=settings.model)
    transcriber.start()

    try:
        source = _make_source(settings, audio_q)
        source.start()
    except Exception as e:
        QMessageBox.critical(None, "rtsub", f"No se pudo iniciar la fuente de audio:\n{e}")
        transcriber.stop()
        return 1

    app.aboutToQuit.connect(source.stop)
    app.aboutToQuit.connect(transcriber.stop)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
