from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

AudioSourceKind = Literal["loopback", "discord"]
ModelSize = Literal["auto", "tiny", "base", "small", "medium", "large-v3"]


def _config_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "rtsub"
    return Path.home() / ".config" / "rtsub"


CONFIG_PATH = _config_dir() / "config.json"


@dataclass
class Settings:
    source: AudioSourceKind = "loopback"
    language: str | None = None  # None => auto-detect
    model: ModelSize = "auto"
    discord_token: str = ""
    discord_channel_id: int = 0
    overlay_font_size: int = 34
    overlay_max_chars: int = 140
    hide_hotkey: str = "ctrl+alt+s"

    @classmethod
    def load(cls) -> "Settings":
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
            except Exception:
                pass
        return cls()

    def save(self) -> None:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
