"""Build a standalone eps2pdf executable with PyInstaller.

    pip install -e '.[build]'
    python build_exe.py

The result is dist/eps2pdf (dist/eps2pdf.exe on Windows). PyInstaller does
not cross-compile: build on each OS you want to ship for. Ghostscript is not
bundled; it must be installed on the machine that runs the executable.
"""

from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent

PyInstaller.__main__.run([
    str(ROOT / "packaging" / "eps2pdf_entry.py"),
    "--name", "eps2pdf",
    "--onefile",
    "--console",
    "--clean",
    "--noconfirm",
    "--paths", str(ROOT / "src"),
    "--distpath", str(ROOT / "dist"),
    "--workpath", str(ROOT / "build"),
    "--specpath", str(ROOT / "build"),
])
