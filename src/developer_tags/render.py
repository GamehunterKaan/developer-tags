"""Rendering tags into clips with the chosen engine (SPEC §4): Qwen3-TTS locally, or ElevenLabs
(elevenlabs.py, D69). The only module that imports torch, and only for the Qwen engine."""

from __future__ import annotations

import contextlib
import io
import os
from collections.abc import Callable
from pathlib import Path

from . import clips
from .config import Settings, cache_dir, clips_dir

QWEN_EXTRA = 'pipx install --force "developer-tags[qwen]"'


class RenderError(Exception):
    """The engine can't render: missing packages, no key, or a refused request."""


def qwen_installed() -> bool:
    """Whether the qwen extra is installed, without importing it (that loads PyTorch)."""
    from importlib.util import find_spec

    try:
        return find_spec("qwen_tts") is not None
    except ValueError:
        return False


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


def _qwen_writer(progress: Callable[[str], None]) -> Callable[[clips.Clip, Path], None]:
    try:
        import qwen_tts  # noqa: F401
        import soundfile
        import torch  # noqa: F401
    except ImportError as e:
        raise RenderError(f"the local voice needs the qwen extra (D71): {QWEN_EXTRA}") from e
    progress(f"loading the voice model ({clips.MODEL_ID}); the first time downloads ~4.3 GB")
    model = _load_model()

    def write(clip: clips.Clip, path: Path) -> None:
        wavs, sr = model.generate_custom_voice(
            text=clip.text, language="English", speaker=clip.voice, instruct=clip.style
        )
        soundfile.write(path, wavs[0], sr, format="WAV")

    return write


def render(settings: Settings, progress: Callable[[str], None] = print) -> int:
    """Render missing clips, delete unmatched ones, clear the stale marker; returns the count."""
    todo = missing(settings)
    if todo:
        if settings.engine == "elevenlabs":
            from . import elevenlabs

            write = elevenlabs.writer(settings)
            progress(f"rendering with ElevenLabs ({settings.elevenlabs_model})")
        else:
            write = _qwen_writer(progress)
        folder = clips_dir()
        folder.mkdir(parents=True, exist_ok=True)
        for i, clip in enumerate(todo, 1):
            progress(f"[{i}/{len(todo)}] {clip.text}")
            tmp = folder / (clip.file + ".tmp")
            write(clip, tmp)
            tmp.replace(folder / clip.file)
    remove_unmatched(settings)
    marker = cache_dir() / "stale"
    if marker.exists():
        marker.unlink()
    return len(todo)
