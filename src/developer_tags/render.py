"""Rendering tags into clips with the chosen engine (SPEC §4): Qwen3-TTS locally, or ElevenLabs
(elevenlabs.py, D69). The only module that imports torch, and only for the Qwen engine."""

from __future__ import annotations

import array
import contextlib
import io
import os
import sys
import wave
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from . import clips
from .config import ENGINES, Settings, cache_dir, clips_dir, log

PEAK = 0.891  # every clip's loudest sample: -1 dB below the maximum (D74)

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
    """Delete clips no tag uses and what an interrupted render left. The other engine's clips stay:
    going back to ElevenLabs must not cost its credits again."""
    folder = clips_dir()
    if not folder.is_dir():
        return []
    keep = {c.file for e in ENGINES for c in clips.expected(replace(settings, engine=e))}
    gone = [p for p in folder.glob("*.wav") if p.name not in keep] + [*folder.glob("*.tmp")]
    for p in gone:
        p.unlink()
    return gone


def normalize(path: Path) -> bool:
    """Scale a 16-bit PCM WAV so its peak sits at PEAK (D74); returns whether it changed.

    Already normalized clips are left alone, so running it again is harmless.
    """
    with wave.open(str(path), "rb") as w:
        params = w.getparams()
        frames = w.readframes(params.nframes)
    if params.sampwidth != 2:
        return False
    samples = array.array("h", frames)
    if sys.byteorder == "big":
        samples.byteswap()
    peak = max(map(abs, samples), default=0)
    gain = PEAK * 32767 / peak if peak else 1.0
    # A WAV written while streaming doesn't know its length: its header gives a made-up one.
    count = len(samples) // params.nchannels
    if abs(gain - 1) < 0.01 and count == params.nframes:
        return False
    samples = array.array("h", (max(-32768, min(32767, round(s * gain))) for s in samples))
    if sys.byteorder == "big":
        samples.byteswap()
    tmp = path.with_name(path.name + ".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setparams(params._replace(nframes=count))
        w.writeframes(samples.tobytes())
    tmp.replace(path)
    return True


def normalize_all() -> int:
    """Normalize every clip in the folder, including ones rendered before D74."""
    changed = 0
    for path in sorted(clips_dir().glob("*.wav")) if clips_dir().is_dir() else []:
        try:
            changed += normalize(path)
        except (wave.Error, EOFError, OSError) as e:
            log(f"normalize: {path.name}: {type(e).__name__}: {e}")
    return changed


@contextlib.contextmanager
def _quiet():
    """Hide what's printed inside: sys.stdout, sys.stderr, and the process's own stderr, which a
    child process such as the shell writes to directly."""
    sys.stdout.flush()
    sys.stderr.flush()
    saved = os.dup(2)
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, 2)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            yield
    finally:
        os.dup2(saved, 2)
        os.close(saved)
        os.close(devnull)


def _load_model():
    import torch
    from qwen_tts import Qwen3TTSModel
    from transformers.utils import logging as transformers_logging

    # Without this, every clip logs "Setting `pad_token_id` to `eos_token_id`".
    transformers_logging.set_verbosity_error()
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
    # Before the first import that brings in huggingface_hub, which reads it only then (D24).
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        # qwen_tts prints flash-attn and SoX notices on import, and its sox package runs
        # `sox -h` through the shell, which complains on stderr; they mean nothing here.
        with _quiet():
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
    normalized = normalize_all()
    if normalized:
        progress(f"evened out the loudness of {normalized} clip(s)")
    marker = cache_dir() / "stale"
    if marker.exists():
        marker.unlink()
    return len(todo)
