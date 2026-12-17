"""Set up the project environment and launch the terminal app."""

import subprocess
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent
VENV_DIR = ROOT_DIR / ".venv"
VENV_PYTHON = (
    VENV_DIR / "Scripts" / "python.exe"
    if sys.platform == "win32"
    else VENV_DIR / "bin" / "python"
)


def main() -> int:
    if sys.version_info < (3, 12):
        print("Python 3.12 or newer is required to run this project.", file=sys.stderr)
        return 1

    if not VENV_PYTHON.is_file():
        subprocess.check_call(
            [sys.executable, "-m", "venv", str(VENV_DIR)],
            cwd=ROOT_DIR,
        )

    subprocess.check_call(
        [
            str(VENV_PYTHON),
            "-m",
            "pip",
            "install",
            "-r",
            str(ROOT_DIR / "requirements.txt"),
        ],
        cwd=ROOT_DIR,
    )
    subprocess.check_call(
        [
            str(VENV_PYTHON),
            "-c",
            "from kaleido import get_chrome_sync; get_chrome_sync()",
        ],
        cwd=ROOT_DIR,
    )
    return subprocess.call(
        [str(VENV_PYTHON), str(ROOT_DIR / "main.py")],
        cwd=ROOT_DIR,
    )


if __name__ == "__main__":
    raise SystemExit(main())
