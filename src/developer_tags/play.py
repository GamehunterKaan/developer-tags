"""Picking and playing a clip (SPEC §5). Imports nothing heavy: this runs on every push."""

from __future__ import annotations

import os
import random
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from . import clips
from .config import Settings, cache_dir, clips_dir


class PlayError(Exception):
    """No clip to play, or no player on this system."""


def choose(settings: Settings, rng: random.Random | None = None) -> tuple[Path, bool]:
    """Pick a clip; returns (path, stale). Never the last one played when there is a choice."""
    rng = rng or random.Random()
    folder = clips_dir()
    present = {p.name for p in folder.glob("*.wav")} if folder.is_dir() else set()
    wanted = [c.file for c in clips.expected(settings)]
    matching = [f for f in wanted if f in present]
    stale = len(matching) < len(wanted)
    # Stale clips keep playing until the developer renders (D31).
    candidates = matching or sorted(present)
    if not candidates:
        raise PlayError("no clips: run developer-tags setup")
    last_file = cache_dir() / "last"
    last = last_file.read_text(encoding="utf-8").strip() if last_file.exists() else ""
    if len(candidates) > 1 and last in candidates:
        candidates = [c for c in candidates if c != last]
    pick = rng.choice(candidates)
    last_file.write_text(pick, encoding="utf-8")
    return folder / pick, stale


def player_command(clip: Path, volume: float = 1.0) -> list[str]:
    """The player for this OS at `volume` (D73). Windows' player has no volume option: the
    detached helper sets its volume once it plays (`developer_tags.detached --volume`)."""
    override = os.environ.get("DEVELOPER_TAGS_PLAYER")  # test seam (D40)
    if override:
        return [*shlex.split(override), str(clip)]
    if sys.platform == "win32":
        path = str(clip).replace("'", "''")
        script = f"(New-Object Media.SoundPlayer '{path}').PlaySync()"
        # The full path: Windows would first look for powershell.exe in the current folder, which
        # is the repo being pushed.
        root = os.environ.get("SystemRoot", r"C:\Windows")
        powershell = rf"{root}\System32\WindowsPowerShell\v1.0\powershell.exe"
        return [powershell, "-NoProfile", "-NonInteractive", "-Command", script]
    if sys.platform == "darwin":
        return ["afplay", "-v", f"{volume:g}", str(clip)]
    # Installed is not enough: paplay fails without a running sound server (docs/lessons.md),
    # so try each player found until one plays.
    found = [p for p in ("paplay", "pw-play", "aplay") if shutil.which(p)]
    if not found:
        raise PlayError("no audio player found (tried paplay, pw-play, aplay)")
    # aplay has no volume option; it runs only without a sound server.
    options = {"paplay": f"--volume={round(volume * 65536)} ", "pw-play": f"--volume={volume:g} "}
    chain = " || ".join(f'{p} {options.get(p, "")}"$1"' for p in found)
    return ["sh", "-c", chain, "developer-tags-player", str(clip)]


def start_detached(cmd: list[str]) -> None:
    kwargs: dict = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
        # Not the repo being pushed: Windows can't delete a folder a running process sits in.
        "cwd": Path(sys.executable).parent,
    }
    if sys.platform == "win32":
        # Not DETACHED_PROCESS: PowerShell started without a console exits at once, playing
        # nothing (docs/lessons.md). A hidden console of its own keeps it alive.
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(cmd, **kwargs)


def stale_marker() -> Path:
    return cache_dir() / "stale"


def play(settings: Settings, *, from_hook: bool, dry_run: bool) -> str:
    """Play one clip; returns a line describing the pick. Muted: nothing plays from the hook."""
    if from_hook and settings.muted:
        return "muted"
    clip, stale = choose(settings)
    marker = stale_marker()
    if stale:
        marker.write_text("", encoding="utf-8")
    elif marker.exists():
        marker.unlink()
    by_file = {c.file: c.text for c in clips.expected(settings)}
    line = f"{by_file.get(clip.name, '(stale clip)')} -> {clip}"
    if not dry_run:
        player = player_command(clip, settings.volume)
        # The checks run in the detached process, so the push waits for none of them (D61, D64).
        extra = []
        if from_hook and settings.music_only:  # a plain `play` always plays (D66)
            extra.append("--music-only")
        if settings.duck:
            extra += ["--duck", str(settings.duck_level)]
        if sys.platform == "win32":
            # Always set, even at 100%: Windows remembers the player's last volume (D73).
            extra += ["--volume", str(settings.volume)]
        start_detached([sys.executable, "-P", "-m", "developer_tags.detached", *extra, *player])
    return line
