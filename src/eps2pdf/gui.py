"""PySide6 desktop GUI for eps2pdf."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from eps2pdf import __version__
from eps2pdf.converter import (
    EPS_SUFFIXES,
    ConversionError,
    collect_inputs,
    convert,
    find_ghostscript,
    resolve_output_path,
)

EPS_FILE_FILTER = "EPS 파일 (*.eps *.epsf *.epsi *.ps);;모든 파일 (*)"


def _find_icon_path() -> Path | None:
    """Locate the bundled application icon in source or PyInstaller builds."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "eps2pdf" / "assets")
    candidates.append(Path(__file__).resolve().parent / "assets")

    names = ("icon.ico", "icon.png") if sys.platform == "win32" else ("icon.png", "icon.ico")
    for base in candidates:
        for name in names:
            path = base / name
            if path.is_file():
                return path
    return None


def load_app_icon() -> QIcon:
    path = _find_icon_path()
    return QIcon(str(path)) if path else QIcon()


class ConversionWorker(QThread):
    """Run Ghostscript conversions off the UI thread."""

    progress = Signal(int, int, str)
    log_message = Signal(str)
    finished_summary = Signal(int, int, int, bool)

    def __init__(
        self,
        files: list[Path],
        outdir: Path | None,
        force: bool,
        gs: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._files = list(files)
        self._outdir = outdir
        self._force = force
        self._gs = gs
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        total = len(self._files)
        succeeded = 0
        skipped = 0
        failed = 0

        for idx, src in enumerate(self._files, start=1):
            if self._cancelled:
                break

            self.progress.emit(idx - 1, total, src.name)
            dst = resolve_output_path(src, outdir=self._outdir)

            if dst.exists() and not self._force:
                skipped += 1
                self.log_message.emit(f"[건너뜀] {dst} 가 이미 있습니다.")
                self.progress.emit(idx, total, src.name)
                continue

            try:
                convert(src, dst, gs=self._gs)
            except ConversionError as exc:
                failed += 1
                self.log_message.emit(f"[오류] {exc}")
            else:
                succeeded += 1
                self.log_message.emit(f"[성공] {src.name} -> {dst}")

            self.progress.emit(idx, total, src.name)

        self.finished_summary.emit(succeeded, skipped, failed, self._cancelled)


class MainWindow(QMainWindow):
    """Main window for EPS to PDF conversion."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"eps2pdf {__version__}")
        icon = load_app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.resize(720, 620)
        self.setAcceptDrops(True)

        self._selected_files: list[Path] = []
        self._explicit_gs: str | None = None
        self._worker: ConversionWorker | None = None

        self._build_ui()
        self._refresh_gs_status()
        self._update_mode_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(10)

        # 1. Input mode selection
        mode_group = QGroupBox("입력 방식")
        mode_layout = QHBoxLayout(mode_group)
        self.radio_files = QRadioButton("개별 EPS 파일 선택 (다중 선택 가능)")
        self.radio_folder = QRadioButton("EPS 폴더 선택 (하위 폴더 제외)")
        self.radio_files.setChecked(True)

        self.mode_buttons = QButtonGroup(self)
        self.mode_buttons.addButton(self.radio_files)
        self.mode_buttons.addButton(self.radio_folder)
        self.radio_files.toggled.connect(self._on_mode_changed)

        mode_layout.addWidget(self.radio_files)
        mode_layout.addWidget(self.radio_folder)
        mode_layout.addStretch()
        root.addWidget(mode_group)

        # 2. Input selection + file list
        input_group = QGroupBox("입력 EPS")
        input_layout = QVBoxLayout(input_group)

        # Folder picker row (shown in folder mode)
        self.folder_row = QWidget()
        folder_row_layout = QHBoxLayout(self.folder_row)
        folder_row_layout.setContentsMargins(0, 0, 0, 0)
        self.input_folder_edit = QLineEdit()
        self.input_folder_edit.setPlaceholderText("EPS 파일이 들어있는 폴더를 선택하세요")
        self.input_folder_edit.editingFinished.connect(self._scan_input_folder)
        self.btn_browse_input_folder = QPushButton("폴더 선택...")
        self.btn_browse_input_folder.clicked.connect(self._choose_input_folder)
        folder_row_layout.addWidget(QLabel("입력 폴더:"))
        folder_row_layout.addWidget(self.input_folder_edit, 1)
        folder_row_layout.addWidget(self.btn_browse_input_folder)
        input_layout.addWidget(self.folder_row)

        # File list toolbar (shown in individual files mode)
        self.file_buttons_row = QWidget()
        file_btn_layout = QHBoxLayout(self.file_buttons_row)
        file_btn_layout.setContentsMargins(0, 0, 0, 0)
        self.btn_add_files = QPushButton("EPS 파일 추가...")
        self.btn_add_files.clicked.connect(self._add_eps_files)
        self.btn_remove_selected = QPushButton("선택 항목 제거")
        self.btn_remove_selected.clicked.connect(self._remove_selected_files)
        self.btn_clear_files = QPushButton("목록 비우기")
        self.btn_clear_files.clicked.connect(self._clear_files)
        file_btn_layout.addWidget(self.btn_add_files)
        file_btn_layout.addWidget(self.btn_remove_selected)
        file_btn_layout.addWidget(self.btn_clear_files)
        file_btn_layout.addStretch()
        input_layout.addWidget(self.file_buttons_row)

        # File list header + QListWidget
        self.list_count_label = QLabel("선택된 EPS 파일 (0개)")
        input_layout.addWidget(self.list_count_label)

        self.file_list = QListWidget()
        self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.file_list.setMinimumHeight(150)
        input_layout.addWidget(self.file_list, 1)

        root.addWidget(input_group, 2)

        # 3. Output folder selection
        output_group = QGroupBox("출력 위치")
        output_layout = QHBoxLayout(output_group)
        self.output_label = QLabel("출력 폴더:")
        self.output_folder_edit = QLineEdit()
        self.btn_browse_output_folder = QPushButton("폴더 선택...")
        self.btn_browse_output_folder.clicked.connect(self._choose_output_folder)
        self.btn_clear_output_folder = QPushButton("비우기")
        self.btn_clear_output_folder.clicked.connect(self.output_folder_edit.clear)

        output_layout.addWidget(self.output_label)
        output_layout.addWidget(self.output_folder_edit, 1)
        output_layout.addWidget(self.btn_browse_output_folder)
        output_layout.addWidget(self.btn_clear_output_folder)
        root.addWidget(output_group)

        # 4. Options & Ghostscript
        options_group = QGroupBox("옵션")
        options_layout = QVBoxLayout(options_group)

        self.chk_force = QCheckBox("기존 PDF 파일 덮어쓰기")
        options_layout.addWidget(self.chk_force)

        gs_row = QHBoxLayout()
        self.gs_status_label = QLabel()
        self.gs_status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.btn_browse_gs = QPushButton("Ghostscript 지정...")
        self.btn_browse_gs.clicked.connect(self._choose_gs_executable)
        gs_row.addWidget(QLabel("Ghostscript:"))
        gs_row.addWidget(self.gs_status_label, 1)
        gs_row.addWidget(self.btn_browse_gs)
        options_layout.addLayout(gs_row)

        root.addWidget(options_group)

        # 5. Controls & Progress
        ctrl_row = QHBoxLayout()
        self.btn_convert = QPushButton("PDF로 변환")
        self.btn_convert.setMinimumHeight(34)
        self.btn_convert.clicked.connect(self._start_conversion)
        self.btn_cancel = QPushButton("취소")
        self.btn_cancel.setMinimumHeight(34)
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_conversion)
        ctrl_row.addWidget(self.btn_convert, 1)
        ctrl_row.addWidget(self.btn_cancel)
        root.addLayout(ctrl_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%v / %m")
        root.addWidget(self.progress_bar)

        # 6. Log output
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(110)
        self.log_view.setPlaceholderText("변환 로그가 여기에 표시됩니다.")
        root.addWidget(self.log_view, 1)

    # ------------------------------------------------------------------
    # Mode & list management
    # ------------------------------------------------------------------
    def is_folder_mode(self) -> bool:
        return self.radio_folder.isChecked()

    def _on_mode_changed(self) -> None:
        self._update_mode_ui()
        if self.is_folder_mode():
            self._scan_input_folder()
        else:
            self._rebuild_file_list(self._selected_files)

    def _update_mode_ui(self) -> None:
        folder_mode = self.is_folder_mode()
        self.folder_row.setVisible(folder_mode)
        self.file_buttons_row.setVisible(not folder_mode)
        self.btn_clear_output_folder.setVisible(not folder_mode)

        if folder_mode:
            self.output_label.setText("출력 폴더 (필수):")
            self.output_folder_edit.setPlaceholderText("PDF를 저장할 출력 폴더를 선택하세요")
        else:
            self.output_label.setText("출력 폴더 (선택):")
            self.output_folder_edit.setPlaceholderText("비워두면 각 EPS 파일과 같은 폴더에 저장")

    def _rebuild_file_list(self, files: list[Path]) -> None:
        self.file_list.clear()
        for path in files:
            item = QListWidgetItem(str(path))
            item.setToolTip(str(path))
            self.file_list.addItem(item)
        self.list_count_label.setText(f"선택된 EPS 파일 ({len(files)}개)")

    def current_files(self) -> list[Path]:
        if self.is_folder_mode():
            folder_text = self.input_folder_edit.text().strip()
            if not folder_text:
                return []
            folder = Path(folder_text)
            if not folder.is_dir():
                return []
            return collect_inputs([folder], recursive=False)
        return list(self._selected_files)

    def add_files(self, paths: list[Path]) -> None:
        existing = {p.resolve() for p in self._selected_files}
        for path in paths:
            resolved = path.resolve()
            if resolved not in existing:
                self._selected_files.append(path)
                existing.add(resolved)
        if not self.is_folder_mode():
            self._rebuild_file_list(self._selected_files)

    def _add_eps_files(self) -> None:
        selected, _ = QFileDialog.getOpenFileNames(
            self,
            "EPS 파일 선택",
            "",
            EPS_FILE_FILTER,
        )
        if not selected:
            return
        self.add_files([Path(p) for p in selected])

    def _remove_selected_files(self) -> None:
        rows = sorted((self.file_list.row(item) for item in self.file_list.selectedItems()), reverse=True)
        for row in rows:
            if 0 <= row < len(self._selected_files):
                self._selected_files.pop(row)
        self._rebuild_file_list(self._selected_files)

    def _clear_files(self) -> None:
        self._selected_files.clear()
        self._rebuild_file_list(self._selected_files)

    def _choose_input_folder(self) -> None:
        start_dir = self.input_folder_edit.text().strip()
        folder = QFileDialog.getExistingDirectory(self, "EPS 입력 폴더 선택", start_dir)
        if not folder:
            return
        self.input_folder_edit.setText(folder)
        self._scan_input_folder()

    def _scan_input_folder(self) -> None:
        if not self.is_folder_mode():
            return
        files = self.current_files()
        self._rebuild_file_list(files)

    def _choose_output_folder(self) -> None:
        start_dir = self.output_folder_edit.text().strip() or self.input_folder_edit.text().strip()
        folder = QFileDialog.getExistingDirectory(self, "PDF 출력 폴더 선택", start_dir)
        if folder:
            self.output_folder_edit.setText(folder)

    # ------------------------------------------------------------------
    # Ghostscript detection
    # ------------------------------------------------------------------
    def _refresh_gs_status(self) -> None:
        try:
            gs = find_ghostscript(self._explicit_gs)
        except ConversionError:
            self.gs_status_label.setText("찾을 수 없음 (Ghostscript를 설치하거나 직접 지정하세요)")
            self.gs_status_label.setStyleSheet("color: #c0392b;")
        else:
            self.gs_status_label.setText(gs)
            self.gs_status_label.setStyleSheet("")

    def _choose_gs_executable(self) -> None:
        exe_filter = "실행 파일 (*.exe);;모든 파일 (*)" if sys.platform == "win32" else "모든 파일 (*)"
        chosen, _ = QFileDialog.getOpenFileName(self, "Ghostscript 실행 파일 선택", "", exe_filter)
        if chosen:
            self._explicit_gs = chosen
            self._refresh_gs_status()

    # ------------------------------------------------------------------
    # Drag and drop
    # ------------------------------------------------------------------
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        local_paths = [Path(u.toLocalFile()) for u in urls if u.isLocalFile()]
        if not local_paths:
            return

        if len(local_paths) == 1 and local_paths[0].is_dir():
            self.radio_folder.setChecked(True)
            self.input_folder_edit.setText(str(local_paths[0]))
            self._scan_input_folder()
            return

        eps_files = [p for p in local_paths if p.is_file() and p.suffix.lower() in EPS_SUFFIXES]
        if eps_files:
            self.radio_files.setChecked(True)
            self.add_files(eps_files)

    # ------------------------------------------------------------------
    # Conversion execution
    # ------------------------------------------------------------------
    def _set_running(self, running: bool) -> None:
        self.btn_convert.setEnabled(not running)
        self.btn_cancel.setEnabled(running)
        self.radio_files.setEnabled(not running)
        self.radio_folder.setEnabled(not running)
        self.btn_add_files.setEnabled(not running)
        self.btn_remove_selected.setEnabled(not running)
        self.btn_clear_files.setEnabled(not running)
        self.input_folder_edit.setEnabled(not running)
        self.btn_browse_input_folder.setEnabled(not running)
        self.output_folder_edit.setEnabled(not running)
        self.btn_browse_output_folder.setEnabled(not running)
        self.btn_clear_output_folder.setEnabled(not running)
        self.chk_force.setEnabled(not running)
        self.btn_browse_gs.setEnabled(not running)

    def _start_conversion(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return

        files = self.current_files()
        if not files:
            QMessageBox.warning(self, "입력 없음", "변환할 EPS 파일이 없습니다.")
            return

        outdir_text = self.output_folder_edit.text().strip()
        if self.is_folder_mode() and not outdir_text:
            QMessageBox.warning(
                self,
                "출력 폴더 필요",
                "폴더 모드에서는 PDF를 저장할 출력 폴더를 선택해야 합니다.",
            )
            return
        outdir = Path(outdir_text) if outdir_text else None

        try:
            gs = find_ghostscript(self._explicit_gs)
        except ConversionError as exc:
            QMessageBox.critical(self, "Ghostscript 오류", str(exc))
            return

        self.log_view.clear()
        self.progress_bar.setRange(0, len(files))
        self.progress_bar.setValue(0)
        self._set_running(True)

        self._worker = ConversionWorker(
            files=files,
            outdir=outdir,
            force=self.chk_force.isChecked(),
            gs=gs,
            parent=self,
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.log_message.connect(self._on_log_message)
        self._worker.finished_summary.connect(self._on_finished)
        self._worker.start()

    def _cancel_conversion(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self.btn_cancel.setEnabled(False)
            self.log_view.appendPlainText("취소 요청됨... 현재 파일 처리 후 중단합니다.")

    def _on_progress(self, current: int, total: int, filename: str) -> None:
        self.progress_bar.setRange(0, max(total, 1))
        self.progress_bar.setValue(current)
        self.statusBar().showMessage(f"변환 중 ({current}/{total}): {filename}")

    def _on_log_message(self, message: str) -> None:
        self.log_view.appendPlainText(message)

    def _on_finished(self, succeeded: int, skipped: int, failed: int, cancelled: bool) -> None:
        self._set_running(False)
        prefix = "취소됨" if cancelled else "완료"
        summary = f"{prefix}: 성공 {succeeded}개, 건너뜀 {skipped}개, 오류 {failed}개"
        self.log_view.appendPlainText(f"--- {summary} ---")
        self.statusBar().showMessage(summary)
        self._worker = None


def main(argv: list[str] | None = None) -> int:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("eps2pdf.gui")
        except Exception:
            pass

    app = QApplication(sys.argv if argv is None else [sys.argv[0], *argv])
    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
