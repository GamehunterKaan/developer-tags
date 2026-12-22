"""The tags' own volume (SPEC §5, D73)."""

from __future__ import annotations

import sys

import pytest

from conftest import write_fake_clips
from developer_tags import cli, config, duck, play


def test_volume_command(env, settings, capsys):
    assert config.load().volume == 1.0, "100% by default"
    assert cli.main(["volume", "70"]) == 0
    assert config.load().volume == pytest.approx(0.7)
    assert cli.main(["volume"]) == 0
    assert "70%" in capsys.readouterr().out
    for bad in ("0", "101", "loud"):
        with pytest.raises(SystemExit):
            cli.main(["volume", bad])
    assert config.load().volume == pytest.approx(0.7)


def test_setup_volume_flag_and_no_question_without_a_terminal(env, monkeypatch):
    from developer_tags import render

    monkeypatch.setattr(render, "render", lambda settings, progress=print: 0)
    monkeypatch.setattr("builtins.input", lambda prompt: pytest.fail(f"asked: {prompt}"))
    assert cli.main(["setup", "--name", "Kaan", "--volume", "40"]) == 0
    assert config.load().volume == pytest.approx(0.4)
    assert cli.main(["setup", "--name", "Kaan"]) == 0
    assert config.load().volume == pytest.approx(0.4), "a re-run keeps it"


def test_setup_asks_volume_in_a_terminal(env, monkeypatch):
    from developer_tags import render

    monkeypatch.setattr(render, "render", lambda settings, progress=print: 0)
    monkeypatch.setattr(cli, "_interactive", lambda: True)
    answers = iter(["", "", "", "200", "55%"])  # engine, duck, music-only, a bad volume, then 55
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    assert cli.main(["setup", "--name", "Kaan"]) == 0
    assert config.load().volume == pytest.approx(0.55)


def test_volume_out_of_range_in_the_file_is_refused(env, settings):
    path = config.config_path()
    path.write_text(path.read_text(encoding="utf-8").replace("volume = 1.0", "volume = 7"))
    with pytest.raises(config.SettingsError, match="volume"):
        config.load()


def test_mac_player_volume(monkeypatch, tmp_path, env):
    monkeypatch.delenv("DEVELOPER_TAGS_PLAYER")
    monkeypatch.setattr(play.sys, "platform", "darwin")
    assert play.player_command(tmp_path / "c.wav", 0.7) == [
        "afplay",
        "-v",
        "0.7",
        str(tmp_path / "c.wav"),
    ]


def test_windows_always_sets_the_player_volume(env, settings, monkeypatch):
    write_fake_clips(settings)
    started = []
    monkeypatch.setattr(play.sys, "platform", "win32")
    monkeypatch.setattr(play, "start_detached", started.append)
    settings.volume = 1.0
    play.play(settings, from_hook=True, dry_run=False)
    cmd = started[0]
    assert cmd[1:4] == ["-P", "-m", "developer_tags.detached"]
    assert cmd[cmd.index("--volume") + 1] == "1.0", "even at 100%: Windows remembers the last one"


def test_helper_sets_the_player_volume(env, tmp_path):
    log = tmp_path / "duck.log"
    duck.play_player([sys.executable, "-c", "pass"], 0.6, duck.Recorder(str(log)))
    assert log.read_text().splitlines() == ["player volume 0.6"]
    duck.play_player([sys.executable, "-c", "pass"], None, duck.Recorder(str(log)))
    assert len(log.read_text().splitlines()) == 1, "no volume: nothing set"
