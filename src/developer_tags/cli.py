"""The developer-tags command (SPEC §7)."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from . import config, hook
from .config import Settings, SettingsError
from .render import RenderError


def _git_user_name() -> str:
    r = subprocess.run(
        ["git", "config", "user.name"], capture_output=True, encoding="utf-8", errors="replace"
    )
    return r.stdout.strip()


def _interactive() -> bool:
    """Whether someone can answer setup's questions."""
    if not sys.stdin.isatty():
        return False
    if sys.platform != "win32":
        return True
    # Windows calls NUL a terminal, too, but only a real console has a mode.
    import ctypes
    import msvcrt

    handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))
    return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(ctypes.c_ulong())))


def _ask_name(default: str) -> str:
    prompt = f"Your name, as the tags should say it [{default}]: " if default else "Your name: "
    while True:
        try:
            answer = input(prompt).strip() or default
        except EOFError:  # no terminal
            if not default:
                raise SettingsError("setup needs your name: pass --name NAME") from None
            return default
        if answer:
            return answer


def _ask_yes_no(question: str, default: bool) -> bool:
    answer = input(f"{question} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    return answer.startswith("y") if answer else default


def _percent(text: str) -> float:
    """A volume given in percent, 1 to 100, as a fraction (D73)."""
    value = int(text.strip().rstrip("%"))
    if not 1 <= value <= 100:
        raise ValueError(text)
    return value / 100


def _ask_volume(default: float) -> float:
    while True:
        answer = input(f"Tag volume, 1-100% [{default:.0%}]: ").strip()
        if not answer:
            return default
        try:
            return _percent(answer)
        except ValueError:
            pass


def _ask_engine(default: str) -> str:
    print("Voice engine: qwen (local, free; needs the qwen extra)")
    print("              elevenlabs (ElevenLabs' cloud; sends the tag lines with your name, uses")
    print("              your credits, needs ELEVENLABS_API_KEY)")
    while True:
        answer = input(f"Engine [{default}]: ").strip().lower() or default
        if answer in config.ENGINES:
            return answer


def _pick_elevenlabs_voice(current: str) -> str:
    from . import elevenlabs

    found = elevenlabs.voices(elevenlabs.api_key())
    if not found:
        raise RenderError("your ElevenLabs account has no voices: add one at elevenlabs.io")
    ids = [v for v, _ in found]
    default = ids.index(current) + 1 if current in ids else 1
    for i, (voice_id, name) in enumerate(found, 1):
        print(f"  {i:>2}. {name} ({voice_id})")
    while True:
        answer = input(f"ElevenLabs voice [{default}]: ").strip() or str(default)
        if answer.isdigit() and 1 <= int(answer) <= len(found):
            return ids[int(answer) - 1]


def cmd_setup(args: argparse.Namespace) -> int:
    from . import render

    try:
        hook.check_free()  # before changing anything (D22)
    except hook.HookError as e:
        print(e, file=sys.stderr)
        return 1
    # A file that can't be read stops setup here: writing defaults would erase the tags in it.
    settings = config.load() if config.config_path().exists() else None
    name = args.name or _ask_name(settings.name if settings else _git_user_name())
    stored = settings is not None
    if settings is None:
        settings = Settings(name=name)
    settings.name = name
    # D69, D72: the engine, and for ElevenLabs the voice, checked before anything is saved.
    if args.engine:
        settings.engine = args.engine
    elif _interactive():
        # A first setup defaults to an engine that can work here.
        default = (
            settings.engine if stored else ("qwen" if render.qwen_installed() else "elevenlabs")
        )
        settings.engine = _ask_engine(default)
    if settings.engine == "qwen" and not render.qwen_installed():
        raise RenderError(f"the local voice needs the qwen extra (D71): {render.QWEN_EXTRA}")
    if settings.engine == "elevenlabs":
        from . import elevenlabs

        key = elevenlabs.api_key()
        elevenlabs.check_model(key, settings.elevenlabs_model)
        if args.elevenlabs_voice:
            settings.elevenlabs_voice = args.elevenlabs_voice
        elif _interactive():
            settings.elevenlabs_voice = _pick_elevenlabs_voice(settings.elevenlabs_voice)
        if not settings.elevenlabs_voice:
            raise RenderError("pick an ElevenLabs voice: setup --elevenlabs-voice VOICE_ID")
    # D63, D66: asked in a terminal; a re-run keeps the stored answer as the default.
    if args.duck is not None:
        settings.duck = args.duck
    elif _interactive():
        settings.duck = _ask_yes_no("Lower other audio while a tag plays?", settings.duck)
    if args.music_only is not None:
        settings.music_only = args.music_only
    elif _interactive():
        settings.music_only = _ask_yes_no(
            "Play tags only while music is playing?", settings.music_only
        )
    if args.volume is not None:
        settings.volume = args.volume
    elif _interactive():
        settings.volume = _ask_volume(settings.volume)
    config.save(settings)
    print(f"settings: {config.config_path()}")
    print(f"hook: {hook.install()}")
    count = render.render(settings)
    print(f"rendered {count} clip(s) into {config.clips_dir()}")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    from . import render

    settings = config.load()
    hook.refresh()
    count = render.render(settings)
    print(f"rendered {count} clip(s) into {config.clips_dir()}")
    return 0


def cmd_play(args: argparse.Namespace) -> int:
    from . import play

    if args.from_hook:
        # Never fail or print into a push (D8, D25): errors go to the log.
        try:
            play.play(config.load(), from_hook=True, dry_run=args.dry_run)
        except Exception as e:  # noqa: BLE001
            config.log(f"play --from-hook: {type(e).__name__}: {e}")
        return 0
    try:
        print(play.play(config.load(), from_hook=False, dry_run=args.dry_run))
    except (SettingsError, play.PlayError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


def _set_muted(muted: bool) -> int:
    settings = config.load()
    settings.muted = muted
    config.save(settings)
    print("muted" if muted else "unmuted")
    return 0


def _restore_audio() -> None:
    from . import duck

    try:
        duck.restore_leftover()
    except Exception as e:  # noqa: BLE001
        print(f"couldn't restore other audio's volume: {type(e).__name__}: {e}", file=sys.stderr)


def cmd_duck(args: argparse.Namespace) -> int:
    settings = config.load()
    settings.duck = args.state == "on"
    config.save(settings)
    if not settings.duck:
        _restore_audio()
    print(
        f"other audio is lowered to {settings.duck_level:.0%} while a tag plays"
        if settings.duck
        else "other audio is left alone"
    )
    return 0


def cmd_volume(args: argparse.Namespace) -> int:
    settings = config.load()
    if args.percent is not None:
        settings.volume = args.percent
        config.save(settings)
    print(f"tags play at {settings.volume:.0%}")
    return 0


def cmd_music_only(args: argparse.Namespace) -> int:
    settings = config.load()
    settings.music_only = args.state == "on"
    config.save(settings)
    print(
        "pushes play a tag only while music is playing"
        if settings.music_only
        else "every push plays a tag"
    )
    return 0


def _model_cache() -> Path | None:
    try:
        from huggingface_hub.constants import HF_HUB_CACHE
    except ImportError:
        return None
    from .clips import MODEL_ID

    path = Path(HF_HUB_CACHE) / ("models--" + MODEL_ID.replace("/", "--"))
    return path if path.exists() else None


def cmd_uninstall(args: argparse.Namespace) -> int:
    _restore_audio()  # before the state file goes with the cache folder
    if hook.uninstall():
        print("removed the hook and git's core.hooksPath setting")
    config_file = config.config_path()
    if config_file.exists():
        config_file.unlink()
        print(f"removed {config_file}")
    cache = config.cache_dir()
    if cache.exists():
        shutil.rmtree(cache)
        print(f"removed {cache}")
    folder = config.config_dir()
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
    model = _model_cache()
    if model:
        # The Hugging Face cache links snapshot files to blobs: count each file once.
        size = sum(p.stat().st_size for p in model.rglob("*") if p.is_file() and not p.is_symlink())
        print(f"kept the voice model ({size / 1e9:.1f} GB) at {model}; delete it to free the space")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="developer-tags", description="A spoken producer tag on every git push."
    )
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("setup", help="ask your name, install the hook, render the tags")
    s.add_argument("--name", help="your name, as the tags should say it (skips the question)")
    s.add_argument("--engine", choices=config.ENGINES, help="the voice engine (skips the question)")
    s.add_argument("--elevenlabs-voice", metavar="VOICE_ID", help="the ElevenLabs voice to use")
    s.add_argument(
        "--duck",
        action=argparse.BooleanOptionalAction,
        help="lower other audio while a tag plays (skips the question)",
    )
    s.add_argument(
        "--music-only",
        action=argparse.BooleanOptionalAction,
        help="play tags only while music is playing (skips the question)",
    )
    s.add_argument(
        "--volume", type=_percent, metavar="PERCENT", help="the tags' volume (skips the question)"
    )
    s.set_defaults(func=cmd_setup)
    s = sub.add_parser("render", help="render missing clips after editing the settings")
    s.set_defaults(func=cmd_render)
    s = sub.add_parser("play", help="play a random tag now")
    s.add_argument("--dry-run", action="store_true", help="print the pick, play nothing")
    s.add_argument("--from-hook", action="store_true", help=argparse.SUPPRESS)
    s.set_defaults(func=cmd_play)
    s = sub.add_parser("off", help="mute: pushes play nothing")
    s.set_defaults(func=lambda a: _set_muted(True))
    s = sub.add_parser("on", help="unmute")
    s.set_defaults(func=lambda a: _set_muted(False))
    s = sub.add_parser("duck", help="lower other audio while a tag plays: on or off")
    s.add_argument("state", choices=["on", "off"])
    s.set_defaults(func=cmd_duck)
    s = sub.add_parser("music-only", help="play tags only while music is playing: on or off")
    s.add_argument("state", choices=["on", "off"])
    s.set_defaults(func=cmd_music_only)
    s = sub.add_parser("volume", help="show or set the tags' volume, 1-100 (percent)")
    s.add_argument("percent", type=_percent, nargs="?")
    s.set_defaults(func=cmd_volume)
    s = sub.add_parser("uninstall", help="remove the hook, settings and clips; keep the model")
    s.set_defaults(func=cmd_uninstall)
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        # Redirected on Windows, they can't print every name.
        stream.reconfigure(errors="backslashreplace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (SettingsError, RenderError) as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
