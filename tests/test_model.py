"""Rendering with the real model: slow, run before a milestone closes (`pytest -m model`)."""

from __future__ import annotations

import pytest
import soundfile

from developer_tags import config, render


@pytest.mark.model
def test_render_default_tags(env, settings):
    count = render.render(settings, progress=lambda line: print(line, flush=True))
    assert count == 10
    files = sorted(config.clips_dir().glob("*.wav"))
    assert len(files) == 10
    for f in files:
        info = soundfile.info(f)
        seconds = info.frames / info.samplerate
        print(f"{f.name}: {seconds:.1f} s")
        assert seconds > 0.3, f"{f.name} is empty"
    assert render.render(settings) == 0, "a second render has nothing to do"
