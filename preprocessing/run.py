"""Rebuild the four English preprocessing stages in order."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    for script in (
        "01_selection/scripts/select_leaflets.py",
        "01_selection/scripts/check_ph.py",
        "02_extraction/scripts/prepare.py",
        "03_passages/scripts/chunk.py",
        "04_final/scripts/verify.py",
    ):
        subprocess.run(
            [sys.executable, str(HERE / script)], cwd=HERE.parent, check=True
        )
