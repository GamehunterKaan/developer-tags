"""Lowering other audio while a tag plays (SPEC §5, D61-D63).

Runs in the detached player process (`developer_tags.detached --duck LEVEL PLAYER...`): lowers
every other app's audio, runs the player and restores. The volumes before lowering are saved to a
file in the cache folder, so a player killed mid-tag is restored by the next tag, `duck off` or
`uninstall`.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

from .config import cache_dir, log

# A tag lasts a few seconds; a holder older than this was killed without restoring.
HOLDER_TIMEOUT = 60.0
LOCK_TIMEOUT = 10.0
# A call that hangs (macOS waiting on its Automation prompt) must not hold the tag back for long.
CALL_TIMEOUT = 5.0
# How long the Windows player may take to open its audio session.
PLAYER_SESSION_TIMEOUT = 3.0


class Windows:
    """Every other app's audio session (WASAPI, through pycaw), keyed by process id.

    Never the tag's own player: Windows remembers each app's volume, so a player lowered by an
    overlapping tag that exits before the restore would keep playing every later tag quietly.
    """

    PLAYER = "powershell.exe"  # play.py's Windows player

    def _sessions(self) -> dict[str, object]:
        from pycaw.pycaw import AudioUtilities

        return {
            str(s.ProcessId): s.SimpleAudioVolume
            for s in AudioUtilities.GetAllSessions()
            if s.Process is not None and s.Process.name().lower() != self.PLAYER
        }

    def set_player_volume(self, pid: int, volume: float) -> None:
        """Set the player's own volume once it opens its session (D73); this also repairs one an
        earlier version left low."""
        from pycaw.pycaw import AudioUtilities

        end = time.monotonic() + PLAYER_SESSION_TIMEOUT
        while time.monotonic() < end:
            for s in AudioUtilities.GetAllSessions():
                if s.ProcessId == pid:
                    if abs(s.SimpleAudioVolume.GetMasterVolume() - volume) > 0.005:
                        s.SimpleAudioVolume.SetMasterVolume(volume, None)
                    return
            time.sleep(0.05)

    def lower(self, level: float) -> dict:
        saved = {}
        for key, volume in self._sessions().items():
            saved[key] = volume.GetMasterVolume()
            volume.SetMasterVolume(saved[key] * level, None)
        return saved

    def restore(self, saved: dict) -> None:
        for key, volume in self._sessions().items():
            if key in saved:
                volume.SetMasterVolume(saved[key], None)


class Linux:
    """Every other PulseAudio or PipeWire stream (`pactl`); nothing without a sound server.

    Never the tag's own player, which PulseAudio would otherwise remember lowered (see Windows).
    """

    PLAYERS = ("paplay", "pw-play", "aplay")  # play.py's Linux players

    def _streams(self) -> dict[str, list[int]]:
        if not shutil.which("pactl"):
            return {}
        r = subprocess.run(
            ["pactl", "-f", "json", "list", "sink-inputs"],
            capture_output=True,
            text=True,
            timeout=CALL_TIMEOUT,
        )
        if r.returncode != 0:  # no sound server: the player falls back to aplay
            return {}
        return {
            str(s["index"]): [ch["value"] for ch in s["volume"].values()]
            for s in json.loads(r.stdout or "[]")
            if s.get("properties", {}).get("application.process.binary") not in self.PLAYERS
        }

    def _set(self, key: str, values: list[int]) -> None:
        cmd = ["pactl", "set-sink-input-volume", key, *map(str, values)]
        subprocess.run(cmd, capture_output=True, timeout=CALL_TIMEOUT)

    def lower(self, level: float) -> dict:
        saved = self._streams()
        for key, values in saved.items():
            self._set(key, [int(v * level) for v in values])
        return saved

    def restore(self, saved: dict) -> None:
        for key in self._streams():
            if key in saved:
                self._set(key, saved[key])


class Mac:
    """The Music and Spotify apps' own volume (AppleScript), only when they're already running.

    `tell application` would launch an app that isn't running, hence the pgrep first.
    """

    APPS = ("Music", "Spotify")

    def _running(self) -> list[str]:
        return [a for a in self.APPS if subprocess.run(["pgrep", "-x", a]).returncode == 0]

    def _osa(self, app: str, command: str) -> str:
        script = f'tell application "{app}" to {command}'
        r = subprocess.run(
            ["osascript", "-e", script], capture_output=True, text=True, timeout=CALL_TIMEOUT
        )
        return r.stdout.strip()

    def lower(self, level: float) -> dict:
        saved = {}
        for app in self._running():
            volume = self._osa(app, "get sound volume")
            if volume.isdigit():
                saved[app] = int(volume)
                self._osa(app, f"set sound volume to {round(int(volume) * level)}")
        return saved

    def restore(self, saved: dict) -> None:
        for app in self._running():
            if app in saved:
                self._osa(app, f"set sound volume to {saved[app]}")


class Recorder:
    """Test seam (D40): records lower and restore calls instead of touching real audio."""

    def __init__(self, path: str) -> None:
        self.path = Path(path)

    def _write(self, line: str) -> None:
        with self.path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    def lower(self, level: float) -> dict:
        self._write(f"lower {level}")
        return {"app": 1.0}

    def restore(self, saved: dict) -> None:
        self._write(f"restore {json.dumps(saved)}")

    def set_player_volume(self, pid: int, volume: float) -> None:
        self._write(f"player volume {volume}")


def backend():
    if os.environ.get("DEVELOPER_TAGS_DUCK_LOG"):
        return Recorder(os.environ["DEVELOPER_TAGS_DUCK_LOG"])
    if sys.platform == "win32":
        return Windows()
    if sys.platform == "darwin":
        return Mac()
    return Linux()


def state_path() -> Path:
    return cache_dir() / "duck.json"


@contextlib.contextmanager
def _locked() -> Iterator[None]:
    """One process at a time reads and writes the state file."""
    lock = cache_dir() / "duck.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    end = time.monotonic() + LOCK_TIMEOUT
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            if time.monotonic() > end:  # left by a killed process
                lock.unlink(missing_ok=True)
            time.sleep(0.01)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def _read() -> dict | None:
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None


def _write(state: dict | None) -> None:
    if state is None:
        state_path().unlink(missing_ok=True)
    else:
        state_path().write_text(json.dumps(state), encoding="utf-8")


def begin(level: float, b=None, now: float | None = None) -> float:
    """Lower other audio unless another tag already did; returns this holder's token."""
    b = b or backend()
    now = time.time() if now is None else now
    with _locked():
        state = _read()
        if state:
            state["holders"] = [h for h in state["holders"] if now - h < HOLDER_TIMEOUT]
            if not state["holders"]:  # left by a killed player
                b.restore(state["saved"])
                state = None
        if state is None:
            state = {"saved": b.lower(level), "holders": []}
        state["holders"].append(now)
        _write(state)
    return now


def end(token: float, b=None) -> None:
    """Restore other audio once the last tag playing has ended."""
    b = b or backend()
    with _locked():
        state = _read()
        if not state:
            return
        if token in state["holders"]:
            state["holders"].remove(token)
        if not state["holders"]:
            b.restore(state["saved"])
            state = None
        _write(state)


def restore_leftover(b=None) -> None:
    """Restore and forget whatever a killed player left lowered (`duck off`, `uninstall`)."""
    with _locked():
        state = _read()
        if state:
            (b or backend()).restore(state["saved"])
            _write(None)


def play_player(player: list[str], volume: float | None = None, b=None) -> None:
    """Run the player; with `volume`, set its own volume once it plays (Windows, D73)."""
    proc = subprocess.Popen(player)
    if volume is not None:
        b = b or backend()
        if hasattr(b, "set_player_volume"):
            try:
                b.set_player_volume(proc.pid, volume)
            except Exception as e:  # noqa: BLE001
                log(f"setting the player's volume failed: {type(e).__name__}: {e}")
    proc.wait()


def run(level: float, player: list[str], b=None, volume: float | None = None) -> None:
    """Lower, play, restore. Failing to lower or restore never stops the tag."""
    b = b or backend()
    token = None
    try:
        token = begin(level, b)
    except Exception as e:  # noqa: BLE001
        log(f"duck: lowering failed: {type(e).__name__}: {e}")
    try:
        play_player(player, volume, b)
    finally:
        if token is not None:
            try:
                end(token, b)
            except Exception as e:  # noqa: BLE001
                log(f"duck: restoring failed: {type(e).__name__}: {e}")
