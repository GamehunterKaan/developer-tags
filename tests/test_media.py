"""Playing only while music is playing (SPEC §5, D64-D66), with the music check faked."""

from __future__ import annotations

import subprocess
import time

import pytest

from conftest import commit, push, write_fake_clips
from developer_tags import cli, config, hook, media, play


@pytest.fixture
def music_only(env, settings, repo):
    write_fake_clips(settings)
    settings.music_only = True
    config.save(settings)
    hook.install()
    commit(repo)
    return settings


def test_push_plays_while_music_plays(env, music_only, repo, monkeypatch):
    monkeypatch.setenv("DEVELOPER_TAGS_MUSIC", "playing")
    assert push(repo).returncode == 0
    assert len(env.wait_played()) == 1


def test_push_is_silent_without_music(env, music_only, repo, monkeypatch):
    monkeypatch.setenv("DEVELOPER_TAGS_MUSIC", "stopped")
    assert push(repo).returncode == 0
    time.sleep(3)  # the detached process has long finished by now
    assert env.wait_played(timeout=0.1) == []


def test_music_only_with_lowering(env, music_only, repo, monkeypatch):
    log = env.root / "duck.log"
    monkeypatch.setenv("DEVELOPER_TAGS_MUSIC", "playing")
    monkeypatch.setenv("DEVELOPER_TAGS_DUCK_LOG", str(log))
    music_only.duck = True
    config.save(music_only)
    assert push(repo).returncode == 0
    assert len(env.wait_played()) == 1
    end = time.monotonic() + 10
    while time.monotonic() < end and "restore" not in (log.read_text() if log.exists() else ""):
        time.sleep(0.05)
    assert log.read_text().splitlines()[0] == "lower 0.3"


def test_plain_play_ignores_music_only(env, music_only, monkeypatch):
    monkeypatch.setenv("DEVELOPER_TAGS_MUSIC", "stopped")
    play.play(config.load(), from_hook=False, dry_run=False)
    assert len(env.wait_played()) == 1


def test_failed_check_counts_as_silent_and_is_logged(env, monkeypatch):
    def broken():
        raise RuntimeError("no session bus")

    monkeypatch.setattr(media.sys, "platform", "linux")
    monkeypatch.setattr(media, "_linux", broken)
    assert media.music_playing() is False
    assert "no session bus" in config.log_path().read_text(encoding="utf-8")


def test_linux_asks_every_mpris_player(monkeypatch):
    replies = {
        "org.freedesktop.DBus.ListNames": "(['org.freedesktop.DBus', "
        "'org.mpris.MediaPlayer2.vlc', 'org.mpris.MediaPlayer2.spotify'],)",
        "org.mpris.MediaPlayer2.vlc": "(<'Paused'>,)",
        "org.mpris.MediaPlayer2.spotify": "(<'Playing'>,)",
    }
    asked = []

    def fake_run(cmd, **kw):
        key = cmd[cmd.index("--method") + 1]
        if key != "org.freedesktop.DBus.ListNames":
            key = cmd[cmd.index("--dest") + 1]
        asked.append(key)
        return subprocess.CompletedProcess(cmd, 0, stdout=replies[key])

    monkeypatch.setattr(media.shutil, "which", lambda p: "/usr/bin/gdbus")
    monkeypatch.setattr(media.subprocess, "run", fake_run)
    assert media._linux() is True
    assert asked[1:] == ["org.mpris.MediaPlayer2.vlc", "org.mpris.MediaPlayer2.spotify"]
    replies["org.mpris.MediaPlayer2.spotify"] = "(<'Stopped'>,)"
    assert media._linux() is False


def test_music_only_on_off_and_setup_flag(env, settings, monkeypatch):
    from developer_tags import render

    assert config.load().music_only is False, "off by default (D66)"
    assert cli.main(["music-only", "on"]) == 0
    assert config.load().music_only is True
    assert cli.main(["music-only", "off"]) == 0
    assert config.load().music_only is False
    monkeypatch.setattr(render, "render", lambda settings, progress=print: 0)
    monkeypatch.setattr("builtins.input", lambda prompt: pytest.fail(f"asked: {prompt}"))
    assert cli.main(["setup", "--name", "Kaan", "--music-only"]) == 0
    assert config.load().music_only is True


def test_one_broken_player_does_not_hide_the_others(env, monkeypatch):
    def fake_gdbus(*args):
        if "org.freedesktop.DBus.ListNames" in args:
            return "(['org.mpris.MediaPlayer2.broken', 'org.mpris.MediaPlayer2.spotify'],)"
        if "org.mpris.MediaPlayer2.broken" in args:
            raise subprocess.CalledProcessError(1, "gdbus")
        return "(<'Playing'>,)"

    monkeypatch.setattr(media.shutil, "which", lambda p: "/usr/bin/gdbus")
    monkeypatch.setattr(media, "_gdbus", fake_gdbus)
    assert media._linux() is True
    assert "MediaPlayer2.broken" in config.log_path().read_text(encoding="utf-8")
