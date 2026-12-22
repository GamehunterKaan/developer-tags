"""The platform's real player, on silent clips: it must play the whole clip, even after the hook
and git have exited. Silent on purpose: no test makes a sound."""

from __future__ import annotations

import os
import subprocess
import sys
import time

import numpy as np
import pytest
import soundfile

from conftest import push, write_fake_clips
from developer_tags import clips, config, hook

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or "CI" in os.environ, reason="Windows player, with a sound device"
)


def _player_alive(clip_name: str) -> bool:
    out = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | "
            "% { $_.CommandLine }",
        ],
        capture_output=True,
        text=True,
    ).stdout
    return clip_name in out


def test_real_player_outlives_the_push(env, settings, repo, monkeypatch):
    monkeypatch.delenv("DEVELOPER_TAGS_PLAYER")
    write_fake_clips(settings)
    for c in clips.expected(settings):  # 4 s of silence in every clip
        soundfile.write(config.clips_dir() / c.file, np.zeros(24000 * 4, dtype="float32"), 24000)
    hook.install()
    t = time.monotonic()
    assert push(repo).returncode == 0
    last = (
        (config.cache_dir() / "last").read_text() if (config.cache_dir() / "last").exists() else ""
    )
    end = t + 3
    while not last and time.monotonic() < end:
        time.sleep(0.05)
        p = config.cache_dir() / "last"
        last = p.read_text() if p.exists() else ""
    assert last, "play --from-hook never picked a clip"
    time.sleep(max(0.0, t + 2.0 - time.monotonic()))
    assert _player_alive(last), "the player must still be playing 2 s into a 4 s clip"
