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

- Python 3.9+ (not needed if you use the standalone executable)
- [Ghostscript](https://ghostscript.com/) 9.5x or later, installed on the machine that runs the conversion. See [Installing Ghostscript](#installing-ghostscript) below.

## Installation

```bash
pip install git+https://github.com/steves460ng/eps-to-pdf
```

To include the PySide6 desktop GUI:

```bash
pip install 'eps2pdf[gui] @ git+https://github.com/steves460ng/eps-to-pdf'
# or from a local clone:
pip install -e '.[gui]'
```

Run the GUI with:

```bash
eps2pdf-gui
```

## Standalone executable (PyInstaller)

You can build single-file executables (`eps2pdf` CLI and `eps2pdf-gui` PySide6 GUI) that run without Python installed.

**Windows** (only Python 3.9+ needs to be installed beforehand; run the scripts by double-clicking or from `cmd` in the repo folder):

1. `install_packages.bat`: creates a private virtual env `.venv-build`, installs eps2pdf, PySide6, PyInstaller, pytest and pypdf into it, and installs Ghostscript with winget if it is missing (if winget is unavailable or fails, it prints the download link instead).
2. `build_windows.bat`: builds `dist\eps2pdf.exe` and `dist\eps2pdf-gui.exe` and checks that they were created. If step 1 has not been run yet, it runs it first.

To run the tests on Windows: `.venv-build\Scripts\python -m pytest`.

**Other OS:**

```bash
pip install -e '.[build,gui]'
python build_exe.py              # builds both CLI and GUI
python build_exe.py --target cli # CLI only
python build_exe.py --target gui # GUI only
```

The results are `dist/eps2pdf` and `dist/eps2pdf-gui` (`dist/eps2pdf.exe` and `dist/eps2pdf-gui.exe` on Windows). Things to know:

- **Ghostscript is not bundled.** It must be installed on the machine that runs the executable. eps2pdf finds it on PATH, and also looks in the usual install locations that are often not on PATH (`C:\Program Files\gs\gs*\bin` on Windows, picking the newest version; Homebrew/MacPorts paths on macOS). Otherwise pass `--gs` (or choose it in the GUI).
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
| `--version` | Print the eps2pdf version |
| `-h, --help` | Show the help |

Exit codes: `0` success, `1` some files failed or were skipped, `2` bad arguments or no input, `3` Ghostscript not found.

## Installing Ghostscript

eps2pdf does the conversion by running Ghostscript, so Ghostscript must be installed separately. It is not bundled with eps2pdf or with the standalone executable.

**Official download page:** https://ghostscript.com/releases/gsdnld.html. Pick "Ghostscript AGPL Release" for your OS. The installers are hosted on Artifex's GitHub releases (https://github.com/ArtifexSoftware/ghostpdl-downloads/releases), which also lists older versions and checksums.

### Windows

1. On the download page, choose **Ghostscript for Windows (64 bit)**. The file is named like `gs<version>w64.exe` (for example `gs10031w64.exe` for 10.03.1).
   - Use the 32-bit installer (`gs<version>w32.exe`) only on 32-bit Windows.
2. Run the installer and keep the default location, `C:\Program Files\gs\gs<version>\`. The command-line executable is `bin\gswin64c.exe`.
3. The installer does not normally add Ghostscript to PATH. That's fine: eps2pdf looks in `C:\Program Files\gs\gs*\bin` on its own and uses the newest version there. If you installed it elsewhere, pass `--gs "D:\path\to\gswin64c.exe"` or set the `EPS2PDF_GS` environment variable.
4. Alternatively, `install_packages.bat` tries `winget install --id ArtifexSoftware.GhostScript --exact`. If winget is missing or that ID is not found, install from the download page instead. To check the current winget ID, run `winget search ghostscript`.

### macOS

```bash
brew install ghostscript
```

eps2pdf also looks in `/opt/homebrew/bin` (Apple Silicon), `/usr/local/bin` (Intel) and `/opt/local/bin` (MacPorts), so it works even when started from a place that does not see your shell's PATH.

### Linux

```bash
sudo apt install ghostscript        # Debian / Ubuntu
sudo dnf install ghostscript        # Fedora / RHEL
```

### Check the installation

```bash
gs --version          # macOS / Linux
gswin64c --version    # Windows (if on PATH)
```

### License

Ghostscript is dual-licensed: AGPL, or a commercial license from Artifex. Installing it yourself for your own use is unaffected. If you plan to **bundle Ghostscript inside software you distribute**, read https://ghostscript.com/licensing first: shipping the AGPL version inside a non-AGPL application may require a commercial license.

## Ghostscript command-line options used

For each file, eps2pdf runs the command below (on Windows the executable is `gswin64c`). You can run it by hand to get the same result, or adjust it.

```bash
gs -dSAFER -dBATCH -dNOPAUSE -dQUIET -sDEVICE=pdfwrite -dEPSCrop -dCompatibilityLevel=1.7 -dEmbedAllFonts=true -dSubsetFonts=true -dDownsampleColorImages=false -dDownsampleGrayImages=false -dDownsampleMonoImages=false -dAutoFilterColorImages=false -dAutoFilterGrayImages=false -dColorImageFilter=/FlateEncode -dGrayImageFilter=/FlateEncode -dEncodeColorImages=true -dEncodeGrayImages=true -sColorConversionStrategy=LeaveColorUnchanged -sOutputFile=output.pdf -c "<< /NeverEmbed [ ] >> setdistillerparams" -f input.eps
```

| Option | What it does |
|---|---|
| `-dSAFER` | Blocks the PostScript code from reading or writing arbitrary files (an EPS file is a program) |
| `-dBATCH -dNOPAUSE` | Exit when done, and don't wait for a key press between pages |
| `-dQUIET` | Suppress Ghostscript's startup messages |
| `-sDEVICE=pdfwrite` | Write PDF. This device translates PostScript drawing operators into PDF vector operators instead of rendering pixels |
| `-dEPSCrop` | Make the page exactly the size of the EPS `%%BoundingBox` (otherwise the figure is placed on a full Letter/A4 page) |
| `-dCompatibilityLevel=1.7` | Produce PDF 1.7 |
| `-dEmbedAllFonts=true` | Embed the fonts used, so text renders the same everywhere and stays selectable text |
| `-dSubsetFonts=true` | Embed only the glyphs actually used, to keep files small |
| `-dDownsampleColorImages=false`, `-dDownsampleGrayImages=false`, `-dDownsampleMonoImages=false` | Don't lower the resolution of bitmap images that are already in the EPS |
| `-dAutoFilterColorImages=false`, `-dAutoFilterGrayImages=false` | Don't let Ghostscript pick JPEG compression for images on its own |
| `-dColorImageFilter=/FlateEncode`, `-dGrayImageFilter=/FlateEncode` | Compress images losslessly (Flate/ZIP) instead of JPEG |
| `-dEncodeColorImages=true`, `-dEncodeGrayImages=true` | Apply the compression above (images stay lossless but not uncompressed) |
| `-sColorConversionStrategy=LeaveColorUnchanged` | Keep colors as authored: CMYK stays CMYK, spot colors stay spot colors |
| `-sOutputFile=output.pdf` | Output file. eps2pdf writes to `output.pdf.part` first and renames it only on success, so a failed run never leaves a broken PDF |
| `-c "<< /NeverEmbed [ ] >> setdistillerparams"` | Runs this PostScript before the input. By default Ghostscript never embeds the 14 standard fonts (Helvetica, Times, Courier, ...). Clearing that list embeds them too |
| `-f input.eps` | Marks the end of `-c` code and gives the input file |

## Tests

```bash
pip install -e '.[test]'
pytest
```

The tests convert a sample EPS containing curves, CMYK fills, text and a gradient, then check that the resulting PDF has no raster images, uses vector path and text operators, embeds its fonts, keeps the shading object, keeps the CMYK colors, and matches the BoundingBox page size.
