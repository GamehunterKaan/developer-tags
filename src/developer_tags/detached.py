"""The detached player process when a setting needs more than the bare player (SPEC §5).

`python -m developer_tags.detached [--music-only] [--duck LEVEL] PLAYER...`: with `--music-only`
it plays nothing unless a media player is playing (D64, D65); with `--duck` it lowers other audio
around the player (D61). A push waits for none of this.
"""

from __future__ import annotations

import argparse
import subprocess


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="developer_tags.detached")
    p.add_argument("--music-only", action="store_true")
    p.add_argument("--duck", type=float, metavar="LEVEL")
    p.add_argument("player", nargs=argparse.REMAINDER)
    args = p.parse_args(argv)
    if args.music_only:
        from . import media

        if not media.music_playing():
            return
    if args.duck is not None:
        from . import duck

        duck.run(args.duck, args.player)
    else:
        subprocess.run(args.player)


if __name__ == "__main__":
    main()
