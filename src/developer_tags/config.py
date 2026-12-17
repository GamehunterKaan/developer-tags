"""Settings: folders, reading and writing config.toml (SPEC §6)."""

from __future__ import annotations

import os
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import platformdirs
import tomli_w

APP = "developer-tags"
VERSION = 1

DEFAULT_VOICE = "vivian"
ENGINES = ("qwen", "elevenlabs")  # D69
DEFAULT_ELEVENLABS_MODEL = "eleven_v4"  # D72
DEFAULT_DUCK_LEVEL = 0.3  # other audio while a tag plays (D62)
DEFAULT_STYLE = "Shouting with excitement, hype, like a rap producer tag."
DEFAULT_TAGS = [  # D19, D75
    "{name} on the stack!",
    "{name} made another one!",
    "{name} is cooking again!",
    "{name}, ship it!",
    "Straight from {name}'s keyboard!",
    "Who pushed that? {name} pushed that!",
    "Yo, {name}, you pushing again?",
    "Tests green, {name} on the scene!",
    "It compiles! {name} did that!",
    "Somebody stop {name}!",
    "Make some noise for {name}!",
    "Ladies and gentlemen... {name}!",
    "{name} in the building!",
    "{name} back at it again!",
    "{name} put that on main!",
    "{name} just shipped it!",
    "That's a {name} commit, baby!",
    "{name} with the heat!",
    "{name} going crazy on the keyboard!",
    "Late night push from {name}!",
    "{name} been coding all night!",
    "{name} said ship it, so we ship it!",
    "Straight to production! It's {name}!",
    "Reviewers can't keep up with {name}!",
    "No bugs, just {name}!",
    "{name}, they not ready!",
    "{name} don't miss!",
    "Okay, {name}, I see you!",
    "{name} pushed it, the servers felt it!",
    "First try! {name} didn't even run the tests!",
    "Coffee in, code out. {name}!",
    "{name} turned the repo up!",
    "{name} on the keys!",
    "Merge conflicts fear {name}!",
    "{name} cooked it, git served it!",
    "Ain't no rollback, it's {name}!",
    "{name} on the commit, yeah!",
    "One more for {name}!",
    "Another day, another push from {name}!",
    "Hold up... {name} pushed again!",
]


class SettingsError(Exception):
    """The settings file is missing, unreadable or from an unknown version."""


def config_dir() -> Path:
    # DEVELOPER_TAGS_CONFIG_DIR is a test seam (D40).
    return Path(
        os.environ.get("DEVELOPER_TAGS_CONFIG_DIR")
        or platformdirs.user_config_dir(APP, appauthor=False)
    )


def cache_dir() -> Path:
    # DEVELOPER_TAGS_CACHE_DIR is a test seam (D40).
    return Path(
        os.environ.get("DEVELOPER_TAGS_CACHE_DIR")
        or platformdirs.user_cache_dir(APP, appauthor=False)
    )


def config_path() -> Path:
    return config_dir() / "config.toml"


def clips_dir() -> Path:
    return cache_dir() / "clips"


def log_path() -> Path:
    return cache_dir() / "developer-tags.log"


def log(message: str) -> None:
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")


@dataclass
class Tag:
    text: str
    style: str | None = None


@dataclass
class Settings:
    name: str
    engine: str = "qwen"
    voice: str = DEFAULT_VOICE  # the Qwen speaker
    elevenlabs_voice: str = ""  # an ElevenLabs voice ID, picked at setup (D72)
    elevenlabs_model: str = DEFAULT_ELEVENLABS_MODEL
    style: str = DEFAULT_STYLE
    muted: bool = False
    duck: bool = False  # lower other audio while a tag plays (D61-D63)
    duck_level: float = DEFAULT_DUCK_LEVEL
    volume: float = 1.0  # the tag's own volume, 0.01 to 1 (D73)
    music_only: bool = False  # pushes play only while a media player is playing (D64-D66)
    tags: list[Tag] = field(default_factory=lambda: [Tag(t) for t in DEFAULT_TAGS])
    version: int = VERSION

    def tag_style(self, tag: Tag) -> str:
        return tag.style or self.style


def load(path: Path | None = None) -> Settings:
    path = path or config_path()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise SettingsError(f"no settings at {path}: run developer-tags setup") from e
    except tomllib.TOMLDecodeError as e:
        raise SettingsError(f"{path} is not valid TOML: {e}") from e
    version = data.get("version")
    if version != VERSION:
        raise SettingsError(f"{path} has version {version!r}; this release reads version {VERSION}")
    volume = data.get("volume", 1.0)
    if not isinstance(volume, (int, float)) or not 0.01 <= volume <= 1:
        raise SettingsError(f"{path}: volume {volume!r} must be between 0.01 and 1")
    engine = data.get("engine", "qwen")
    if engine not in ENGINES:
        raise SettingsError(f"{path}: engine {engine!r} is not one of {', '.join(ENGINES)}")
    try:
        tags = [Tag(t["text"], t.get("style")) for t in data.get("tags", [])]
        return Settings(
            name=data["name"],
            engine=engine,
            voice=data.get("voice", DEFAULT_VOICE),
            elevenlabs_voice=data.get("elevenlabs_voice", ""),
            elevenlabs_model=data.get("elevenlabs_model", DEFAULT_ELEVENLABS_MODEL),
            style=data.get("style", DEFAULT_STYLE),
            muted=bool(data.get("muted", False)),
            duck=bool(data.get("duck", False)),
            duck_level=float(data.get("duck_level", DEFAULT_DUCK_LEVEL)),
            volume=float(volume),
            music_only=bool(data.get("music_only", False)),
            tags=tags,
        )
    except (KeyError, TypeError) as e:
        raise SettingsError(f"{path} is missing a required field: {e}") from e


def save(settings: Settings, path: Path | None = None) -> None:
    path = path or config_path()
    tags = []
    for t in settings.tags:
        entry = {"text": t.text}
        if t.style:
            entry["style"] = t.style
        tags.append(entry)
    data = {
        "version": settings.version,
        "name": settings.name,
        "engine": settings.engine,
        "voice": settings.voice,
        "elevenlabs_voice": settings.elevenlabs_voice,
        "elevenlabs_model": settings.elevenlabs_model,
        "style": settings.style,
        "muted": settings.muted,
        "duck": settings.duck,
        "duck_level": settings.duck_level,
        "volume": settings.volume,
        "music_only": settings.music_only,
        "tags": tags,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tomli_w.dumps(data), encoding="utf-8")
