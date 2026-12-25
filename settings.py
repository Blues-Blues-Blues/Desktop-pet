"""Versioned per-user settings with atomic replacement."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from pet_core import PetMode
from screen_utils import SavedPosition

CHARACTERS = {"comet": "小耳朵", "huling": "壶铃"}
OUTFITS = {"none": "无装扮", "red_scarf": "红围巾",
           "santa_hat": "圣诞帽", "christmas": "圣诞帽和红围巾"}


@dataclass(frozen=True)
class PomodoroSettings:
    focus_minutes: int = 25
    short_break_minutes: int = 5
    long_break_minutes: int = 15


def parse_pomodoro(raw: object) -> PomodoroSettings:
    if not isinstance(raw, dict):
        return PomodoroSettings()
    def minutes(key, limit, default):
        value = raw.get(key)
        return value if type(value) is int and 1 <= value <= limit else default
    short = minutes("short_break_minutes", 30, 5)
    long = minutes("long_break_minutes", 60, 15)
    if long < short:
        short, long = 5, 15
    return PomodoroSettings(minutes("focus_minutes", 90, 25), short, long)


@dataclass(frozen=True)
class PetSettings:
    schema_version: int = 1
    size_percent: int = 100
    mode: PetMode = PetMode.ROAM
    saved_position: SavedPosition | None = None
    outfit: str = "none"
    pomodoro: PomodoroSettings = PomodoroSettings()
    coarse_paws: bool = False
    low_power: bool = False
    opacity_percent: int = 100
    sleep_after_s: int = 120
    character: str = "comet"


def settings_path() -> Path:
    import sys
    if sys.platform=="darwin":
        return Path.home()/"Library/Application Support/LittleComet/settings.json"
    base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    return base / "LittleComet" / "settings.json"


def load_settings(path: Path | None = None) -> PetSettings:
    try:
        data = json.loads((path or settings_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return PetSettings()
    if not isinstance(data, dict):
        return PetSettings()
    version = data.get("schema_version", 1)
    if type(version) is not int or version != 1:
        return PetSettings()
    size = data.get("size_percent")
    if type(size) is not int or size not in (75, 100, 125):
        size = 100
    try:
        mode = PetMode(data.get("mode"))
    except ValueError:
        mode = PetMode.ROAM
    raw_position = data.get("saved_position")
    position = None
    if isinstance(raw_position, dict):
        sid = raw_position.get("screen_id")
        ratio = raw_position.get("horizontal_ratio")
        if isinstance(sid, str) and sid and type(ratio) in (int, float) and 0 <= ratio <= 1:
            position = SavedPosition(sid, float(ratio))
    outfit = data.get("outfit", "none")
    if not isinstance(outfit, str) or outfit not in OUTFITS:
        outfit = "none"
    character = data.get("character")
    if not isinstance(character, str) or character not in CHARACTERS:
        character = "comet"
    opacity=data.get("opacity_percent")
    sleep=data.get("sleep_after_s")
    return PetSettings(1,size,mode,position,outfit,parse_pomodoro(data.get("pomodoro")),
                       data.get("coarse_paws") is True,data.get("low_power") is True,
                       opacity if type(opacity) is int and 40<=opacity<=100 else 100,
                       sleep if type(sleep) is int and sleep in (0,120,300,600) else 120, character)


def save_settings(settings: PetSettings, path: Path | None = None) -> None:
    target = path or settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(settings)
    data["mode"]=settings.mode.value
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent,
                                         prefix=".settings-", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
