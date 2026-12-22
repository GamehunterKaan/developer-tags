"""Is a media player playing right now? For `music_only` (SPEC §5, D64, D65).

Anything but a confirmed Playing counts as not playing: when the check can't tell, the tag stays
silent (D65). Runs in the detached player process, never in the push itself.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

from .config import log

CALL_TIMEOUT = 5.0


def _windows() -> bool:
    import asyncio

    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
    )

    async def any_playing() -> bool:
        manager = await Manager.request_async()
        return any(
            s.get_playback_info().playback_status == Status.PLAYING for s in manager.get_sessions()
        )

    return asyncio.run(asyncio.wait_for(any_playing(), CALL_TIMEOUT))


def _gdbus(*args: str) -> str:
    cmd = ["gdbus", "call", "--session", *args]
    return subprocess.run(
        cmd, capture_output=True, text=True, check=True, timeout=CALL_TIMEOUT
    ).stdout


def _linux() -> bool:
    if not shutil.which("gdbus"):
        raise RuntimeError("gdbus not found: can't ask MPRIS players")
    names = _gdbus(
        "--dest", "org.freedesktop.DBus", "--object-path", "/org/freedesktop/DBus",
        "--method", "org.freedesktop.DBus.ListNames",
    )  # fmt: skip
    for name in re.findall(r"'(org\.mpris\.MediaPlayer2\.[^']+)'", names):
        try:
            status = _gdbus(
                "--dest", name, "--object-path", "/org/mpris/MediaPlayer2",
                "--method", "org.freedesktop.DBus.Properties.Get",
                "org.mpris.MediaPlayer2.Player", "PlaybackStatus",
            )  # fmt: skip
        except subprocess.SubprocessError as e:  # one broken player doesn't speak for the others
            log(f"music check: {name}: {type(e).__name__}: {e}")
            continue
        if "'Playing'" in status:
            return True
    return False


def _mac() -> bool:
    for app in ("Music", "Spotify"):
        if subprocess.run(["pgrep", "-x", app], capture_output=True).returncode != 0:
            continue  # `tell application` would launch it
        script = f'tell application "{app}" to player state as string'
        r = subprocess.run(
            ["osascript", "-e", script], capture_output=True, text=True, timeout=CALL_TIMEOUT
        )
        if r.stdout.strip() == "playing":
            return True
    return False


def music_playing() -> bool:
    fake = os.environ.get("DEVELOPER_TAGS_MUSIC")  # test seam (D40): "playing" or anything else
    if fake is not None:
        return fake == "playing"
    try:
        if sys.platform == "win32":
            return _windows()
        if sys.platform == "darwin":
            return _mac()
        return _linux()
    except Exception as e:  # noqa: BLE001 - can't tell: stay silent (D65)
        log(f"music check failed: {type(e).__name__}: {e}")
        return False
