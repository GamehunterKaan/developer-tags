"""setup, uninstall, off/on through the CLI, with rendering replaced by fake clips (SPEC §7)."""

from __future__ import annotations

import pytest

from conftest import write_fake_clips
from developer_tags import cli, config, hook, render


@pytest.fixture
def fake_render(monkeypatch):
    calls = []

    def fake(settings, progress=print):
        todo = render.missing(settings)
        calls.append([c.file for c in todo])
        write_fake_clips(settings)
        render.remove_unmatched(settings)
        return len(todo)

    monkeypatch.setattr(render, "render", fake)
    return calls


def _snapshot(env):
    files = {
        p.relative_to(env.root).as_posix(): p.read_bytes()
        for p in env.root.rglob("*")
        if p.is_file() and p.name != "played.txt"
    }
    return files


def test_setup_uninstall_roundtrip(env, fake_render):
    before = _snapshot(env)
    assert cli.main(["setup", "--name", "Kaan"]) == 0
    assert hook.current_hooks_path()
    assert (hook.hooks_dir() / "pre-push").exists()
    assert len(list(config.clips_dir().glob("*.wav"))) == len(config.DEFAULT_TAGS)
    assert cli.main(["uninstall"]) == 0
    assert _snapshot(env) == before, "uninstall leaves everything as before setup (D23)"
    assert not (env.root / "config").exists() and not (env.root / "cache").exists()


def test_setup_rerun(env, fake_render):
    assert cli.main(["setup", "--name", "Kaan"]) == 0
    assert len(fake_render[-1]) == len(config.DEFAULT_TAGS)
    assert cli.main(["setup", "--name", "Kaan"]) == 0
    assert fake_render[-1] == [], "a second setup renders nothing new (D39)"
    assert cli.main(["setup", "--name", "Ada"]) == 0
    assert len(fake_render[-1]) == len(config.DEFAULT_TAGS), "a new name re-renders every tag"
    assert config.load().name == "Ada"
    assert len(list(config.clips_dir().glob("*.wav"))) == len(config.DEFAULT_TAGS), (
        "old clips are removed"
    )
    assert len(list(hook.hooks_dir().iterdir())) == 1


def test_setup_prefills_git_name(env, fake_render, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    assert cli.main(["setup"]) == 0
    assert config.load().name == "Test Dev"


def test_setup_refuses_other_hooks_folder(env, fake_render, capsys):
    import subprocess

    subprocess.run(["git", "config", "--global", "core.hooksPath", "/elsewhere"], check=True)
    assert cli.main(["setup", "--name", "Kaan"]) == 1
    assert "developer-tags play --from-hook &" in capsys.readouterr().err
    assert not config.config_path().exists(), "refusal changes nothing (D22)"
    assert fake_render == []


def test_off_on(env, settings):
    assert cli.main(["off"]) == 0
    assert config.load().muted
    assert cli.main(["on"]) == 0
    assert not config.load().muted


def test_play_without_setup_fails_cleanly(env, capsys):
    assert cli.main(["play"]) == 1
    assert "run developer-tags setup" in capsys.readouterr().err
    assert cli.main(["play", "--from-hook"]) == 0


def test_uninstall_counts_linked_model_files_once(env, monkeypatch, tmp_path, capsys):
    model = tmp_path / "models--x"
    (model / "blobs").mkdir(parents=True)
    (model / "snapshots").mkdir()
    blob = model / "blobs" / "abc"
    with open(blob, "wb") as f:
        f.truncate(2_000_000_000)  # sparse: a 2 GB size without the disk
    try:
        (model / "snapshots" / "model.safetensors").symlink_to(blob)
    except OSError:
        pytest.skip("symlinks need privileges here")
    monkeypatch.setattr(cli, "_model_cache", lambda: model)
    assert cli.main(["uninstall"]) == 0
    assert "(2.0 GB)" in capsys.readouterr().out
