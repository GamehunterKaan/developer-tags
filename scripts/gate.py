"""The gate (D26): ruff format check, ruff lint, pytest without the model. Run before every push."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = [
    ["ruff", "format", "--check", "."],
    ["ruff", "check", "."],
    ["pytest", "-q"],
]


def main() -> int:
    for step in STEPS:
        print("gate:", " ".join(step), flush=True)
        if subprocess.run([sys.executable, "-m", *step], cwd=ROOT).returncode != 0:
            print("gate: FAILED at", " ".join(step), file=sys.stderr)
            return 1
    print("gate: passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
