"""setup, uninstall, off/on through the CLI, with rendering replaced by fake clips (SPEC §7)."""

from __future__ import annotations

import subprocess
import sys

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
    assert len(list(hook.hooks_dir().iterdir())) == 1 + len(hook.PASS_THROUGH)


def test_setup_prefills_git_name(env, fake_render, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    assert cli.main(["setup"]) == 0
    assert config.load().name == "Test Dev"


def test_setup_refuses_other_hooks_folder(env, fake_render, capsys):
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


@pytest.mark.parametrize("change", ["broken = ", "version = 2"])
def test_setup_keeps_a_file_it_cannot_read(env, fake_render, settings, capsys, change):
    path = config.config_path()
    text = path.read_text(encoding="utf-8").replace("version = 1", change)
    path.write_text(text, encoding="utf-8")
    assert cli.main(["setup", "--name", "Kaan"]) == 1
    assert "config.toml" in capsys.readouterr().err
    assert path.read_text(encoding="utf-8") == text, "the tags in it must survive"
    assert hook.current_hooks_path() is None


@pytest.mark.parametrize("name", ["Kağan", "José", "李"])
def test_git_name_outside_ascii(env, name):
    env.gitconfig_path.write_text(f"[user]\n\tname = {name}\n", encoding="utf-8")
    assert cli._git_user_name() == name


def _setup_without_a_terminal(*args: str) -> subprocess.CompletedProcess:
    # Everything up to rendering, in a process whose stdin is the null device.
    code = (
        "import sys; from developer_tags import cli, render;"
        "render.qwen_installed = lambda: True; render.render = lambda s: 0;"
        "sys.exit(cli.main(['setup', *sys.argv[1:]]))"
    )
    return subprocess.run(
        [sys.executable, "-c", code, *args], stdin=subprocess.DEVNULL, capture_output=True
    )


def test_setup_without_a_terminal_asks_nothing(env):
    r = _setup_without_a_terminal("--name", "李")
    assert r.returncode == 0, r.stderr
    assert config.load().name == "李"


def test_setup_without_a_terminal_or_name(env):
    assert _setup_without_a_terminal().returncode == 0
    assert config.load().name == "Test Dev", "git's name"
    config.config_path().unlink()
    env.gitconfig_path.write_text("")
    r = _setup_without_a_terminal()
    assert r.returncode == 1 and b"--name" in r.stderr and b"Traceback" not in r.stderr


def test_a_name_the_terminal_cannot_print(env, monkeypatch):
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")
    config.save(config.Settings(name="李"))
    write_fake_clips(config.load())
    cmd = [sys.executable, "-m", "developer_tags", "play", "--dry-run"]
    r = subprocess.run(cmd, capture_output=True)
    assert r.returncode == 0 and b"\\u674e" in r.stdout


def test_changing_a_setting_keeps_the_comments(env, settings):
    path = config.config_path()
    text = path.read_text(encoding="utf-8")
    text = "# mine\n" + text.replace("volume = 1.0", "volume = 1.0  # loud")
    path.write_text(text, encoding="utf-8")
    assert cli.main(["volume", "70"]) == 0
    assert path.read_text(encoding="utf-8") == text.replace("volume = 1.0", "volume = 0.7")
    assert [p.name for p in path.parent.iterdir()] == ["config.toml"]
