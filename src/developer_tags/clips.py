"""Clip names (SPEC §4, D39). Shared by render and play; imports nothing heavy."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .config import DEFAULT_STYLE, Settings

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
# Pinned commit of MODEL_ID on Hugging Face (D25, D39), current on 2026-12-10.
MODEL_REVISION = "0c0e3051f131929182e2c023b9537f8b1c68adfe"


@dataclass(frozen=True)
class Clip:
    file: str  # file name inside the clips folder
    text: str  # the tag with the name filled in
    style: str
    voice: str


def clip_name(text: str, name: str, style: str, voice: str, revision: str = MODEL_REVISION) -> str:
    key = json.dumps([text, name, style, voice, revision], ensure_ascii=False)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:20] + ".wav"


def audio_tag(style: str) -> str:
    """A style as an ElevenLabs audio tag in front of the line (D72)."""
    if style == DEFAULT_STYLE:
        return "[excited] [shouting]"
    return style if style.startswith("[") else f"[{style}]"


def expected(settings: Settings) -> list[Clip]:
    """One clip per tag in the tag list, in order, without duplicates.

    Names depend on the engine (D69): Qwen names are unchanged from 0.1.0; ElevenLabs names add the
    engine and model in place of Qwen's model revision, so switching either re-renders.
    """
    seen: dict[str, Clip] = {}
    eleven = settings.engine == "elevenlabs"
    voice = settings.elevenlabs_voice if eleven else settings.voice
    revision = f"elevenlabs:{settings.elevenlabs_model}" if eleven else MODEL_REVISION
    for tag in settings.tags:
        style = settings.tag_style(tag)
        if eleven:
            style = audio_tag(style)
        file = clip_name(tag.text, settings.name, style, voice, revision)
        text = tag.text.replace("{name}", settings.name)
        seen.setdefault(file, Clip(file, text, style, voice))
    return list(seen.values())
