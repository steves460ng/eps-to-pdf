"""Conversion core: wraps Ghostscript's pdfwrite device.

pdfwrite translates PostScript painting operators (paths, fills, strokes,
text, shadings) into the equivalent PDF operators, so vector artwork stays
vector. The options below additionally make sure nothing is rasterised,
downsampled or re-compressed lossily on the way.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

GS_CANDIDATES = ("gs", "gswin64c", "gswin32c")
EPS_SUFFIXES = {".eps", ".epsf", ".epsi", ".ps"}


class ConversionError(RuntimeError):
    pass


def _version_key(path: Path) -> tuple[int, ...]:
    # .../gs/gs10.02.1/bin/gswin64c.exe -> (10, 2, 1)
    m = re.search(r"gs(\d+(?:\.\d+)*)", path.parent.parent.name)
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def _default_install_locations() -> list[Path]:
    """Usual Ghostscript install paths that are often not on PATH.

    The Windows installer does not add Ghostscript to PATH, and a
    double-clicked/standalone executable on macOS does not see Homebrew's PATH.
    """
    found: list[Path] = []
    if sys.platform == "win32":
        for env in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
            root = os.environ.get(env)
            if not root:
                continue
            for exe in ("gswin64c.exe", "gswin32c.exe"):
                found += sorted(Path(root, "gs").glob(f"gs*/bin/{exe}"), key=_version_key, reverse=True)
    else:
        found += [Path(p) for p in ("/opt/homebrew/bin/gs", "/usr/local/bin/gs", "/opt/local/bin/gs", "/usr/bin/gs")]
    return [p for p in found if p.is_file()]


def find_ghostscript(explicit: str | None = None) -> str:
    """Return the Ghostscript executable path, or raise ConversionError."""
    if explicit:
        path = shutil.which(explicit)
        if path:
            return path
        raise ConversionError(f"지정한 Ghostscript를 찾을 수 없습니다: {explicit}")
    for name in (os.environ.get("EPS2PDF_GS"), *GS_CANDIDATES):
        if not name:
            continue
        path = shutil.which(name)
        if path:
            return path
    for path in _default_install_locations():
        return str(path)
    raise ConversionError(
        "Ghostscript를 찾을 수 없습니다. 설치 후 PATH에 추가하거나 "
        "--gs 옵션 / EPS2PDF_GS 환경변수로 경로를 지정하세요."
    )


# Options that keep the output a faithful, vector-preserving copy of the EPS.
VECTOR_PRESERVING_OPTIONS = [
    "-dEPSCrop",                 # page size = EPS %%BoundingBox
    "-dCompatibilityLevel=1.7",
    # Fonts: keep text as real (vector) font glyphs, embedded.
    "-dEmbedAllFonts=true",
    "-dSubsetFonts=true",
    # Raster images that were already inside the EPS: keep them untouched
    # (no downsampling, lossless Flate instead of JPEG re-encoding).
    "-dDownsampleColorImages=false",
    "-dDownsampleGrayImages=false",
    "-dDownsampleMonoImages=false",
    "-dAutoFilterColorImages=false",
    "-dAutoFilterGrayImages=false",
    "-dColorImageFilter=/FlateEncode",
    "-dGrayImageFilter=/FlateEncode",
    "-dEncodeColorImages=true",
    "-dEncodeGrayImages=true",
    # Do not convert colours (keeps CMYK/spot colours as authored).
    "-sColorConversionStrategy=LeaveColorUnchanged",
]


def build_command(gs: str, src: Path, dst: Path, extra: list[str] | None = None) -> list[str]:
    return [
        gs,
        "-dSAFER",
        "-dBATCH",
        "-dNOPAUSE",
        "-dQUIET",
        "-sDEVICE=pdfwrite",
        *VECTOR_PRESERVING_OPTIONS,
        *(extra or []),
        f"-sOutputFile={dst}",
        # By default Ghostscript never embeds the 14 standard fonts
        # (Helvetica, Times, ...). Clear that list so every font is embedded
        # and the PDF renders identically everywhere.
        "-c",
        "<< /NeverEmbed [ ] >> setdistillerparams",
        "-f",
        str(src),
    ]


def collect_inputs(paths: Sequence[str | Path], recursive: bool = False) -> list[Path]:
    """Collect EPS files from file and/or folder paths."""
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            pattern = "**/*" if recursive else "*"
            files += sorted(f for f in p.glob(pattern) if f.is_file() and f.suffix.lower() in EPS_SUFFIXES)
        else:
            files.append(p)
    return files


def resolve_output_path(
    src: Path,
    *,
    output: str | Path | None = None,
    outdir: str | Path | None = None,
) -> Path:
    """Compute the destination PDF path for a single EPS source."""
    if output:
        return Path(output)
    if outdir:
        return Path(outdir) / (src.stem + ".pdf")
    return src.with_suffix(".pdf")


def convert(src: Path, dst: Path, gs: str | None = None, extra: list[str] | None = None) -> Path:
    """Convert one EPS file to PDF. Returns the output path."""
    src = Path(src)
    dst = Path(dst)
    if not src.is_file():
        raise ConversionError(f"입력 파일이 없습니다: {src}")
    gs_path = find_ghostscript(gs)
    dst.parent.mkdir(parents=True, exist_ok=True)

    # Write to a temp file first so a failed run never leaves a broken PDF.
    tmp = dst.with_name(dst.name + ".part")
    cmd = build_command(gs_path, src, tmp, extra)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    proc = subprocess.run(cmd, capture_output=True, text=True, creationflags=creationflags)
    if proc.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        detail = (proc.stderr or proc.stdout).strip()
        raise ConversionError(f"{src} 변환 실패 (Ghostscript 종료 코드 {proc.returncode})\n{detail}")
    os.replace(tmp, dst)
    return dst
