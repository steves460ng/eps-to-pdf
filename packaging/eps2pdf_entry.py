"""PyInstaller entry point (PyInstaller needs a script, not a package)."""

from eps2pdf.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
