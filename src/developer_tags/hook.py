"""The pre-push hook: its script, installing and removing it (SPEC §3)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .config import cache_dir, config_dir

MARK = "# developer-tags pre-push hook"

TEMPLATE = """#!/bin/sh
{mark} (written by `developer-tags setup`; it is rewritten on every setup).
# SPEC section 3: chain to the repo's own pre-push hook, then start the tag detached.
input=$(cat)
status=0
common=$(git rev-parse --git-common-dir 2>/dev/null)
repo_hook="$common/hooks/pre-push"
if [ -n "$common" ] && [ -f "$repo_hook" ] && [ -x "$repo_hook" ]; then
    if [ -n "$input" ]; then
        printf '%s\\n' "$input" | "$repo_hook" "$@"
    else
        "$repo_hook" "$@" </dev/null
    fi
    status=$?
fi
if [ "$status" -eq 0 ] && [ -n "$input" ]; then
    ({play} >/dev/null 2>&1 </dev/null &)
fi
if [ -f {stale} ]; then
    echo "developer-tags: clips are stale: run developer-tags render" >&2
fi
exit $status
"""


class HookError(Exception):
    """Another global hooks folder is set (D22), or git failed."""


def hooks_dir() -> Path:
    return config_dir() / "hooks"


def _sh_quote(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def _sh_path(p: Path | str) -> str:
    # Git for Windows' sh accepts C:/... paths; backslashes would be escapes.
    return str(p).replace("\\", "/")


def script() -> str:
    # The hook calls this interpreter directly, so it works whatever PATH git runs with (D41).
    play = f"{_sh_quote(_sh_path(sys.executable))} -m developer_tags play --from-hook"
    stale = _sh_quote(_sh_path(cache_dir() / "stale"))
    return TEMPLATE.format(mark=MARK, play=play, stale=stale)


def _git_config(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "config", "--global", *args], capture_output=True, text=True, check=check
    )


def current_hooks_path() -> str | None:
    r = _git_config("--get", "core.hooksPath", check=False)
    return r.stdout.strip() or None


def _same(a: str, b: Path) -> bool:
    return Path(a).expanduser().resolve() == b.resolve()


def check_free() -> str | None:
    """Raise if git uses another global hooks folder (D22); returns the current setting."""
    existing = current_hooks_path()
    if existing and not _same(existing, hooks_dir()):
        raise HookError(
            f"git already uses the global hooks folder {existing}; "
            "developer-tags changed nothing.\n"
            "To add the tag, put this line in that folder's pre-push hook:\n"
            "  developer-tags play --from-hook &"
        )
    return existing


def install() -> Path:
    existing = check_free()
    folder = hooks_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "pre-push"
    path.write_text(script(), encoding="utf-8", newline="\n")
    path.chmod(0o755)
    if not existing:
        _git_config("core.hooksPath", _sh_path(folder))
    return path


def uninstall() -> bool:
    """Remove the hook and the git setting; returns whether git pointed at our folder."""
    folder = hooks_dir()
    existing = current_hooks_path()
    ours = bool(existing) and _same(existing, folder)
    if ours:
        _git_config("--unset", "core.hooksPath")
    hook = folder / "pre-push"
    if hook.exists() and MARK in hook.read_text(encoding="utf-8"):
        hook.unlink()
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
    return ours
