"""The pre-push hook against real git pushes to a throwaway remote (SPEC §3)."""

from __future__ import annotations

import statistics
import subprocess
import time

from conftest import commit, git, push, write_fake_clips, write_repo_hook
from developer_tags import hook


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


def _time_pushes(repo, n: int) -> list[float]:
    times = []
    for _ in range(n):
        commit(repo)
        t = time.perf_counter()
        assert push(repo).returncode == 0
        times.append(time.perf_counter() - t)
    return times


def test_hook_overhead(env, settings, repo):
    write_fake_clips(settings)
    push(repo)
    without = statistics.median(_time_pushes(repo, 10))
    hook.install()
    with_hook = statistics.median(_time_pushes(repo, 10))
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
    broken = text.replace(" -m developer_tags", "-missing -m developer_tags", 1)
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
