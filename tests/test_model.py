"""Rendering with the real model: slow, run before a milestone closes (`pytest -m model`)."""

from __future__ import annotations

import pytest
import soundfile

from developer_tags import config, render


@pytest.mark.model
def test_render_default_tags(env, settings):
    count = render.render(settings, progress=lambda line: print(line, flush=True))
    assert count == len(config.DEFAULT_TAGS)
    files = sorted(config.clips_dir().glob("*.wav"))
    assert len(files) == len(config.DEFAULT_TAGS)
    for f in files:
        info = soundfile.info(f)
        seconds = info.frames / info.samplerate
        print(f"{f.name}: {seconds:.1f} s")
        assert seconds > 0.3, f"{f.name} is empty"
    assert render.render(settings) == 0, "a second render has nothing to do"


@pytest.mark.model
def test_end_to_end_push_plays_rendered_clip(env, repo):
    """M0 without ears: setup renders with the real model, a push starts the player on a clip."""
    from conftest import push
    from developer_tags import cli

    assert cli.main(["setup", "--name", "Kaan"]) == 0
    assert push(repo).returncode == 0
    played = env.wait_played(timeout=20)
    assert len(played) == 1
    clip = played[0]
    assert clip.endswith(".wav") and soundfile.info(clip).frames > 0
    assert cli.main(["uninstall"]) == 0
