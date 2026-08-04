"""A focused, safe desktop workflow for Photo Vault Organizer."""
from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QFileDialog, QFormLayout, QFrame, QGridLayout, QHeaderView, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QProgressBar, QSpinBox, QStackedWidget, QTextBrowser, QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from config.settings import APP_DIR, SettingsStore
from core.analyzer import analyze
from core.organizer import execute, undo
from core.reports import write_reports
from models.domain import AnalysisResult, Category, Rule

(APP_DIR / "logs").mkdir(parents=True, exist_ok=True)
logging.basicConfig(filename=APP_DIR / "logs" / "photo_vault.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

STYLESHEET = """
QMainWindow { background:#f6f7fb; } QWidget { font-family:'Segoe UI'; font-size:14px; color:#1d2433; }
#sidebar { background:#172033; } #sidebar QPushButton { text-align:left; color:#d8e2f5; background:transparent; border:0; padding:12px 18px; border-radius:8px; } #sidebar QPushButton:hover { background:#263552; }
QPushButton { background:#2563eb; color:white; border:0; padding:9px 14px; border-radius:7px; font-weight:600; } QPushButton:hover { background:#1d4ed8; } QPushButton:disabled { background:#9ca3af; }
QFrame#card { background:white; border:1px solid #e2e8f0; border-radius:12px; } QFrame#metric { background:white; border:1px solid #e2e8f0; border-radius:12px; } QTreeWidget { background:white; border:1px solid #e2e8f0; border-radius:12px; padding:8px; } QTreeWidget::item { padding:8px 5px; border-radius:5px; } QTreeWidget::item:hover { background:#eef2ff; } QTreeWidget::item:selected { background:#2563eb; color:white; } QTreeWidget::item:selected:!active { background:#2563eb; color:white; } QHeaderView::section { background:#eef2ff; padding:9px; border:0; font-weight:600; }
"""


class AnalysisWorker(QThread):
    progress = Signal(int, str)
    finished_result = Signal(object)
    failed = Signal(str)

    def __init__(self, root: Path, excluded: list[Path], store: SettingsStore) -> None:
        super().__init__()
        self.root, self.excluded, self.store, self.cancelled = root, excluded, store, False

    def run(self) -> None:
        try:
            self.finished_result.emit(analyze(self.root, self.excluded, self.store, lambda: self.cancelled, lambda count, where: self.progress.emit(count, where)))
        except Exception as exc:
            logging.exception("Analysis failed")
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.store = SettingsStore()
        self.root: Path | None = None
        self.excluded: list[Path] = []
        self.result: AnalysisResult | None = None
        self.worker: AnalysisWorker | None = None
        self.setWindowTitle("Photo Vault Organizer")
        self.resize(1260, 780)
        self._build()

    def _build(self) -> None:
        shell = QWidget(); layout = QHBoxLayout(shell); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(0)
        sidebar = QFrame(objectName="sidebar"); sidebar.setFixedWidth(205); side = QVBoxLayout(sidebar); side.setContentsMargins(10, 22, 10, 18)
        brand = QLabel("PHOTO VAULT\nORGANIZER"); brand.setStyleSheet("font-size:18px;font-weight:800;color:white;padding:8px 12px 25px;"); side.addWidget(brand)
        self.pages = QStackedWidget()
        for title, page in [("Analyze", self._analyze_page()), ("Preview", self._preview_page()), ("Settings", self._settings_page()), ("Reports & Undo", self._reports_page()), ("Help", self._help_page())]:
            self.pages.addWidget(page)
            button = QPushButton(title); button.clicked.connect(lambda checked=False, p=page: self.pages.setCurrentWidget(p)); side.addWidget(button)
        side.addStretch(); side.addWidget(QLabel("Safe, preview-first media organization", styleSheet="color:#94a3b8;padding:8px;"))
        layout.addWidget(sidebar); layout.addWidget(self.pages, 1); self.setCentralWidget(shell)

    def _page(self, title: str, subtitle: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget(); layout = QVBoxLayout(page); layout.setContentsMargins(36, 30, 36, 30); layout.setSpacing(16)
        layout.addWidget(QLabel(title, styleSheet="font-size:28px;font-weight:800;")); layout.addWidget(QLabel(subtitle, styleSheet="color:#64748b;")); return page, layout

    def _analyze_page(self) -> QWidget:
        page, layout = self._page("Analyze your media", "Select a folder, exclude anything you want untouched, then build a read-only organization plan.")
        card = QFrame(objectName="card"); form = QVBoxLayout(card); form.setContentsMargins(22, 22, 22, 22)
        self.root_label = QLabel("No folder selected"); self.root_label.setStyleSheet("font-weight:600;")
        choose = QPushButton("Select root folder"); choose.clicked.connect(self._select_root)
        row = QHBoxLayout(); row.addWidget(self.root_label, 1); row.addWidget(choose); form.addLayout(row)
        form.addWidget(QLabel("Excluded folders (these are never scanned or changed):")); self.excluded_list = QListWidget(); self.excluded_list.setMaximumHeight(110); form.addWidget(self.excluded_list)
        erow = QHBoxLayout(); add = QPushButton("Add exclusion"); add.clicked.connect(self._add_exclusion); remove = QPushButton("Remove selected"); remove.clicked.connect(self._remove_exclusion); erow.addWidget(add); erow.addWidget(remove); erow.addStretch(); form.addLayout(erow)
        layout.addWidget(card); self.cleanup_empty_folders = QCheckBox("Remove empty folders after organizing"); self.cleanup_empty_folders.setToolTip("Deletes only empty subfolders after a successful organization. Excluded folders are never removed."); layout.addWidget(self.cleanup_empty_folders); self.progress = QProgressBar(); self.progress.setVisible(False); layout.addWidget(self.progress); self.progress_label = QLabel(""); layout.addWidget(self.progress_label)
        row = QHBoxLayout(); self.analyze_button = QPushButton("Analyze (no files will move)"); self.analyze_button.clicked.connect(self._start_analysis); self.cancel_button = QPushButton("Cancel analysis"); self.cancel_button.clicked.connect(self._cancel_analysis); self.cancel_button.setVisible(False); row.addWidget(self.analyze_button); row.addWidget(self.cancel_button); row.addStretch(); layout.addLayout(row); layout.addStretch(); return page

    def _preview_page(self) -> QWidget:
        page, layout = self._page("Preview organization plan", "Review the destination summary first. Nothing changes until you explicitly organize.")
        self.summary_label = QLabel("Run an analysis to see the planned folder structure."); self.summary_label.setStyleSheet("color:#64748b;"); layout.addWidget(self.summary_label)
        metrics = QGridLayout(); metrics.setHorizontalSpacing(14)
        self.total_metric = self._metric_card("Total media", "—", "All detected photos and videos")
        self.photos_metric = self._metric_card("Photos", "—", "Supported image files")
        self.videos_metric = self._metric_card("Videos", "—", "Supported video files")
        self.collisions_metric = self._metric_card("Collisions", "—", "Files that will be renamed")
        for column, card in enumerate((self.total_metric, self.photos_metric, self.videos_metric, self.collisions_metric)):
            metrics.addWidget(card, 0, column)
        layout.addLayout(metrics)
        layout.addWidget(QLabel("Planned folder structure", styleSheet="font-size:17px;font-weight:700;margin-top:8px;"))
        self.folder_tree = QTreeWidget(); self.folder_tree.setHeaderLabels(["Folder", "Media files"]); self.folder_tree.setAlternatingRowColors(False); self.folder_tree.setRootIsDecorated(True); self.folder_tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.folder_tree.setIndentation(22)
        header = self.folder_tree.header(); header.setStretchLastSection(False); header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed); header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch); header.setMinimumSectionSize(180); self.folder_tree.setColumnWidth(0, 225)
        layout.addWidget(self.folder_tree, 1)
        self.organize_button = QPushButton("Organize reviewed plan"); self.organize_button.setEnabled(False); self.organize_button.clicked.connect(self._organize); layout.addWidget(self.organize_button); return page

    def _metric_card(self, title: str, value: str, hint: str) -> QFrame:
        card = QFrame(objectName="metric"); card.setMinimumHeight(112); content = QVBoxLayout(card); content.setContentsMargins(16, 13, 16, 13); content.setSpacing(3)
        content.addWidget(QLabel(title, styleSheet="color:#64748b;font-weight:600;"))
        number = QLabel(value); number.setStyleSheet("font-size:28px;font-weight:800;color:#172033;"); content.addWidget(number)
        content.addWidget(QLabel(hint, styleSheet="color:#94a3b8;font-size:12px;"))
        card.metric_value = number
        return card

    def _settings_page(self) -> QWidget:
        page, layout = self._page("Settings", "Media formats and category order are saved locally in config/settings.json.")
        media_card = QFrame(objectName="card"); media_form = QFormLayout(media_card); media_form.setContentsMargins(20, 20, 20, 20)
        self.images_edit = QTextEdit(" ".join(self.store.data["image_extensions"])); self.images_edit.setMaximumHeight(52); self.videos_edit = QTextEdit(" ".join(self.store.data["video_extensions"])); self.videos_edit.setMaximumHeight(52); save_media = QPushButton("Save supported media"); save_media.clicked.connect(self._save_extensions); media_form.addRow("Image extensions", self.images_edit); media_form.addRow("Video extensions", self.videos_edit); media_form.addRow("", save_media); layout.addWidget(media_card)
        cat_card = QFrame(objectName="card"); cat_layout = QVBoxLayout(cat_card); cat_layout.setContentsMargins(20, 20, 20, 20); cat_layout.addWidget(QLabel("Categories — top entry has the highest priority."))
        self.category_list = QListWidget(); self.category_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove); cat_layout.addWidget(self.category_list)
        controls = QHBoxLayout(); add = QPushButton("Add category"); add.clicked.connect(self._add_category); edit = QPushButton("Edit rules / toggle"); edit.clicked.connect(self._edit_category); save = QPushButton("Save category order"); save.clicked.connect(self._save_categories); controls.addWidget(add); controls.addWidget(edit); controls.addWidget(save); controls.addStretch(); cat_layout.addLayout(controls); layout.addWidget(cat_card, 1)
        threshold = QSpinBox(); threshold.setRange(1, 100000); threshold.setValue(int(self.store.data["threshold"])); threshold.valueChanged.connect(self._save_threshold); layout.addWidget(QLabel("Camera day-folder threshold:")); layout.addWidget(threshold); self._refresh_categories(); return page

    def _reports_page(self) -> QWidget:
        page, layout = self._page("Reports & Undo", "Every completed organization creates a JSON and HTML report plus an undo log.")
        self.report_label = QLabel("No organization has been completed in this session."); self.report_label.setWordWrap(True); layout.addWidget(self.report_label)
        undo_button = QPushButton("Undo last organization"); undo_button.clicked.connect(self._undo); layout.addWidget(undo_button); layout.addStretch(); return page

    def _help_page(self) -> QWidget:
        page, layout = self._page("Help", "How Photo Vault Organizer keeps your library safe.")
        help_text = QTextBrowser(); help_text.setHtml("""<h2>Getting started</h2><ol><li>Select the root folder containing your mixed media dump.</li><li>Add folders to exclude, if needed.</li><li>Click <b>Analyze</b>. This step only reads files.</li><li>Review the Preview page and click Organize only when it looks right.</li></ol><h2>Categories and rules</h2><p>Categories are tested from top to bottom. The first matching category wins. Move category rows to change priority. Disable a category to treat matching files as Camera media. Camera is the permanent fallback.</p><h2>Day folders</h2><p>Only Camera files contribute to the threshold. When a calendar day has more files than the threshold, Camera media goes into a <code>MM-DD</code> folder.</p><h2>Duplicates</h2><p>Files are never overwritten. A collision becomes <code>name (1).jpg</code>, just like Windows Explorer.</p><h2>Reports and undo</h2><p>Reports are stored in the app's reports folder. Undo restores the last completed move log when the original destination is still available.</p><h2>Troubleshooting</h2><p>If a file cannot move, it is recorded in the report; other planned moves continue. Close programs that are using the file, then rerun Analyze.</p>"""); layout.addWidget(help_text, 1); return page

    def _select_root(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Select media dump folder")
        if selected: self.root = Path(selected); self.root_label.setText(str(self.root))

    def _add_exclusion(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Select folder to exclude", str(self.root) if self.root else "")
        if selected and Path(selected) not in self.excluded: self.excluded.append(Path(selected)); self.excluded_list.addItem(selected)

    def _remove_exclusion(self) -> None:
        row = self.excluded_list.currentRow()
        if row >= 0: self.excluded.pop(row); self.excluded_list.takeItem(row)

    def _start_analysis(self) -> None:
        if not self.root: QMessageBox.warning(self, "Choose a folder", "Select the root media folder first."); return
        self.worker = AnalysisWorker(self.root, self.excluded, self.store); self.worker.progress.connect(self._analysis_progress); self.worker.finished_result.connect(self._analysis_complete); self.worker.failed.connect(lambda message: QMessageBox.critical(self, "Analysis failed", message)); self.worker.start(); self.analyze_button.setEnabled(False); self.cancel_button.setVisible(True); self.progress.setVisible(True); self.progress.setRange(0, 0)

    def _analysis_progress(self, count: int, location: str) -> None:
        self.progress_label.setText(f"Found {count:,} media files. Scanning folders in the background…")

    def _cancel_analysis(self) -> None:
        if self.worker: self.worker.cancelled = True; self.progress_label.setText("Cancelling after the current file…")

    def _analysis_complete(self, result: AnalysisResult) -> None:
        self.result = result; self.progress.setVisible(False); self.cancel_button.setVisible(False); self.analyze_button.setEnabled(True)
        if result.cancelled: self.progress_label.setText("Analysis cancelled. No files were changed."); return
        stats = result.statistics()
        self.total_metric.metric_value.setText(f"{stats['total']:,}")
        self.photos_metric.metric_value.setText(f"{stats['photos']:,}")
        self.videos_metric.metric_value.setText(f"{stats['videos']:,}")
        self.collisions_metric.metric_value.setText(f"{stats['duplicates']:,}")
        self.summary_label.setText(f"Your plan is ready. The tree shows the folders that will be created or used inside {result.root.name}.")
        self._show_destination_summary()
        self.organize_button.setEnabled(bool(result.moves)); self.pages.setCurrentIndex(1); self.progress_label.setText("Analysis complete. Review the Preview page—no files have moved.")

    def _show_destination_summary(self) -> None:
        """Render compact destination totals, avoiding costly per-file widgets."""
        if not self.result:
            return
        direct_counts = Counter(tuple(part.strip() for part in media.destination.relative_to(self.result.root).parent.parts if part.strip()) for media in self.result.files if media.destination)
        self.folder_tree.clear()
        root_item = QTreeWidgetItem([self.result.root.name, f"{len(self.result.files):,}"])
        root_item.setExpanded(True)
        self.folder_tree.addTopLevelItem(root_item)
        nodes: dict[tuple[str, ...], QTreeWidgetItem] = {(): root_item}
        totals: Counter[tuple[str, ...]] = Counter()
        for path, count in direct_counts.items():
            for index in range(1, len(path) + 1):
                totals[path[:index]] += count
        for path in sorted(totals, key=lambda item: (len(item), item)):
            # A folder name must exist before it can become a visible tree row.
            # Direct Camera media remains represented by its year row only.
            if not path or not path[-1]:
                continue
            parent = nodes[path[:-1]]
            item = QTreeWidgetItem([path[-1], f"{totals[path]:,}"])
            parent.addChild(item)
            nodes[path] = item
            if len(path) == 1:
                item.setExpanded(True)
        self.folder_tree.setColumnWidth(0, 225)


    def _organize(self) -> None:
        if not self.result: return
        answer = QMessageBox.question(self, "Confirm organization", f"Move {len(self.result.moves):,} files according to the reviewed plan? This can be undone afterwards.")
        if answer != QMessageBox.StandardButton.Yes: return
        cleanup_enabled = self.cleanup_empty_folders.isChecked()
        execution = execute(self.result.moves, cleanup_root=self.result.root if cleanup_enabled else None, protected_folders=self.result.excluded_folders)
        reports_dir = APP_DIR / "reports"; json_path, html_path = write_reports(self.result, execution, reports_dir); self.last_log = json_path
        self.report_label.setText(f"Organization completed: {len(execution['moves'])} moved, {len(execution['errors'])} errors, {len(execution['empty_folders_removed'])} empty folders removed.\nJSON report / undo log: {json_path}\nHTML report: {html_path}"); self.pages.setCurrentIndex(3); QMessageBox.information(self, "Completed", "Organization completed. Reports and an undo log were created.")

    def _refresh_categories(self) -> None:
        self.category_list.clear()
        for category in self.store.categories():
            item = QListWidgetItem(f"{'✓' if category.enabled else '○'}  {category.name}{' (Default)' if category.is_default else ''} — {len(category.rules)} rule(s)"); item.setData(256, category); self.category_list.addItem(item)

    def _save_extensions(self) -> None:
        self.store.set_extensions(self.images_edit.toPlainText(), self.videos_edit.toPlainText()); QMessageBox.information(self, "Saved", "Supported media extensions saved.")

    def _save_threshold(self, value: int) -> None:
        self.store.data["threshold"] = value; self.store.save()

    def _add_category(self) -> None:
        name, ok = QInputDialog.getText(self, "Add category", "Folder name:")
        if ok and name.strip():
            category = Category(name.strip(), True, [], False); item = QListWidgetItem(f"✓  {category.name} — 0 rule(s)"); item.setData(256, category); self.category_list.insertItem(max(0, self.category_list.count() - 1), item)

    def _edit_category(self) -> None:
        item = self.category_list.currentItem()
        if not item: return
        category: Category = item.data(256)
        if category.is_default: QMessageBox.information(self, "Camera", "Camera is the permanent fallback category and has no rules."); return
        enabled = QMessageBox.question(self, "Category status", f"Enable '{category.name}'? Select No to disable it.") == QMessageBox.StandardButton.Yes
        rules, ok = QInputDialog.getMultiLineText(self, "Rules", "One rule per line: contains: value, starts_with: value, ends_with: value, or regex: pattern", "\n".join(f"{r.kind}: {r.value}" for r in category.rules))
        if ok:
            parsed = []
            for line in rules.splitlines():
                if ":" in line:
                    kind, value = line.split(":", 1); kind = kind.strip()
                    if kind in {"contains", "starts_with", "ends_with", "regex"} and value.strip(): parsed.append(Rule(kind, value.strip()))
            category.enabled, category.rules = enabled, parsed; item.setData(256, category); item.setText(f"{'✓' if enabled else '○'}  {category.name} — {len(parsed)} rule(s)")

    def _save_categories(self) -> None:
        categories = [self.category_list.item(i).data(256) for i in range(self.category_list.count())]
        defaults = [c for c in categories if c.is_default]
        if len(defaults) != 1 or not categories[-1].is_default: QMessageBox.warning(self, "Camera must remain last", "The Camera default category must remain at the bottom."); self._refresh_categories(); return
        self.store.set_categories(categories); QMessageBox.information(self, "Saved", "Category order and rules saved.")

    def _undo(self) -> None:
        log = getattr(self, "last_log", None)
        if not log or not Path(log).exists(): QMessageBox.information(self, "No undo log", "Complete an organization in this session before undoing it."); return
        restored, errors = undo(Path(log)); self.report_label.setText(f"Undo completed: {restored} files restored. Errors: {len(errors)}"); QMessageBox.information(self, "Undo complete", f"Restored {restored} files.")


def run() -> None:
    app = QApplication([]); app.setStyleSheet(STYLESHEET); window = MainWindow(); window.show(); app.exec()
