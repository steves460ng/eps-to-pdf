import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pypdf = pytest.importorskip("pypdf")
pytestmark = pytest.mark.skipif(shutil.which("gs") is None, reason="Ghostscript not installed")

from eps2pdf.converter import convert  # noqa: E402

SAMPLE_EPS = """%!PS-Adobe-3.0 EPSF-3.0
%%BoundingBox: 10 20 210 170
%%EndComments
% stroked path with curves
newpath 20 30 moveto 100 160 150 30 200 150 curveto
0 0 1 setrgbcolor 3 setlinewidth stroke
% filled rectangle in CMYK
0 1 1 0 setcmykcolor 30 120 40 40 rectfill
% text
/Helvetica findfont 18 scalefont setfont
0 setgray 90 40 moveto (Vector Text) show
% axial gradient (smooth shading)
<< /ShadingType 2 /ColorSpace /DeviceRGB /Coords [120 100 200 100]
   /Function << /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 1 0] /N 1 >> >>
gsave 120 90 80 30 rectclip shfill grestore
showpage
%%EOF
"""


@pytest.fixture
def pdf(tmp_path):
    src = tmp_path / "sample.eps"
    src.write_text(SAMPLE_EPS)
    return pypdf.PdfReader(convert(src, tmp_path / "sample.pdf"))


def _xobjects(page):
    res = page["/Resources"]
    return res.get("/XObject", {}) if res else {}


def test_no_raster_images(pdf):
    page = pdf.pages[0]
    images = [k for k, v in _xobjects(page).items() if v.get_object().get("/Subtype") == "/Image"]
    assert images == [], "vector content must not be rasterised"


def test_paths_are_vector_operators(pdf):
    content = pdf.pages[0].get_contents().get_data().decode("latin-1")
    ops = set(re.findall(r"(?<![\w/])(m|l|c|re|S|f|sh|Tj|TJ)(?![\w])", content))
    for op in ("m", "c", "S", "re", "f"):
        assert op in ops, f"missing vector operator {op!r}"
    assert ops & {"Tj", "TJ"}, "text must stay text"


def test_gradient_stays_smooth_shading(pdf):
    # pdfwrite emits shfill either as `sh` or as a shading pattern fill;
    # both are resolution-independent vector shadings.
    res = pdf.pages[0]["/Resources"]
    shadings = res.get("/Shading", {})
    patterns = res.get("/Pattern", {})
    types = {s.get_object()["/ShadingType"] for s in shadings.values()}
    types |= {p.get_object()["/Shading"].get_object()["/ShadingType"]
              for p in patterns.values() if "/Shading" in p.get_object()}
    assert 2 in types, "axial gradient must remain a PDF shading object"


def test_fonts_embedded(pdf):
    fonts = pdf.pages[0]["/Resources"]["/Font"]
    for f in fonts.values():
        desc = f.get_object()["/FontDescriptor"].get_object()
        assert any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3"))


def test_page_size_matches_bounding_box(pdf):
    box = pdf.pages[0].mediabox
    assert round(float(box.width)) == 200 and round(float(box.height)) == 150


def test_cmyk_preserved(pdf):
    content = pdf.pages[0].get_contents().get_data().decode("latin-1")
    assert re.search(r"\bk\b", content), "CMYK fill should stay CMYK"


def test_cli(tmp_path):
    src = tmp_path / "a.eps"
    src.write_text(SAMPLE_EPS)
    run = lambda *a: subprocess.run([sys.executable, "-m", "eps2pdf", *a], capture_output=True, text=True)
    assert run(str(src)).returncode == 0
    assert (tmp_path / "a.pdf").exists()
    assert run(str(src)).returncode == 1          # exists, no -f
    assert run("-f", str(tmp_path)).returncode == 0  # folder input + overwrite
    assert run("-o", str(tmp_path / "x.pdf"), str(src)).returncode == 0
    assert run(str(tmp_path / "missing.eps")).returncode == 1
