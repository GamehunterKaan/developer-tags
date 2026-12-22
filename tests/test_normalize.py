"""Clips are normalized to -1 dB peak at render (SPEC §4, D74)."""

from __future__ import annotations

import array
import math
import wave

from developer_tags import config, render


def write_wav(path, peak: float, width: int = 2) -> None:
    full = 2 ** (8 * width - 1) - 1
    samples = [round(peak * full * math.sin(i / 10)) for i in range(2400)]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(width)
        w.setframerate(24000)
        w.writeframes(array.array("h", samples).tobytes() if width == 2 else bytes(2400))


def peak(path) -> float:
    with wave.open(str(path), "rb") as w:
        return max(map(abs, array.array("h", w.readframes(w.getnframes())))) / 32767


def test_quiet_and_loud_clips_end_at_the_same_peak(tmp_path):
    quiet, loud = tmp_path / "q.wav", tmp_path / "l.wav"
    write_wav(quiet, 0.5)
    write_wav(loud, 1.0)
    assert render.normalize(quiet) and render.normalize(loud)
    assert abs(peak(quiet) - render.PEAK) < 0.001
    assert abs(peak(loud) - render.PEAK) < 0.001, "a clip at the maximum comes down to -1 dB"
    assert not render.normalize(quiet), "again: nothing to do"


def test_silence_and_other_formats_are_left_alone(tmp_path):
    silent, eight_bit = tmp_path / "s.wav", tmp_path / "e.wav"
    write_wav(silent, 0.0)
    write_wav(eight_bit, 0.5, width=1)
    before = eight_bit.read_bytes()
    assert not render.normalize(silent)
    assert not render.normalize(eight_bit) and eight_bit.read_bytes() == before


def test_render_normalizes_old_clips_and_skips_broken_ones(env, settings):
    from conftest import write_fake_clips

    paths = write_fake_clips(settings)  # not real WAVs: logged, left alone
    write_wav(paths[0], 0.4)  # a clip rendered before D74
    assert render.render(settings, progress=lambda m: None) == 0, "nothing re-renders"
    assert abs(peak(paths[0]) - render.PEAK) < 0.001
    assert paths[1].read_bytes() == b"RIFF fake"
    assert "normalize:" in config.log_path().read_text(encoding="utf-8")


def test_a_streamed_wav_gets_its_real_length(tmp_path):
    """A WAV written while streaming has 0xFFFFFFFF for its size."""
    for level in (0.5, render.PEAK):
        path = tmp_path / "s.wav"
        write_wav(path, level)
        data = bytearray(path.read_bytes())
        data[4:8] = data[40:44] = b"\xff" * 4
        path.write_bytes(data)
        assert render.normalize(path)
        with wave.open(str(path), "rb") as w:
            assert w.getnframes() == 2400
