"""The pre-push hook against real git pushes to a throwaway remote (SPEC §3)."""

from __future__ import annotations

import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import commit, git, push, write_fake_clips, write_repo_hook
from developer_tags import cli, config, hook, play, render


def test_hook_silent_on_empty_push(env, settings, repo):
    write_fake_clips(settings)
    hook.install()
    assert push(repo).returncode == 0
    assert len(env.wait_played(count=1)) == 1
    env.played_log.unlink()
    r = push(repo)  # nothing new to send: pre-push input is empty (D5)
    assert r.returncode == 0
    time.sleep(1.5)
    assert not env.played_log.exists()


def test_hook_chains_repo_hook(env, settings, repo):
    write_fake_clips(settings)
    hook.install()
    seen = env.root / "repo-hook.txt"
    write_repo_hook(
        repo, f'echo "args: $*" > "{seen.as_posix()}"\ncat >> "{seen.as_posix()}"\nexit 3\n'
    )
    r = push(repo)
    assert r.returncode != 0, "the repo hook's failure must stop the push"
    text = seen.read_text()
    assert "args: origin " in text
    head = git("rev-parse", "HEAD", cwd=repo).stdout.strip()
    assert f"HEAD {head} refs/heads/main" in text, "the repo hook must get git's input"


def test_hook_plays_only_after_repo_hook_passes(env, settings, repo):
    write_fake_clips(settings)
    hook.install()
    write_repo_hook(repo, "cat >/dev/null\nexit 1\n")
    assert push(repo).returncode != 0
    time.sleep(1.5)
    assert not env.played_log.exists(), "no tag when the repo's own hook stops the push (D36)"
    write_repo_hook(repo, "cat >/dev/null\nexit 0\n")
    assert push(repo).returncode == 0
    assert len(env.wait_played(count=1)) == 1


def test_hook_uses_common_dir_in_worktree(env, settings, repo):
    write_fake_clips(settings)
    hook.install()
    seen = env.root / "repo-hook.txt"
    write_repo_hook(repo, f'cat >/dev/null\necho ran > "{seen.as_posix()}"\n')
    wt = env.root / "wt"
    assert git("worktree", "add", "-q", "-b", "side", str(wt), cwd=repo).returncode == 0
    commit(wt)
    r = git("push", "-q", "origin", "side", cwd=wt)
    assert r.returncode == 0, r.stderr
    assert seen.exists(), "a push from a worktree runs the main repo's hook"


def _time_pushes(repo, n: int, after=lambda pushes: None) -> list[float]:
    times = []
    for i in range(n):
        commit(repo)
        t = time.perf_counter()
        assert push(repo).returncode == 0
        times.append(time.perf_counter() - t)
        after(i + 1)
    return times


@pytest.mark.skipif("CI" in os.environ, reason="shared runners are too uneven to time")
def test_hook_overhead(env, settings, repo):
    write_fake_clips(settings)
    push(repo)
    without = statistics.median(_time_pushes(repo, 10))
    hook.install()
    # Let each tag finish: ones still starting would slow the next push, not their own.
    with_hook = statistics.median(_time_pushes(repo, 10, lambda n: env.wait_played(count=n)))
    print(f"median push: {without * 1000:.0f} ms without, {with_hook * 1000:.0f} ms with the hook")
    assert with_hook - without < 0.300, "the hook may add at most 300 ms (D8)"


def test_hook_survives_play_failure(env, settings, repo, monkeypatch):
    # No settings at all: play --from-hook fails inside; the push must not notice (D8, D25).
    hook.install()
    (env.root / "config" / "config.toml").unlink()
    r = push(repo)
    assert r.returncode == 0
    log = env.root / "cache" / "developer-tags.log"
    end = time.monotonic() + 10
    while not log.exists() and time.monotonic() < end:
        time.sleep(0.05)
    assert "SettingsError" in log.read_text(encoding="utf-8")


def test_hook_survives_missing_interpreter(env, settings, repo):
    path = hook.install()
    text = path.read_text(encoding="utf-8")
    broken = text.replace(" -P -m developer_tags", "-missing -P -m developer_tags", 1)
    assert broken != text
    path.write_text(broken, encoding="utf-8", newline="\n")
    assert push(repo).returncode == 0


def test_hook_prints_stale_line(env, settings, repo):
    write_fake_clips(settings)
    hook.install()
    (env.root / "cache" / "stale").write_text("")
    r = push(repo)
    assert r.returncode == 0
    assert "clips are stale: run developer-tags render" in r.stderr


def test_install_refuses_other_hooks_folder(env):
    subprocess.run(["git", "config", "--global", "core.hooksPath", "/somewhere/else"], check=True)
    before = env.gitconfig_path.read_bytes()
    try:
        hook.install()
    except hook.HookError as e:
        assert "developer-tags play --from-hook &" in str(e)
    else:
        raise AssertionError("install must refuse (D22)")
    assert env.gitconfig_path.read_bytes() == before
    assert not hook.hooks_dir().exists()


def _record(work: Path, name: str, seen: Path) -> None:
    path = work / ".git" / "hooks" / name
    path.write_text(f'#!/bin/sh\necho "{name} $#" >> "{seen.as_posix()}"\n', newline="\n")
    path.chmod(0o755)


def test_the_repos_other_hooks_still_run(env, settings, repo):
    """core.hooksPath replaces the repo's whole hooks folder, not just pre-push (D77)."""
    hook.install()
    seen = env.root / "seen.txt"
    for name in ("pre-commit", "prepare-commit-msg", "commit-msg", "post-commit", "post-checkout"):
        _record(repo, name, seen)
    commit(repo)
    assert seen.read_text().splitlines() == [
        "pre-commit 0", "prepare-commit-msg 2", "commit-msg 1", "post-commit 0",
    ]  # fmt: skip
    seen.unlink()
    wt = env.root / "wt"
    assert git("worktree", "add", "-q", "-b", "side", str(wt), cwd=repo).returncode == 0
    commit(wt)
    assert "pre-commit 0" in seen.read_text().splitlines(), "from a worktree, too"


def test_a_repos_failing_pre_commit_stops_the_commit(env, settings, repo):
    hook.install()
    path = repo / ".git" / "hooks" / "pre-commit"
    path.write_text("#!/bin/sh\nexit 1\n", newline="\n")
    path.chmod(0o755)
    assert git("commit", "--allow-empty", "-m", "x", cwd=repo).returncode != 0


def test_a_push_to_a_local_remote_runs_its_hooks(env, settings, repo):
    hook.install()
    seen = env.root / "seen.txt"
    path = env.root / "remote.git" / "hooks" / "pre-receive"
    path.write_text(f'#!/bin/sh\ncat > "{seen.as_posix()}"\n', newline="\n")
    path.chmod(0o755)
    assert push(repo).returncode == 0
    assert "refs/heads/main" in seen.read_text(), "with git's input"


def test_another_tools_hook_in_our_folder_is_left_alone(env, settings):
    hook.install()
    theirs = hook.hooks_dir() / "post-checkout"
    theirs.write_text("#!/bin/sh\ngit lfs post-checkout\n")
    hook.install()
    assert "lfs" in theirs.read_text()
    hook.uninstall()
    assert [p.name for p in hook.hooks_dir().iterdir()] == ["post-checkout"]


def test_render_refreshes_an_older_versions_hook(env, settings, monkeypatch):
    monkeypatch.setattr(render, "render", lambda settings, progress=print: 0)
    assert cli.main(["render"]) == 0
    assert not hook.hooks_dir().exists(), "no hook installed: none added"
    hook.hooks_dir().mkdir(parents=True)
    old = hook.hooks_dir() / "pre-push"
    old.write_text(f"#!/bin/sh\n{hook.MARK}\n")
    assert cli.main(["render"]) == 0
    assert old.read_text(encoding="utf-8") == hook.script()
    assert (hook.hooks_dir() / "pre-commit").exists()


def test_a_push_runs_no_code_from_the_repo(env, settings, repo):
    write_fake_clips(settings)
    hook.install()
    ran = env.root / "ran.txt"
    for module in ("platformdirs", "random", "argparse", "developer_tags"):
        (repo / f"{module}.py").write_text(f"open({str(ran)!r}, 'w').close()\n")
    commit(repo)
    assert push(repo).returncode == 0
    assert len(env.wait_played()) == 1
    assert not ran.exists()


def test_the_player_is_not_looked_up_in_the_repo(env, monkeypatch):
    monkeypatch.delenv("DEVELOPER_TAGS_PLAYER")
    monkeypatch.setattr(play.sys, "platform", "win32")
    assert play.player_command(Path("c.wav"))[0].lower().endswith(r"\v1.0\powershell.exe")
    if os.name == "nt":
        assert Path(play.player_command(Path("c.wav"))[0]).is_file()


def test_the_player_does_not_run_in_the_repo(env, monkeypatch):
    started = {}
    monkeypatch.setattr(play.subprocess, "Popen", lambda cmd, **kw: started.update(kw))
    play.start_detached(["x"])
    assert started["cwd"] == Path(sys.executable).parent


@pytest.mark.parametrize("name", ["Kağan", "李"])
def test_a_config_folder_outside_ascii(env, monkeypatch, name):
    monkeypatch.setenv("DEVELOPER_TAGS_CONFIG_DIR", str(env.root / name))
    before = env.gitconfig_path.read_bytes()
    config.save(config.Settings(name="Kaan"))
    hook.install()
    hook.install()  # recognizes its own folder
    assert hook.uninstall()
    assert env.gitconfig_path.read_bytes() == before


@pytest.mark.parametrize("where", ["include", "system"])
def test_install_refuses_a_hooks_folder_set_elsewhere(env, monkeypatch, where):
    other = env.root / "other"
    other.write_text("[core]\n\thooksPath = /corp/hooks\n")
    if where == "include":
        with env.gitconfig_path.open("a") as f:
            f.write(f"[include]\n\tpath = {other.as_posix()}\n")
    else:
        monkeypatch.delenv("GIT_CONFIG_NOSYSTEM")
        monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(other))
    with pytest.raises(hook.HookError, match="/corp/hooks"):
        hook.install()
    assert not hook.hooks_dir().exists()


def test_a_repos_own_hooks_folder_does_not_stop_install(env, repo, monkeypatch):
    git("config", "core.hooksPath", ".husky", cwd=repo)
    monkeypatch.chdir(repo)
    hook.install()
