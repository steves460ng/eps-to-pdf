"""Build standalone eps2pdf executables with PyInstaller.

    pip install -e '.[build,gui]'
    python build_exe.py              # builds both eps2pdf and eps2pdf-gui
    python build_exe.py --target cli # CLI only
    python build_exe.py --target gui # GUI only

The results are dist/eps2pdf and dist/eps2pdf-gui (.exe on Windows).
PyInstaller does not cross-compile: build on each OS you want to ship for.
Ghostscript is not bundled; it must be installed on the machine that runs the executable.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS_DIR = ROOT / "src" / "eps2pdf" / "assets"
ICON_ICO = ASSETS_DIR / "icon.ico"


def _common_args() -> list[str]:
    args = [
        "--onefile",
        "--clean",
        "--noconfirm",
        "--paths", str(ROOT / "src"),
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
    ]
    if sys.platform == "win32" and ICON_ICO.is_file():
        args += ["--icon", str(ICON_ICO)]
    return args


def _run_pyinstaller(args: list[str]) -> None:
    subprocess.run([sys.executable, "-m", "PyInstaller", *args], check=True)


def build_cli() -> None:
    _run_pyinstaller([
        str(ROOT / "packaging" / "eps2pdf_entry.py"),
        "--name", "eps2pdf",
        "--console",
        "--exclude-module", "PySide6",
        *_common_args(),
    ])


def build_gui() -> None:
    args = [
        str(ROOT / "packaging" / "eps2pdf_gui_entry.py"),
        "--name", "eps2pdf-gui",
        "--windowed",
        *_common_args(),
    ]
    if ASSETS_DIR.is_dir():
        args += ["--add-data", f"{ASSETS_DIR}{os.pathsep}eps2pdf/assets"]
    _run_pyinstaller(args)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build standalone eps2pdf executables with PyInstaller.")
    parser.add_argument(
        "--target",
        choices=("cli", "gui", "all"),
        default="all",
        help="Which executable(s) to build (default: all)",
    )
    args = parser.parse_args(argv)

    if args.target in ("cli", "all"):
        build_cli()
    if args.target in ("gui", "all"):
        build_gui()


if __name__ == "__main__":
    main()
