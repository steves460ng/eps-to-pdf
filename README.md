# eps2pdf

A command-line tool that converts EPS files to PDF **while keeping all vector content intact**.

Conversion goes through Ghostscript's `pdfwrite` device, which turns PostScript painting operators into the equivalent PDF operators. On top of that, the tool sets options so nothing is rasterized or degraded along the way:

| Content in the EPS | Result in the PDF |
|---|---|
| Paths (lines, Bézier curves, fills, strokes) | PDF path operators (`m`, `l`, `c`, `re`, `f`, `S`), never images |
| Text | Stays text, with **every font embedded** (including the 14 standard fonts like Helvetica) |
| Gradients (`shfill`) | PDF smooth shading objects (resolution-independent) |
| CMYK / spot colors | Kept as authored, no color conversion |
| Raster images already in the EPS | Original resolution, lossless (Flate) compression, no downsampling or JPEG re-encoding |
| Page size | Same as the EPS `%%BoundingBox` (`-dEPSCrop`) |

## Requirements

- Python 3.9+
- [Ghostscript](https://ghostscript.com/) 9.5x or later
  - macOS: `brew install ghostscript`
  - Ubuntu/Debian: `sudo apt install ghostscript`
  - Windows: install from the official site, and if `gswin64c` is not on your PATH, pass its location with `--gs`

## Installation

```bash
pip install git+https://github.com/steves460ng/eps-to-pdf
```

## Standalone executable (PyInstaller)

You can build a single-file executable that runs without Python installed.

**Windows** (only Python 3.9+ needs to be installed beforehand; run the scripts by double-clicking or from `cmd` in the repo folder):

1. `install_packages.bat`: creates a private virtual env `.venv-build`, installs eps2pdf, PyInstaller, pytest and pypdf into it, and installs Ghostscript with winget if it is missing (if winget is unavailable or fails, it prints the download link instead).
2. `build_windows.bat`: builds `dist\eps2pdf.exe` and checks that it runs. If step 1 has not been run yet, it runs it first.

To run the tests on Windows: `.venv-build\Scripts\python -m pytest`.

**Other OS:**

```bash
pip install -e '.[build]'
python build_exe.py
```

The result is `dist/eps2pdf` (`dist/eps2pdf.exe` on Windows). Things to know:

- **Ghostscript is not bundled.** It must be installed on the machine that runs the executable. eps2pdf finds it on PATH, and also looks in the usual install locations that are often not on PATH (`C:\Program Files\gs\gs*\bin` on Windows, picking the newest version; Homebrew/MacPorts paths on macOS). Otherwise pass `--gs`.
- **Build on each OS you ship for.** PyInstaller does not cross-compile: the Windows `.exe` has to be built on Windows.
- The macOS executable is not signed, so Gatekeeper may block it on first run (right-click → Open, or `xattr -d com.apple.quarantine eps2pdf`).

## Usage

```bash
eps2pdf figure.eps                    # -> figure.pdf
eps2pdf figure.eps -o out/fig.pdf     # set the output path
eps2pdf a.eps b.eps -d pdf/           # several files into one folder
eps2pdf figures/ -r -d pdf/           # every EPS in a folder, including subfolders
eps2pdf figures/ -f                   # overwrite existing PDFs
```

| Option | Description |
|---|---|
| `-o, --output` | Output PDF path (single input only) |
| `-d, --outdir` | Output folder (default: next to the input file) |
| `-r, --recursive` | Include subfolders when an input is a folder |
| `-f, --force` | Overwrite existing PDFs (without it, they are skipped) |
| `--gs PATH` | Path to the Ghostscript executable (can also be set with the `EPS2PDF_GS` environment variable) |
| `-q, --quiet` | Hide progress messages |

Exit codes: `0` success, `1` some files failed or were skipped, `2` bad arguments or no input, `3` Ghostscript not found.

## Tests

```bash
pip install -e '.[test]'
pytest
```

The tests convert a sample EPS containing curves, CMYK fills, text and a gradient, then check that the resulting PDF has no raster images, uses vector path and text operators, embeds its fonts, keeps the shading object, keeps the CMYK colors, and matches the BoundingBox page size.
