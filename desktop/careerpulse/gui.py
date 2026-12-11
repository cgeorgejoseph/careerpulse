"""The CareerPulse window."""
import logging
import os
import threading
import time
from datetime import date, datetime

from PySide6.QtCore import (QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, QThread,
                            QUrl, Signal)
from PySide6.QtGui import QAction, QColor, QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QProgressBar, QPushButton, QTableView, QTabWidget, QVBoxLayout,
                               QWidget, QAbstractItemView)

from . import APP_NAME, __version__
from .classify import FUNCTIONS, LEVELS
from .export import export_xlsx
from .models import PARKS, FIRM_SOURCE
from pathlib import Path

from .paths import log_dir, resource_dir
from .scanner import Scanner
from .store import Store

log = logging.getLogger("careerpulse.gui")

ALL = "All"
JOB_COLS = ["New", "Job title", "Company", "Sector or park", "Source", "Function", "Level",
            "Experience asked", "Posted", "Closing", "Link"]
LINK_COL = JOB_COLS.index("Link")


class JobModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.jobs = []

    def set_jobs(self, jobs):
        self.beginResetModel()
        self.jobs = list(jobs)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.jobs)

    def columnCount(self, parent=QModelIndex()):
        return len(JOB_COLS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return JOB_COLS[section]
        return None

    def value(self, j, col):
        return ["New" if j.is_new else "", j.title, j.company, j.sector, j.source, j.function,
                j.level, j.experience, j.posted, j.closing, "Open" if j.link else ""][col]

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        j = self.jobs[index.row()]
        col = index.column()
        if role == Qt.DisplayRole:
            return self.value(j, col)
        if role == Qt.ToolTipRole:
            return j.link if col == LINK_COL else self.value(j, col)
        if role == Qt.ForegroundRole:
            if col == LINK_COL:
                return QColor("#0563C1")
            if col == 0 and j.is_new:
                return QColor("#1B7F3B")
        if role == Qt.FontRole and ((col == 0 and j.is_new) or col == LINK_COL):
            f = QFont()
            f.setBold(col == 0)
            f.setUnderline(col == LINK_COL)
            return f
        if role == Qt.UserRole:
            return j
        return None


class JobFilter(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.search = ""
        self.function = self.sector = self.source = self.level = ALL
        self.new_only = False
        self.include_experienced = False
        self.setSortCaseSensitivity(Qt.CaseInsensitive)

    def refresh(self):
        if hasattr(self, "beginFilterChange"):
            self.beginFilterChange()
            self.endFilterChange()
        else:
            self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        j = self.sourceModel().jobs[row]
        if not self.include_experienced and j.level == "Experienced":
            return False
        if self.function != ALL and j.function != self.function:
            return False
        if self.sector != ALL and j.sector != self.sector:
            return False
        if self.source != ALL and j.source != self.source:
            return False
        if self.level != ALL and j.level != self.level:
            return False
        if self.new_only and not j.is_new:
            return False
        if self.search:
            hay = f"{j.title} {j.company} {j.sector} {j.function}".lower()
            if not all(w in hay for w in self.search.lower().split()):
                return False
        return True

    def visible_jobs(self):
        return [self.data(self.index(r, 0), Qt.UserRole) for r in range(self.rowCount())]


class UnreadModel(QAbstractTableModel):
    COLS = ["Firm or portal", "Sector", "Link", "Reason"]

    def __init__(self):
        super().__init__()
        self.rows = []

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = list(rows)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 4

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.COLS[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        u = self.rows[index.row()]
        v = [u.name, u.sector, u.link, u.reason][index.column()]
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return v
        if role == Qt.ForegroundRole and index.column() == 2:
            return QColor("#0563C1")
        return None


class ScanThread(QThread):
    progress = Signal(dict)
    done = Signal(object)

    def __init__(self, stop_event):
        super().__init__()
        self.stop_event = stop_event

    def run(self):
        res = Scanner(on_progress=self.progress.emit, stop_event=self.stop_event).run()
        self.done.emit(res)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1280, 760)
        self.store = Store()
        self.thread = None
        self.stop_event = threading.Event()
        self.started_at = 0.0
        self._build()
        self._load_last()

    # ------------------------------------------------------------ layout
    def _build(self):
        file_menu = self.menuBar().addMenu("&File")
        self.export_action = QAction("Export to Excel…", self)
        self.export_action.triggered.connect(self.export)
        file_menu.addAction(self.export_action)
        file_menu.addSeparator()
        quit_action = QAction("Exit", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)
        help_menu = self.menuBar().addMenu("&Help")
        logs = QAction("Open log folder", self)
        logs.triggered.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(log_dir()))))
        help_menu.addAction(logs)
        about = QAction(f"About {APP_NAME}", self)
        about.triggered.connect(self.about)
        help_menu.addAction(about)

        central = QWidget()
        lay = QVBoxLayout(central)

        top = QHBoxLayout()
        self.scan_btn = QPushButton("Scan")
        self.scan_btn.setMinimumWidth(120)
        self.scan_btn.setMinimumHeight(36)
        f = self.scan_btn.font()
        f.setBold(True)
        f.setPointSize(f.pointSize() + 2)
        self.scan_btn.setFont(f)
        self.scan_btn.clicked.connect(self.start_scan)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_scan)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        top.addWidget(self.scan_btn)
        top.addWidget(self.stop_btn)
        top.addWidget(self.progress, 1)
        lay.addLayout(top)

        self.status = QLabel("Press Scan to read the park portals and firm pages.")
        self.counts = QLabel("")
        self.last = QLabel("")
        self.last.setStyleSheet("color: #555;")
        lay.addWidget(self.status)
        lay.addWidget(self.counts)
        lay.addWidget(self.last)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search title, company, sector…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        self.f_function = self._combo([ALL] + list(FUNCTIONS))
        self.f_sector = self._combo([ALL])
        self.f_source = self._combo([ALL, *PARKS, FIRM_SOURCE])
        self.f_level = self._combo([ALL] + [l for l in LEVELS if l != "Experienced"])
        self.new_only = QCheckBox("New only")
        self.new_only.toggled.connect(self._filter)
        self.experienced = QCheckBox("Include experienced roles")
        self.experienced.setToolTip("Off by default. Shows roles asking for 3 or more years, "
                                    "and manager, lead, head and senior roles.")
        self.experienced.setChecked(bool(self.store.get("include_experienced", False)))
        self.experienced.toggled.connect(self._toggle_experienced)
        self.export_btn = QPushButton("Export to Excel")
        self.export_btn.clicked.connect(self.export)
        filters.addWidget(self.search, 2)
        for label, w in (("Function", self.f_function), ("Sector or park", self.f_sector),
                         ("Source", self.f_source), ("Level", self.f_level)):
            filters.addWidget(QLabel(label))
            filters.addWidget(w, 1)
        filters.addWidget(self.new_only)
        filters.addWidget(self.experienced)
        filters.addWidget(self.export_btn)
        lay.addLayout(filters)

        self.tabs = QTabWidget()
        self.model = JobModel()
        self.proxy = JobFilter()
        self.proxy.setSourceModel(self.model)
        self.proxy.include_experienced = self.experienced.isChecked()
        self.table = self._table(self.proxy)
        self.table.clicked.connect(self._job_clicked)
        self.table.doubleClicked.connect(self._job_open)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.Interactive)
        for col, w in enumerate([46, 300, 210, 150, 85, 190, 95, 130, 85, 85, 50]):
            self.table.setColumnWidth(col, w)
        self.table.sortByColumn(0, Qt.DescendingOrder)
        self.unread_model = UnreadModel()
        self.unread_table = self._table(self.unread_model)
        self.unread_table.clicked.connect(self._unread_clicked)
        for col, w in enumerate([260, 200, 360, 460]):
            self.unread_table.setColumnWidth(col, w)
        self.tabs.addTab(self.table, "Opportunities")
        self.tabs.addTab(self.unread_table, "Couldn't read")
        lay.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

    def _combo(self, items):
        c = QComboBox()
        c.addItems(items)
        c.currentTextChanged.connect(self._filter)
        c.setMinimumWidth(110)
        return c

    def _table(self, model):
        t = QTableView()
        t.setModel(model)
        t.setSortingEnabled(True)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.verticalHeader().setVisible(False)
        t.horizontalHeader().setStretchLastSection(True)
        t.setWordWrap(False)
        return t

    # ------------------------------------------------------------ data
    def _load_last(self):
        sid = self.store.last_scan_id(include_cancelled=True)
        if sid is None:
            self.last.setText("No scan yet. The first scan records what is there; "
                              "later scans mark jobs that are new since the scan before.")
            self._show([], [])
            return
        info = self.store.scan_info(sid)
        self._show(self.store.jobs(sid), self.store.unread(sid))
        self.last.setText(self._scan_line(info))

    def _scan_line(self, info):
        when = datetime.fromisoformat(info["finished"]).strftime("%d %b %Y, %I:%M %p")
        mins, secs = divmod(int(info["seconds"] or 0), 60)
        line = (f"Last scan: {when}, took {mins} min {secs:02d} s. Pages read {info['pages_read']}, "
                f"pages failed {info['pages_failed']}, matching jobs {info['jobs_found']}.")
        if info.get("cancelled"):
            line += " (Stopped before the end.)"
        notes = (info.get("stats") or {}).get("notes") or []
        if notes:
            line += " " + " ".join(notes)
        return line

    def _show(self, jobs, unread):
        self.model.set_jobs(jobs)
        self.unread_model.set_rows(sorted(unread, key=lambda u: (u.sector, u.name)))
        current = self.f_sector.currentText()
        sectors = sorted({j.sector for j in jobs} - set(PARKS))
        self.f_sector.blockSignals(True)
        self.f_sector.clear()
        self.f_sector.addItems([ALL, *PARKS, *sectors])
        if current in [ALL, *PARKS, *sectors]:
            self.f_sector.setCurrentText(current)
        self.f_sector.blockSignals(False)
        self._filter()

    def _filter(self, *_):
        p = self.proxy
        p.search = self.search.text().strip()
        p.function = self.f_function.currentText()
        p.sector = self.f_sector.currentText()
        p.source = self.f_source.currentText()
        p.level = self.f_level.currentText()
        p.new_only = self.new_only.isChecked()
        p.refresh()
        new = sum(1 for j in self.proxy.visible_jobs() if j.is_new)
        self.tabs.setTabText(0, f"Opportunities ({p.rowCount()}" + (f", {new} new)" if new else ")"))
        self.tabs.setTabText(1, f"Couldn't read ({self.unread_model.rowCount()})")

    def _toggle_experienced(self, on):
        self.store.set("include_experienced", bool(on))
        self.proxy.include_experienced = bool(on)
        self.f_level.blockSignals(True)
        cur = self.f_level.currentText()
        self.f_level.clear()
        self.f_level.addItems([ALL] + [l for l in LEVELS if on or l != "Experienced"])
        self.f_level.setCurrentText(cur if cur in [self.f_level.itemText(i) for i in range(self.f_level.count())] else ALL)
        self.f_level.blockSignals(False)
        self._filter()

    def _job_clicked(self, index):
        if index.column() == LINK_COL:
            self._job_open(index)

    def _job_open(self, index):
        j = self.proxy.data(self.proxy.index(index.row(), 0), Qt.UserRole)
        if j and j.link:
            QDesktopServices.openUrl(QUrl(j.link))

    def _unread_clicked(self, index):
        if index.column() == 2:
            u = self.unread_model.rows[index.row()]
            if u.link:
                QDesktopServices.openUrl(QUrl(u.link))

    # ------------------------------------------------------------ scan
    def start_scan(self):
        if self.thread:
            return
        self.stop_event = threading.Event()
        self.thread = ScanThread(self.stop_event)
        self.thread.progress.connect(self._on_progress)
        self.thread.done.connect(self._on_done)
        self.scan_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress.setValue(0)
        self.started_at = time.time()
        self.status.setText("Starting the scan…")
        self.counts.setText("")
        log.info("scan started")
        self.thread.start()

    def stop_scan(self):
        self.stop_event.set()
        self.stop_btn.setEnabled(False)
        self.status.setText("Stopping after the pages already open…")

    def _on_progress(self, d):
        self.progress.setValue(int(d.get("fraction", 0) * 1000))
        self.status.setText(d.get("stage", ""))
        mins, secs = divmod(int(time.time() - self.started_at), 60)
        self.counts.setText(f"Pages read {d.get('pages_read', 0)}   ·   pages failed {d.get('pages_failed', 0)}"
                            f"   ·   park listings seen {d.get('listings_seen', 0)}"
                            f"   ·   time {mins}:{secs:02d}")

    def _on_done(self, res):
        self.thread.wait()
        self.thread = None
        self.scan_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress.setValue(1000)
        try:
            sid = self.store.save_scan(res)
            info = self.store.scan_info(sid)
            self._show(self.store.jobs(sid), self.store.unread(sid))
            self.last.setText(self._scan_line(info))
        except Exception:  # noqa: BLE001
            log.exception("could not save scan")
            QMessageBox.warning(self, APP_NAME, "The scan finished but could not be saved. See the log folder.")
            return
        s = res.stats
        mins, secs = divmod(int(s.seconds), 60)
        new = sum(1 for j in res.jobs if j.is_new and j.level != "Experienced")
        word = "Scan stopped" if res.cancelled else "Scan finished"
        self.status.setText(f"{word} in {mins} min {secs:02d} s: {s.jobs_found} matching jobs"
                            + (f", {new} new since the last scan." if new else "."))
        self.counts.setText(f"Pages read {s.pages_read}   ·   pages failed {s.pages_failed}"
                            f"   ·   job pages checked for experience {s.details_checked}")
        log.info("scan done: %s", s.__dict__)

    # ------------------------------------------------------------ other
    def export(self):
        jobs = self.proxy.visible_jobs()
        if not jobs:
            QMessageBox.information(self, APP_NAME, "There are no jobs in the list to export.")
            return
        default = os.path.join(os.path.expanduser("~"), "Documents",
                               f"CareerPulse {date.today().isoformat()}.xlsx")
        path, _ = QFileDialog.getSaveFileName(self, "Export to Excel", default, "Excel workbook (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            export_xlsx(path, jobs, self.unread_model.rows, self.last.text())
        except PermissionError:
            QMessageBox.warning(self, APP_NAME, "Could not save the file. If it is open in Excel, close it and try again.")
            return
        except Exception as x:  # noqa: BLE001
            log.exception("export failed")
            QMessageBox.warning(self, APP_NAME, f"Could not save the file ({type(x).__name__}).")
            return
        self.status.setText(f"Exported {len(jobs)} jobs to {path}")
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def about(self):
        QMessageBox.about(self, APP_NAME, f"{APP_NAME} {__version__}\n\nEntry-level business roles for PGDM "
                          "and MBA students, read from the Infopark, Technopark and Cyberpark job portals "
                          "and 338 firm job pages.\n\nEverything runs on this computer. Results are kept in\n"
                          f"{self.store.path}")

    def closeEvent(self, event):
        if self.thread:
            self.stop_event.set()
            self.thread.wait(15000)
        self.store.close()
        event.accept()


def run_gui():
    app = QApplication.instance() or QApplication([])
    app.setApplicationName(APP_NAME)
    for icon in (resource_dir() / "careerpulse.ico",
                 Path(__file__).resolve().parents[1] / "installer" / "careerpulse.ico"):
        if icon.exists():
            app.setWindowIcon(QIcon(str(icon)))
            break
    w = MainWindow()
    w.showMaximized()
    return app.exec()
