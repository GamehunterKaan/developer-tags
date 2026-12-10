"""Shared fixtures: a throwaway git config, settings and cache folders, and a silent fake player.

Nothing here touches the developer's real git config (D32) or plays a sound.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from developer_tags import clips, config

FAKE_PLAYER = Path(__file__).parent / "fake_player.py"


def fwd(p: Path | str) -> str:
    return str(p).replace("\\", "/")


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Isolated environment; returns a namespace of paths."""
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text("[user]\n\tname = Test Dev\n\temail = test@example.invalid\n")
    played = tmp_path / "played.txt"
    values = {
        "GIT_CONFIG_GLOBAL": str(gitconfig),
        "GIT_CONFIG_NOSYSTEM": "1",
        "DEVELOPER_TAGS_CONFIG_DIR": str(tmp_path / "config"),
        "DEVELOPER_TAGS_CACHE_DIR": str(tmp_path / "cache"),
        "DEVELOPER_TAGS_PLAYER": f"{fwd(sys.executable)} {fwd(FAKE_PLAYER)}",
        "FAKE_PLAYER_LOG": str(played),
    }
    for k, v in values.items():
        monkeypatch.setenv(k, v)
    # Setup refuses qwen without the extra (D71); tests fake rendering, so the extra isn't needed.
    from developer_tags import render

    monkeypatch.setattr(render, "qwen_installed", lambda: True)

    class Env:
        root = tmp_path
        gitconfig_path = gitconfig
        played_log = played

        @staticmethod
        def wait_played(timeout: float = 10.0, count: int = 1) -> list[str]:
            """Wait for the fake player to have been started `count` times."""
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if played.exists():
                    lines = played.read_text(encoding="utf-8").splitlines()
                    if len(lines) >= count:
                        return lines
                time.sleep(0.05)
            return played.read_text(encoding="utf-8").splitlines() if played.exists() else []

    return Env


def write_fake_clips(settings: config.Settings) -> list[Path]:
    folder = config.clips_dir()
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for c in clips.expected(settings):
        p = folder / c.file
        p.write_bytes(b"RIFF fake")
        paths.append(p)
    return paths


@pytest.fixture
def settings(env):
    s = config.Settings(name="Kaan")
    config.save(s)
    return s


def git(*args: str, cwd: Path, input: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, input=input, env=os.environ
    )


@pytest.fixture
def repo(env):
    """A clone of a bare remote with one commit, ready to push."""
    remote = env.root / "remote.git"
    work = env.root / "work"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    subprocess.run(["git", "clone", "-q", str(remote), str(work)], check=True, capture_output=True)
    commit(work)
    return work


def commit(work: Path, n: list[int] = [0]) -> None:  # noqa: B006 - a counter on purpose
    n[0] += 1
    (work / f"f{n[0]}.txt").write_text(str(n[0]))
    git("add", ".", cwd=work)
    r = git("commit", "-q", "-m", f"c{n[0]}", cwd=work)
    assert r.returncode == 0, r.stderr


def push(work: Path) -> subprocess.CompletedProcess:
    return git("push", "-q", "origin", "HEAD:refs/heads/main", cwd=work)


def write_repo_hook(work: Path, body: str) -> Path:
    """The repo's own .git/hooks/pre-push; it records its arguments and input."""
    hook = work / ".git" / "hooks" / "pre-push"
    hook.write_text("#!/bin/sh\n" + body, newline="\n")
    hook.chmod(0o755)
    return hook
