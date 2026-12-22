"""Lowering other audio while a tag plays (SPEC §5, D61-D63), with a fake backend."""

from __future__ import annotations

import json
import sys
import time

import pytest

from conftest import commit, push, write_fake_clips
from developer_tags import cli, config, duck, hook


class Fake:
    """Other apps' volumes: lower and restore act on this dict, like a real backend."""

    def __init__(self) -> None:
        self.now = {"browser": 1.0, "spotify": 0.5}
        self.calls: list[str] = []

    def volumes(self):
        return dict(self.now)

    def lower(self, volumes, level):
        self.calls.append("lower")
        self.now = {k: v * level for k, v in volumes.items()}

    def restore(self, volumes):
        self.calls.append("restore")
        self.now.update(volumes)


def test_lowers_while_playing_and_restores(env, monkeypatch):
    b = Fake()
    seen = {}

    class Player:
        def __init__(self, cmd):
            self.pid, self.returncode = 1, 0

        def communicate(self):
            seen.update(b.now)
            return None, b""

    monkeypatch.setattr(duck.subprocess, "Popen", lambda cmd, **kw: Player(cmd))
    duck.run(0.3, ["player", "clip.wav"], b)
    assert seen == {"browser": 0.3, "spotify": 0.15}, "lowered while the player runs"
    assert b.now == {"browser": 1.0, "spotify": 0.5}, "restored after"
    assert not duck.state_path().exists()


def test_restores_when_the_player_fails(env):
    b = Fake()
    with pytest.raises(FileNotFoundError):
        duck.run(0.3, ["no-such-player-developer-tags"], b)
    assert b.now == {"browser": 1.0, "spotify": 0.5}


def test_overlapping_tags_keep_the_first_volumes(env):
    """A second tag while the first is lowering must not save 30% as the original (D62)."""
    b = Fake()
    first = duck.begin(0.3, b, now=1000.0)
    second = duck.begin(0.3, b, now=1001.0)
    assert b.calls == ["lower"], "the second tag doesn't lower again"
    assert not duck.end(first, b, now=1002.0)
    assert b.now["browser"] == pytest.approx(0.3), "still lowered: the second tag plays"
    assert duck.end(second, b, now=1003.0)
    assert b.now == {"browser": 1.0, "spotify": 0.5}


def test_leftover_from_a_killed_player_is_restored(env):
    b = Fake()
    duck.begin(0.3, b, now=1000.0)  # never ended: the player was killed
    duck.begin(0.3, b, now=1000.0 + duck.HOLDER_TIMEOUT + 1)
    assert b.calls == ["lower", "restore", "lower"], "restore the leftover, then lower afresh"
    assert b.now["browser"] == pytest.approx(0.3), "lowered from the real 100%, not from 30%"


def test_duck_off_restores_a_leftover(env, settings):
    b = Fake()
    duck.begin(0.3, b, now=1000.0)
    duck.restore_leftover(b)
    assert b.now == {"browser": 1.0, "spotify": 0.5}
    assert not duck.state_path().exists()


def test_linux_backend_lowers_and_restores_streams(monkeypatch):
    sets = []
    volume = {"front-left": {"value": 65536}, "front-right": {"value": 32768}}
    paplay = {"application.process.binary": "pacat"}  # what paplay links to
    listing = [
        {"index": 7, "volume": volume, "properties": {"application.process.binary": "mpv"}},
        {"index": 8, "volume": volume, "properties": paplay},  # a tag still playing: left alone
    ]

    class R:
        def __init__(self, stdout=""):
            self.returncode, self.stdout = 0, stdout

    def fake_run(cmd, **kw):
        if cmd[:4] == ["pactl", "-f", "json", "list"]:
            return R(json.dumps(listing))
        sets.append(cmd[2:])
        return R()

    monkeypatch.setattr(duck.shutil, "which", lambda p: "/usr/bin/pactl")
    monkeypatch.setattr(duck.subprocess, "run", fake_run)
    saved = duck.Linux().volumes()
    duck.Linux().lower(saved, 0.3)
    duck.Linux().restore(saved)
    assert sets == [["7", "19660", "9830"], ["7", "65536", "32768"]]


def test_push_with_duck_on_lowers_and_restores(env, settings, repo, monkeypatch):
    """The hook starts the detached helper, which lowers, plays and restores."""
    log = env.root / "duck.log"
    monkeypatch.setenv("DEVELOPER_TAGS_DUCK_LOG", str(log))
    write_fake_clips(settings)
    settings.duck = True
    config.save(settings)
    hook.install()
    commit(repo)
    assert push(repo).returncode == 0
    assert len(env.wait_played()) == 1
    end = time.monotonic() + 10
    while time.monotonic() < end and "restore" not in (log.read_text() if log.exists() else ""):
        time.sleep(0.05)
    # On Windows the helper also sets the player's own volume (D73).
    player = ["player volume 1.0"] if sys.platform == "win32" else []
    assert log.read_text().splitlines() == ["lower 0.3", *player, 'restore {"app": 1.0}']


def test_duck_on_off(env, settings):
    assert cli.main(["duck", "on"]) == 0
    assert config.load().duck is True
    assert cli.main(["duck", "off"]) == 0
    assert config.load().duck is False


def test_setup_duck_flag_and_no_question_without_a_terminal(env, monkeypatch):
    from developer_tags import render

    monkeypatch.setattr(render, "render", lambda settings, progress=print: 0)
    monkeypatch.setattr("builtins.input", lambda prompt: pytest.fail(f"asked: {prompt}"))
    assert cli.main(["setup", "--name", "Kaan", "--duck"]) == 0
    assert config.load().duck is True
    assert cli.main(["setup", "--name", "Kaan"]) == 0
    assert config.load().duck is True, "a re-run without a terminal keeps the stored answer"
    assert cli.main(["setup", "--name", "Kaan", "--no-duck"]) == 0
    assert config.load().duck is False


def test_settings_without_duck_keys_default_off(env, settings):
    text = config.config_path().read_text(encoding="utf-8")
    lines = [ln for ln in text.splitlines() if not ln.startswith("duck")]
    config.config_path().write_text("\n".join(lines), encoding="utf-8")
    s = config.load()
    assert s.duck is False and s.duck_level == config.DEFAULT_DUCK_LEVEL


class FakeSession:
    def __init__(self, pid, name, volume):
        self.ProcessId, self.volume = pid, volume
        self.InstanceIdentifier = f"{name}|{id(self)}"
        self.Process = type("P", (), {"name": lambda self: name})()
        self.SimpleAudioVolume = self

    def GetMasterVolume(self):
        return self.volume

    def SetMasterVolume(self, v, _):
        self.volume = v


def test_windows_never_lowers_the_player_and_raises_it(monkeypatch):
    """Windows remembers per-app volume: a player left at 3% made every later tag inaudible."""
    pycaw = pytest.importorskip("pycaw.pycaw")
    spotify = FakeSession(10, "Spotify.exe", 1.0)
    old_player = FakeSession(11, "powershell.exe", 1.0)
    sessions = [spotify, old_player]
    monkeypatch.setattr(pycaw.AudioUtilities, "GetAllSessions", lambda: sessions)
    saved = duck.Windows().volumes()
    duck.Windows().lower(saved, 0.3)
    assert (spotify.volume, old_player.volume) == (0.3, 1.0)
    duck.Windows().restore(saved)
    assert spotify.volume == 1.0

    quiet = FakeSession(12, "powershell.exe", 0.03)  # what an earlier version left behind
    sessions.append(quiet)
    duck.Windows().set_player_volume(12, 1.0)
    assert quiet.volume == 1.0


def test_windows_lowers_every_session_of_a_process(monkeypatch):
    pycaw = pytest.importorskip("pycaw.pycaw")
    sessions = [FakeSession(10, "game.exe", 1.0), FakeSession(10, "game.exe", 0.5)]
    monkeypatch.setattr(pycaw.AudioUtilities, "GetAllSessions", lambda: sessions)
    saved = duck.Windows().volumes()
    duck.Windows().lower(saved, 0.5)
    assert [s.volume for s in sessions] == [0.5, 0.25]
    duck.Windows().restore(saved)
    assert [s.volume for s in sessions] == [1.0, 0.5]


def test_one_app_failing_stops_neither_lowering_nor_restoring(env):
    now = {"stuck": 1.0, "spotify": 1.0}

    def change(key, volume):
        if key == "stuck":
            raise OSError("no answer")
        now[key] = volume

    duck._each({"stuck": 0.3, "spotify": 0.3}, change)
    assert now == {"stuck": 1.0, "spotify": 0.3}
    assert "stuck: OSError: no answer" in config.log_path().read_text(encoding="utf-8")


def test_failing_halfway_through_lowering_still_restores(env):
    class Halfway(Fake):
        def lower(self, volumes, level):
            self.now["browser"] = 0.3
            raise OSError("spotify hangs")

    b = Halfway()
    duck.run(0.3, [sys.executable, "-c", "pass"], b)
    assert b.now == {"browser": 1.0, "spotify": 0.5}
    assert not duck.state_path().exists()


def test_a_tag_killed_moments_ago_does_not_keep_audio_low(env, monkeypatch):
    b = Fake()
    monkeypatch.setattr(duck, "HOLDER_TIMEOUT", 1.0)
    duck.begin(0.3, b)  # killed: never ends
    duck.run(0.3, [sys.executable, "-c", "pass"], b)
    assert b.now == {"browser": 1.0, "spotify": 0.5}


def test_a_failing_player_is_logged(env):
    duck.play_player([sys.executable, "-c", "import sys; sys.exit('no sound device')"])
    log = config.log_path().read_text(encoding="utf-8")
    assert "exit code 1: no sound device" in log


def test_uninstall_goes_on_when_restoring_fails(env, settings, monkeypatch, capsys):
    hook.install()

    def broken():
        raise OSError("no audio service")

    monkeypatch.setattr(duck, "restore_leftover", broken)
    assert cli.main(["uninstall"]) == 0
    assert "no audio service" in capsys.readouterr().err
    assert not hook.hooks_dir().exists() and hook.current_hooks_path() is None
