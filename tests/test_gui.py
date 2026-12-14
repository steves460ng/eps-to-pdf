"""Tests for the PySide6 GUI and shared input/output helpers."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from eps2pdf.converter import collect_inputs, resolve_output_path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_collect_inputs_non_recursive_skips_subfolders(tmp_path):
    top_a = tmp_path / "a.eps"
    top_b = tmp_path / "b.EPS"
    ignored = tmp_path / "readme.txt"
    sub = tmp_path / "sub"
    sub.mkdir()
    nested = sub / "c.eps"

    for p in (top_a, top_b, ignored, nested):
        p.write_text("")

    assert collect_inputs([tmp_path], recursive=False) == [top_a, top_b]
    assert collect_inputs([tmp_path], recursive=True) == [top_a, top_b, nested]


def test_resolve_output_path(tmp_path):
    src = tmp_path / "in" / "fig.eps"
    assert resolve_output_path(src) == tmp_path / "in" / "fig.pdf"
    assert resolve_output_path(src, outdir=tmp_path / "out") == tmp_path / "out" / "fig.pdf"
    assert resolve_output_path(src, output=tmp_path / "custom.pdf") == tmp_path / "custom.pdf"


@pytest.fixture(scope="module")
def qapp():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    return app


def test_gui_multi_file_list_management(qapp, tmp_path):
    from eps2pdf.gui import MainWindow

    f1 = tmp_path / "one.eps"
    f2 = tmp_path / "two.eps"
    f1.write_text("")
    f2.write_text("")

    win = MainWindow()
    win.add_files([f1, f2, f1])  # duplicate should be ignored
    assert win.file_list.count() == 2
    assert win.current_files() == [f1, f2]
    assert "2개" in win.list_count_label.text()

    # Remove first item
    win.file_list.item(0).setSelected(True)
    win._remove_selected_files()
    assert win.file_list.count() == 1
    assert win.current_files() == [f2]

    # Clear all
    win._clear_files()
    assert win.file_list.count() == 0
    assert win.current_files() == []
    win.close()


def test_gui_folder_mode_ignores_subfolders_and_requires_outdir(qapp, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from eps2pdf.gui import MainWindow

    top = tmp_path / "top.eps"
    top.write_text("")
    sub = tmp_path / "nested"
    sub.mkdir()
    (sub / "deep.eps").write_text("")

    win = MainWindow()
    win.radio_folder.setChecked(True)
    win.input_folder_edit.setText(str(tmp_path))
    win._scan_input_folder()

    assert win.is_folder_mode()
    assert win.file_list.count() == 1
    assert win.current_files() == [top]

    warnings: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a[2]))

    # Attempting to convert without selecting an output folder must warn and abort
    win._start_conversion()
    assert len(warnings) == 1
    assert "출력 폴더" in warnings[0]
    assert win._worker is None
    win.close()


def test_conversion_worker_runs_and_skips_existing(qapp, tmp_path, monkeypatch):
    from eps2pdf import gui

    src1 = tmp_path / "a.eps"
    src2 = tmp_path / "b.eps"
    src1.write_text("")
    src2.write_text("")
    outdir = tmp_path / "out"
    outdir.mkdir()
    existing = outdir / "b.pdf"
    existing.write_text("already here")

    converted: list[tuple[Path, Path]] = []

    def fake_convert(src: Path, dst: Path, gs: str | None = None, extra=None) -> Path:
        converted.append((src, dst))
        dst.write_text("%PDF-1.7")
        return dst

    monkeypatch.setattr(gui, "convert", fake_convert)

    worker = gui.ConversionWorker(files=[src1, src2], outdir=outdir, force=False, gs="gs")
    summaries: list[tuple[int, int, int, bool]] = []
    worker.finished_summary.connect(lambda s, sk, f, c: summaries.append((s, sk, f, c)))
    worker.run()

    assert converted == [(src1, outdir / "a.pdf")]
    assert summaries == [(1, 1, 0, False)]


def test_gui_loads_app_icon(qapp):
    from eps2pdf.gui import MainWindow, load_app_icon

    icon = load_app_icon()
    assert not icon.isNull()

    win = MainWindow()
    assert not win.windowIcon().isNull()
    win.close()
