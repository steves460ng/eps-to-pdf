"""Command-line interface: eps2pdf INPUT... [-o OUT | -d DIR]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from eps2pdf import __version__
from eps2pdf.converter import ConversionError, convert, find_ghostscript

EPS_SUFFIXES = {".eps", ".epsf", ".epsi", ".ps"}


def collect_inputs(paths: list[str], recursive: bool) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            pattern = "**/*" if recursive else "*"
            files += sorted(f for f in p.glob(pattern) if f.is_file() and f.suffix.lower() in EPS_SUFFIXES)
        else:
            files.append(p)
    return files


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        prog="eps2pdf",
        description="EPS 파일을 벡터 정보를 그대로 유지한 PDF로 변환합니다 (Ghostscript pdfwrite 사용).",
    )
    ap.add_argument("inputs", nargs="+", help="EPS 파일 또는 EPS 파일이 든 폴더")
    out = ap.add_mutually_exclusive_group()
    out.add_argument("-o", "--output", help="출력 PDF 경로 (입력이 하나일 때만)")
    out.add_argument("-d", "--outdir", help="출력 폴더 (기본: 입력 파일과 같은 폴더)")
    ap.add_argument("-r", "--recursive", action="store_true", help="폴더 입력 시 하위 폴더까지 탐색")
    ap.add_argument("-f", "--force", action="store_true", help="이미 있는 PDF를 덮어쓰기")
    ap.add_argument("--gs", help="Ghostscript 실행 파일 경로 (기본: PATH에서 gs 탐색)")
    ap.add_argument("-q", "--quiet", action="store_true", help="진행 메시지 숨김")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    files = collect_inputs(args.inputs, args.recursive)
    if not files:
        print("eps2pdf: 변환할 EPS 파일이 없습니다.", file=sys.stderr)
        return 2
    if args.output and len(files) > 1:
        print("eps2pdf: -o 는 입력 파일이 하나일 때만 쓸 수 있습니다. -d 를 사용하세요.", file=sys.stderr)
        return 2
    try:
        gs = find_ghostscript(args.gs)
    except ConversionError as e:
        print(f"eps2pdf: {e}", file=sys.stderr)
        return 3

    failures = 0
    for src in files:
        if args.output:
            dst = Path(args.output)
        elif args.outdir:
            dst = Path(args.outdir) / (src.stem + ".pdf")
        else:
            dst = src.with_suffix(".pdf")

        if dst.exists() and not args.force:
            print(f"건너뜀: {dst} 가 이미 있습니다 (-f 로 덮어쓰기)", file=sys.stderr)
            failures += 1
            continue
        try:
            convert(src, dst, gs=gs)
        except ConversionError as e:
            print(f"오류: {e}", file=sys.stderr)
            failures += 1
            continue
        if not args.quiet:
            print(f"{src} -> {dst}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
