"""The detached player process (SPEC §5).

`python -m developer_tags.detached [--music-only] [--duck LEVEL] [--volume V] PLAYER...`: with
`--music-only` it plays nothing unless a media player is playing (D64, D65); with `--duck` it
lowers other audio around the player (D61); with `--volume` it sets the player's own volume once it
plays (Windows, D73). A push waits for none of this, and nobody sees it fail: errors go to the log.
"""

from __future__ import annotations

import argparse

from . import duck
from .config import log


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="developer_tags.detached")
    p.add_argument("--music-only", action="store_true")
    p.add_argument("--duck", type=float, metavar="LEVEL")
    p.add_argument("--volume", type=float)
    p.add_argument("player", nargs=argparse.REMAINDER)
    args = p.parse_args(argv)
    if args.music_only:
        from . import media

        if not media.music_playing():
            return
    try:
        if args.duck is not None:
            duck.run(args.duck, args.player, volume=args.volume)
        else:
            duck.play_player(args.player, args.volume)
    except Exception as e:  # noqa: BLE001
        log(f"playing failed: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
