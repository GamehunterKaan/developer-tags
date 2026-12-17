"""Rendering keeps the engine's own noise out of the user's terminal (SPEC §4)."""

from __future__ import annotations

import subprocess
import sys

from developer_tags import render


def test_quiet_hides_prints_and_a_childs_stderr(capfd):
    with render._quiet():
        print("flash-attn notice")
        print("SoX could not be found!", file=sys.stderr)
        # Like the sox package's os.popen('sox -h'): stdout piped, stderr inherited.
        subprocess.run(
            [sys.executable, "-c", "import sys; sys.stderr.write('not recognized\\n')"],
            stdout=subprocess.PIPE,
            check=True,
        )
    print("after")
    out, err = capfd.readouterr()
    assert out == "after\n"
    assert err == ""
