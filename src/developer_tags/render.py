"""The engine: rendering tags into clips with Qwen3-TTS (SPEC §4).

The only module that imports torch."""

from __future__ import annotations

import contextlib
import io
import os
from collections.abc import Callable
from pathlib import Path

from . import clips
from .config import Settings, cache_dir, clips_dir


def missing(settings: Settings) -> list[clips.Clip]:
    folder = clips_dir()
    return [c for c in clips.expected(settings) if not (folder / c.file).exists()]


def remove_unmatched(settings: Settings) -> list[Path]:
    folder = clips_dir()
    if not folder.is_dir():
        return []
    keep = {c.file for c in clips.expected(settings)}
    gone = [p for p in folder.glob("*.wav") if p.name not in keep]
    for p in gone:
        p.unlink()
    return gone


def _load_model():
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")  # D24
    # qwen_tts prints SoX and flash-attn notices on import; they mean nothing here.
    with contextlib.redirect_stdout(io.StringIO()):
        import torch
        from qwen_tts import Qwen3TTSModel

    if torch.cuda.is_available():
        kwargs = {"device_map": "cuda:0", "dtype": torch.bfloat16}
    else:
        kwargs = {"device_map": "cpu", "dtype": torch.float32}  # D39
    from huggingface_hub import snapshot_download

    # Download (or reuse) the model's files at the pinned commit, safetensors only (D25), then load
    # from that folder so the model and its processor come from the same commit.
    local = snapshot_download(
        clips.MODEL_ID,
        revision=clips.MODEL_REVISION,
        allow_patterns=["*.json", "*.txt", "*.safetensors"],
    )
    return Qwen3TTSModel.from_pretrained(local, **kwargs)


def render(settings: Settings, progress: Callable[[str], None] = print) -> int:
    """Render missing clips, delete unmatched ones, clear the stale marker; returns the count."""
    todo = missing(settings)
    if todo:
        import soundfile

        progress(f"loading the voice model ({clips.MODEL_ID}); the first time downloads ~4.3 GB")
        model = _load_model()
        folder = clips_dir()
        folder.mkdir(parents=True, exist_ok=True)
        for i, clip in enumerate(todo, 1):
            progress(f"[{i}/{len(todo)}] {clip.text}")
            wavs, sr = model.generate_custom_voice(
                text=clip.text, language="English", speaker=clip.voice, instruct=clip.style
            )
            tmp = folder / (clip.file + ".tmp")
            soundfile.write(tmp, wavs[0], sr, format="WAV")
            tmp.replace(folder / clip.file)
    remove_unmatched(settings)
    marker = cache_dir() / "stale"
    if marker.exists():
        marker.unlink()
    return len(todo)
