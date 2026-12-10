"""A silent stand-in for the audio player: records which clip it was asked to play."""

import os
import sys

with open(os.environ["FAKE_PLAYER_LOG"], "a", encoding="utf-8") as f:
    f.write(sys.argv[1] + "\n")
