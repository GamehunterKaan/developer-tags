"""The ElevenLabs engine and the engine choice (SPEC §4, D69-D72), against a fake API."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.request
from http.client import RemoteDisconnected

import pytest

from developer_tags import cli, clips, config, elevenlabs, render


class FakeAPI:
    """Answers urlopen like ElevenLabs: two pages of voices, WAV bytes for speech."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, dict | None, str | None]] = []

    def __call__(self, req: urllib.request.Request, timeout=None):
        body = json.loads(req.data) if req.data else None
        self.requests.append((req.full_url, body, req.get_header("Xi-api-key")))
        if req.full_url.endswith("/v1/models"):
            models = [{"model_id": "eleven_v4", "can_do_text_to_speech": True},
                      {"model_id": "eleven_v3", "can_do_text_to_speech": True}]  # fmt: skip
            return io.BytesIO(json.dumps(models).encode())
        if "/v2/voices" in req.full_url:
            if "next_page_token" in req.full_url:
                page = {"voices": [{"voice_id": "v2", "name": "Sam"}], "has_more": False}
            else:
                page = {"voices": [{"voice_id": "v1", "name": "Rae"}], "has_more": True,
                        "next_page_token": "t"}  # fmt: skip
            return io.BytesIO(json.dumps(page).encode())
        return io.BytesIO(b"RIFF fake wav")


@pytest.fixture
def api(env, monkeypatch):
    fake = FakeAPI()
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    return fake


def test_qwen_clip_names_are_unchanged(env):
    s = config.Settings(name="Kaan")
    first = clips.expected(s)[0]
    assert first.file == clips.clip_name(
        "{name} on the stack!", "Kaan", config.DEFAULT_STYLE, "vivian"
    ), "0.1.0's clips stay valid (D69)"


def test_elevenlabs_clip_names_follow_engine_voice_and_model(env):
    s = config.Settings(name="Kaan", engine="elevenlabs", elevenlabs_voice="v1")
    names = {c.file for c in clips.expected(s)}
    assert names.isdisjoint(c.file for c in clips.expected(config.Settings(name="Kaan")))
    s.elevenlabs_model = "eleven_v3"
    assert names.isdisjoint(c.file for c in clips.expected(s)), "a model change re-renders"


def test_audio_tag():
    assert clips.audio_tag(config.DEFAULT_STYLE) == "[excited] [shouting]"
    assert clips.audio_tag("[whispers]") == "[whispers]"
    assert clips.audio_tag("Proud and smug") == "[Proud and smug]"


def test_render_with_elevenlabs(env, api):
    s = config.Settings(name="Kaan", engine="elevenlabs", elevenlabs_voice="v1")
    config.save(s)
    assert render.render(s, progress=lambda m: None) == len(config.DEFAULT_TAGS)
    assert sorted(p.name for p in config.clips_dir().glob("*.wav")) == sorted(
        c.file for c in clips.expected(s)
    )
    url, body, key = api.requests[0]
    assert url == f"{elevenlabs.API}/v1/text-to-speech/v1?output_format=wav_24000"
    assert body == {"text": "[excited] [shouting] Kaan on the stack!", "model_id": "eleven_v4"}
    assert key == "test-key"


def _nothing_changed(env) -> bool:
    hooks_path = subprocess.run(
        ["git", "config", "--global", "--get", "core.hooksPath"], capture_output=True, text=True
    ).stdout.strip()
    return not config.config_path().exists() and not hooks_path


def test_setup_without_key_changes_nothing(env, monkeypatch, capsys):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    args = ["setup", "--name", "Kaan", "--engine", "elevenlabs", "--elevenlabs-voice", "v1"]
    assert cli.main(args) == 1
    assert "ELEVENLABS_API_KEY" in capsys.readouterr().err
    assert _nothing_changed(env)


def test_setup_qwen_without_the_extra_changes_nothing(env, monkeypatch, capsys):
    monkeypatch.setattr(render, "qwen_installed", lambda: False)
    assert cli.main(["setup", "--name", "Kaan", "--engine", "qwen"]) == 1
    assert "developer-tags[qwen]" in capsys.readouterr().err
    assert _nothing_changed(env)


def test_setup_refuses_a_model_the_account_lacks(env, api, capsys):
    config.save(config.Settings(name="Kaan", elevenlabs_model="eleven_v9"))
    args = ["setup", "--name", "Kaan", "--engine", "elevenlabs", "--elevenlabs-voice", "v1"]
    assert cli.main(args) == 1
    assert "eleven_v4, eleven_v3" in capsys.readouterr().err


def test_render_without_key_fails_clearly(env, monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    s = config.Settings(name="Kaan", engine="elevenlabs", elevenlabs_voice="v1")
    with pytest.raises(elevenlabs.ElevenLabsError, match="ELEVENLABS_API_KEY"):
        render.render(s)


def test_voices_reads_every_page(api):
    assert elevenlabs.voices("test-key") == [("v1", "Rae"), ("v2", "Sam")]


def test_setup_with_elevenlabs_flags(env, api):
    assert cli.main(["setup", "--name", "Kaan", "--engine", "elevenlabs",
                     "--elevenlabs-voice", "v2"]) == 0  # fmt: skip
    s = config.load()
    assert (s.engine, s.elevenlabs_voice) == ("elevenlabs", "v2")
    assert len(list(config.clips_dir().glob("*.wav"))) == len(config.DEFAULT_TAGS)


def test_setup_elevenlabs_without_voice_saves_nothing(env, api, capsys):
    assert cli.main(["setup", "--name", "Kaan", "--engine", "elevenlabs"]) == 1
    assert "--elevenlabs-voice" in capsys.readouterr().err
    assert _nothing_changed(env)


def test_qwen_without_the_extra_names_the_install_line(env, monkeypatch):
    monkeypatch.setitem(sys.modules, "qwen_tts", None)  # importing it now fails
    with pytest.raises(render.RenderError, match=r"developer-tags\[qwen\]"):
        render.render(config.Settings(name="Kaan"))


def test_unknown_engine_is_refused(env):
    config.save(config.Settings(name="Kaan"))
    text = config.config_path().read_text(encoding="utf-8")
    config.config_path().write_text(text.replace('engine = "qwen"', 'engine = "x"'))
    with pytest.raises(config.SettingsError, match="engine"):
        config.load()


@pytest.mark.parametrize("error", [TimeoutError("timed out"), RemoteDisconnected("closed")])
def test_a_lost_connection_is_a_clear_error(env, monkeypatch, error):
    def urlopen(req, timeout=None):
        raise error

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(elevenlabs.ElevenLabsError, match="can't reach ElevenLabs"):
        elevenlabs.voices("test-key")


def test_switching_engine_keeps_the_paid_clips(env, api, monkeypatch):
    s = config.Settings(name="Kaan", engine="elevenlabs", elevenlabs_voice="v1")
    render.render(s, progress=lambda m: None)
    s.engine = "qwen"
    monkeypatch.setattr(render, "_qwen_writer", lambda progress: lambda c, p: p.write_bytes(b"q"))
    render.render(s, progress=lambda m: None)
    s.engine = "elevenlabs"
    assert render.missing(s) == []
