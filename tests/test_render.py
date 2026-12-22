"""Rendering keeps the engine's own noise out of the user's terminal (SPEC §4)."""

from __future__ import annotations

import subprocess
import sys

import pytest

from conftest import write_fake_clips
from developer_tags import config, render


def test_quiet_hides_prints_and_a_childs_stderr(capfd):
    with render._quiet():
        print("flash-attn notice")
        print("SoX could not be found!", file=sys.stderr)
        # Like the sox package's os.popen('sox -h'): stdout piped, stderr inherited.
        subprocess.run(
            [sys.executable, "-c", "import sys; sys.stderr.write('not recognized\\n')"],
            stdout=subprocess.PIPE,
            check=True,
        )
    print("after")
    out, err = capfd.readouterr()
    assert out == "after\n"
    assert err == ""


def test_telemetry_is_off_before_the_engine_is_imported(env, monkeypatch, tmp_path):
    """huggingface_hub reads the switch once, when qwen_tts first imports it (D24)."""
    monkeypatch.setenv("HF_HUB_DISABLE_TELEMETRY", "0")
    seen = tmp_path / "seen.txt"
    (tmp_path / "qwen_tts.py").write_text(
        "import os\n"
        f"open({str(seen)!r}, 'w').write(os.environ['HF_HUB_DISABLE_TELEMETRY'])\n"
        "raise ImportError\n"
    )
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delitem(sys.modules, "qwen_tts", raising=False)
    with pytest.raises(render.RenderError):
        render._qwen_writer(print)
    assert seen.read_text() == "1"


def test_render_clears_what_an_interrupted_one_left(env, settings):
    write_fake_clips(settings)
    left = config.clips_dir() / "x.wav.tmp"
    left.write_bytes(b"half")
    render.render(settings, progress=lambda m: None)
    assert not left.exists()
