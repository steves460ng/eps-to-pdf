"""Conversion core: wraps Ghostscript's pdfwrite device.

pdfwrite translates PostScript painting operators (paths, fills, strokes,
text, shadings) into the equivalent PDF operators, so vector artwork stays
vector. The options below additionally make sure nothing is rasterised,
downsampled or re-compressed lossily on the way.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

GS_CANDIDATES = ("gs", "gswin64c", "gswin32c")


class ConversionError(RuntimeError):
    pass


def find_ghostscript(explicit: str | None = None) -> str:
    """Return the Ghostscript executable path, or raise ConversionError."""
    for name in (explicit, os.environ.get("EPS2PDF_GS"), *GS_CANDIDATES):
        if not name:
            continue
        path = shutil.which(name)
        if path:
            return path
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
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        detail = (proc.stderr or proc.stdout).strip()
        raise ConversionError(f"{src} 변환 실패 (Ghostscript 종료 코드 {proc.returncode})\n{detail}")
    os.replace(tmp, dst)
    return dst
