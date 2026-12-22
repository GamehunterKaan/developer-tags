"""Picking clips, clip names and settings (SPEC §4-§6)."""

from __future__ import annotations

import random
import tomllib

import pytest

from conftest import write_fake_clips
from developer_tags import clips, config, play


def test_play_dry_run_no_repeat(env, settings):
    write_fake_clips(settings)
    rng = random.Random(1)
    picks = [play.choose(settings, rng)[0].name for _ in range(50)]
    assert all(a != b for a, b in zip(picks, picks[1:], strict=False)), "never twice in a row (D19)"
    assert set(picks) <= {c.file for c in clips.expected(settings)}
    line = play.play(settings, from_hook=False, dry_run=True)
    assert "Kaan" in line
    assert not env.played_log.exists(), "--dry-run plays nothing"


def test_linux_player_tries_each_found_player(env, monkeypatch, tmp_path):
    monkeypatch.delenv("DEVELOPER_TAGS_PLAYER")
    monkeypatch.setattr(play.sys, "platform", "linux")
    monkeypatch.setattr(play.shutil, "which", lambda p: None if p == "pw-play" else f"/usr/bin/{p}")
    cmd = play.player_command(tmp_path / "c.wav")
    assert cmd[:2] == ["sh", "-c"] and cmd[-1] == str(tmp_path / "c.wav")
    assert cmd[2] == 'paplay --volume=65536 "$1" || aplay "$1"', "in order"
    cmd = play.player_command(tmp_path / "c.wav", 0.5)
    assert cmd[2].startswith('paplay --volume=32768 "$1"'), "the tag volume (D73)"
    monkeypatch.setattr(play.shutil, "which", lambda p: f"/usr/bin/{p}")
    assert 'pw-play --volume=0.5 "$1"' in play.player_command(tmp_path / "c.wav", 0.5)[2]
    monkeypatch.setattr(play.shutil, "which", lambda p: None)
    with pytest.raises(play.PlayError):
        play.player_command(tmp_path / "c.wav")


def test_play_silent_without_clips(env, settings):
    with pytest.raises(play.PlayError):
        play.choose(settings)


def test_play_from_hook_muted(env, settings):
    write_fake_clips(settings)
    settings.muted = True
    assert play.play(settings, from_hook=True, dry_run=False) == "muted"
    assert play.play(settings, from_hook=False, dry_run=True) != "muted"


def test_stale_clips_still_play_and_mark(env, settings):
    write_fake_clips(settings)
    settings.name = "Someone Else"  # every expected clip changes; the old ones remain
    clip, stale = play.choose(settings)
    assert stale and clip.exists(), "stale clips keep playing (D31)"
    play.play(settings, from_hook=False, dry_run=True)
    assert play.stale_marker().exists()


def test_clip_name_inputs():
    base = dict(text="{name} on the stack!", name="Kaan", style="hype", voice="vivian")
    name = clips.clip_name(**base)
    assert clips.clip_name(**base) == name
    for key, value in [
        ("text", "x"),
        ("name", "x"),
        ("style", "x"),
        ("voice", "x"),
    ]:
        assert clips.clip_name(**{**base, key: value}) != name, key
    assert clips.clip_name(**base, revision="other") != name


def test_settings_defaults(env):
    config.save(config.Settings(name="Kaan"))
    data = tomllib.loads(config.config_path().read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert data["name"] == "Kaan"
    assert data["voice"] == "vivian"
    assert data["style"] == config.DEFAULT_STYLE
    assert [t["text"] for t in data["tags"]] == config.DEFAULT_TAGS
    assert len(data["tags"]) == 39


def test_settings_reads_version_1_file(env):
    path = config.config_path()
    path.parent.mkdir(parents=True)
    path.write_text(
        'version = 1\nname = "Kaan"\n[[tags]]\ntext = "{name}!"\nstyle = "calm"\n', encoding="utf-8"
    )
    s = config.load()
    assert s.voice == "vivian" and s.tags[0].style == "calm" and s.tag_style(s.tags[0]) == "calm"


def test_settings_rejects_unknown_version(env):
    path = config.config_path()
    path.parent.mkdir(parents=True)
    path.write_text('version = 2\nname = "Kaan"\n', encoding="utf-8")
    with pytest.raises(config.SettingsError):
        config.load()


@pytest.mark.parametrize(
    "line",
    [
        "duck_level = 30",
        'duck_level = "x"',
        "duck_level = nan",
        'muted = "false"',
        "name = 5",
        "volume = true",
    ],
)
def test_settings_refuses_a_wrong_value(env, settings, line):
    path = config.config_path()
    key = line.split(" =")[0]
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(line if x.startswith(f"{key} =") else x for x in lines), "utf-8")
    with pytest.raises(config.SettingsError, match=key):
        config.load()


def test_settings_file_encodings(env, settings):
    path = config.config_path()
    text = path.read_text(encoding="utf-8").replace("Kaan", "Kağan")
    path.write_text(text, encoding="utf-8-sig")
    assert config.load().name == "Kağan", "a BOM is fine"
    path.write_text(text, encoding="cp1254")
    with pytest.raises(config.SettingsError, match="UTF-8"):
        config.load()
