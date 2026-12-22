"""The hooks folder: the pre-push hook, the pass-through hooks, installing and removing them
(SPEC §3)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .config import cache_dir, config_dir

MARK = "# developer-tags pre-push hook"
PASS_MARK = "# developer-tags pass-through hook"

# core.hooksPath replaces each repo's whole hooks folder, so every other hook needs a script that
# runs the repo's own (D77). Left out: reference-transaction and post-index-change, which git runs
# several times per commit (about 250 ms more per commit on Windows), and push-to-checkout, whose
# mere presence turns off git's own update of the checked-out branch.
PASS_THROUGH = (
    "applypatch-msg", "pre-applypatch", "post-applypatch",
    "pre-commit", "pre-merge-commit", "prepare-commit-msg", "commit-msg", "post-commit",
    "pre-rebase", "post-checkout", "post-merge", "post-rewrite", "pre-auto-gc",
    "pre-receive", "update", "proc-receive", "post-receive", "post-update",
    "sendemail-validate",
    "p4-changelist", "p4-prepare-changelist", "p4-post-changelist", "p4-pre-submit",
)  # fmt: skip

# Sets $repo_hook to the repo's own hook. Git runs hooks in the worktree's root or in $GIT_DIR, so
# only a linked worktree or a submodule needs git to find the folder (starting git is slow on
# Windows).
FIND_REPO_HOOK = """common=${GIT_DIR:-.git}
if [ -n "$GIT_COMMON_DIR" ] || [ ! -d "$common" ] || [ -f "$common/commondir" ]; then
    common=$(git rev-parse --git-common-dir 2>/dev/null)
fi
repo_hook="$common/hooks/${0##*/}"
"""

PASS_TEMPLATE = f"""#!/bin/sh
{PASS_MARK} (written by `developer-tags setup`).
# SPEC section 3: git's core.hooksPath hides the repo's own hooks; run this one.
{FIND_REPO_HOOK}if [ -n "$common" ] && [ -f "$repo_hook" ] && [ -x "$repo_hook" ]; then
    exec "$repo_hook" "$@"
fi
exit 0
"""

TEMPLATE = """#!/bin/sh
{mark} (written by `developer-tags setup`; it is rewritten on every setup).
# SPEC section 3: chain to the repo's own pre-push hook, then start the tag detached.
input=$(cat)
status=0
{find_repo_hook}if [ -n "$common" ] && [ -f "$repo_hook" ] && [ -x "$repo_hook" ]; then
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
    # -P: without it Python would import modules from the repo being pushed (D25).
    play = f"{_sh_quote(_sh_path(sys.executable))} -P -m developer_tags play --from-hook"
    stale = _sh_quote(_sh_path(cache_dir() / "stale"))
    return TEMPLATE.format(mark=MARK, find_repo_hook=FIND_REPO_HOOK, play=play, stale=stale)


def _git_config(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return _git("config", "--global", *args, check=check)


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    # Git writes UTF-8, whatever this system's own encoding is.
    return subprocess.run(
        ["git", *args], capture_output=True, encoding="utf-8", errors="replace", check=check
    )


def current_hooks_path() -> str | None:
    """core.hooksPath in the file `git config --global` writes to."""
    r = _git_config("--get", "core.hooksPath", check=False)
    return r.stdout.strip() or None


def _same(a: str, b: Path) -> bool:
    return Path(a).expanduser().resolve() == b.resolve()


def _shared_hooks_paths() -> list[str]:
    """Every core.hooksPath that isn't one repo's own: the system's, the user's, and those in files
    they include, which `git config --global --get` doesn't show."""
    r = _git("config", "--show-scope", "--get-all", "core.hooksPath", check=False)
    values = [line.partition("\t") for line in r.stdout.splitlines()]
    return [path for scope, _, path in values if scope in ("system", "global") and path]


def check_free() -> None:
    """Raise if git uses another global hooks folder (D22)."""
    for path in _shared_hooks_paths():
        if not _same(path, hooks_dir()):
            raise HookError(
                f"git already uses the global hooks folder {path}; "
                "developer-tags changed nothing.\n"
                "To add the tag, put this line in that folder's pre-push hook:\n"
                "  developer-tags play --from-hook &"
            )


def _write_scripts() -> Path:
    folder = hooks_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in {**dict.fromkeys(PASS_THROUGH, PASS_TEMPLATE), "pre-push": script()}.items():
        path = folder / name
        if name != "pre-push" and path.exists() and not _ours(path):
            continue  # another tool's, e.g. from `git lfs install`
        path.write_text(text, encoding="utf-8", newline="\n")
        path.chmod(0o755)
    return folder / "pre-push"


def _ours(path: Path) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    return MARK in text or PASS_MARK in text


def install() -> Path:
    check_free()
    path = _write_scripts()
    if not current_hooks_path():
        _git_config("core.hooksPath", _sh_path(hooks_dir()))
    return path


def refresh() -> None:
    """Rewrite the scripts an earlier version installed, so an upgrade reaches them."""
    if _ours(hooks_dir() / "pre-push"):
        _write_scripts()


def uninstall() -> bool:
    """Remove the hook and the git setting; returns whether git pointed at our folder."""
    folder = hooks_dir()
    existing = current_hooks_path()
    ours = bool(existing) and _same(existing, folder)
    if ours:
        _git_config("--unset", "core.hooksPath")
    for name in ("pre-push", *PASS_THROUGH):
        if _ours(folder / name):
            (folder / name).unlink()
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
    return ours
