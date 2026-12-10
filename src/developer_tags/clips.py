"""Clip names (SPEC §4, D39). Shared by render and play; imports nothing heavy."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .config import Settings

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


def expected(settings: Settings) -> list[Clip]:
    """One clip per tag in the tag list, in order, without duplicates."""
    seen: dict[str, Clip] = {}
    for tag in settings.tags:
        style = settings.tag_style(tag)
        file = clip_name(tag.text, settings.name, style, settings.voice)
        text = tag.text.replace("{name}", settings.name)
        seen.setdefault(file, Clip(file, text, style, settings.voice))
    return list(seen.values())
