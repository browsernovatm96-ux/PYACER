import hashlib
import json
import os
import platform
import shutil
import sys
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path

import psutil
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from backends import get_backend

# Dynamic Stylish White Theme
WHITE_QSS = """
QMainWindow {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #f8fafc, stop:0.5 #ffffff, stop:1 #eef2ff);
}
QWidget {
    color: #0f172a;
    font-family: "Inter", "Segoe UI", "Noto Sans", sans-serif;
    font-size: 13px;
}
QFrame#card {
    background: rgba(255, 255, 255, 0.92);
    border: 1px solid #e2e8f0;
    border-radius: 14px;
}
QLabel#heroTitle {
    font-size: 20px;
    font-weight: 700;
    color: #0f172a;
}
QLabel#muted {
    color: #64748b;
    font-size: 12px;
}
QTabWidget::pane {
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.95);
    padding: 8px;
}
QTabBar::tab {
    background: #f1f5f9;
    color: #475569;
    padding: 10px 15px;
    border-radius: 10px;
    margin-right: 6px;
    margin-bottom: 6px;
    font-weight: 500;
}
QTabBar::tab:hover {
    background: #e2e8f0;
    color: #0f172a;
}
QTabBar::tab:selected {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #4f46e5);
    color: #ffffff;
    font-weight: 600;
}
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #4f46e5);
    color: #ffffff;
    border: none;
    border-radius: 9px;
    padding: 8px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1d4ed8, stop:1 #4338ca);
}
QPushButton#secondary {
    background: #f1f5f9;
    color: #1e293b;
    border: 1px solid #cbd5e1;
}
QPushButton#secondary:hover {
    background: #e2e8f0;
}
QPushButton#danger {
    background: #ef4444;
    color: #ffffff;
}
QPushButton#danger:hover {
    background: #dc2626;
}
QProgressBar {
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    text-align: center;
    background: #f1f5f9;
    color: #0f172a;
    font-weight: 600;
    height: 22px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38bdf8, stop:1 #4f46e5);
    border-radius: 7px;
}
QTableWidget, QListWidget {
    background: #ffffff;
    alternate-background-color: #f8fafc;
    gridline-color: #e2e8f0;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    selection-background-color: #dbeafe;
    selection-color: #1e3a8a;
}
QLineEdit {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 9px;
    padding: 7px 12px;
    color: #0f172a;
}
QLineEdit:focus {
    border: 1.5px solid #2563eb;
    background: #ffffff;
}
QHeaderView::section {
    background: #f1f5f9;
    color: #334155;
    padding: 7px;
    border: 0;
    border-bottom: 1px solid #cbd5e1;
    font-weight: 600;
}
"""


class LiveChartWidget(QWidget):
    """Zero-dependency smooth QPainter 60-second area chart."""
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(290)
        self.cpu_data: list[float] = [0.0] * 60
        self.ram_data: list[float] = [0.0] * 60

    def update_data(self, cpu: list[float], ram: list[float]) -> None:
        self.cpu_data = cpu
        self.ram_data = ram
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        rect = self.rect().adjusted(44, 24, -18, -32)
        p.fillRect(self.rect(), QColor("#ffffff"))

        # Grid lines
        p.setPen(QPen(QColor("#e2e8f0"), 1, Qt.DashLine))
        for pct in (0, 25, 50, 75, 100):
            y = rect.bottom() - (pct / 100.0) * rect.height()
            p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            p.setPen(QColor("#64748b"))
            p.drawText(QRectF(4, y - 8, 36, 16), Qt.AlignRight | Qt.AlignVCenter, f"{pct}%")
            p.setPen(QPen(QColor("#e2e8f0"), 1, Qt.DashLine))

        def draw_series(values: list[float], stroke: str, fill_top: QColor) -> None:
            if len(values) < 2:
                return
            path = QPainterPath()
            area = QPainterPath()
            step_x = rect.width() / max(len(values) - 1, 1)
            for i, v in enumerate(values):
                x = rect.left() + i * step_x
                y = rect.bottom() - (max(0.0, min(100.0, v)) / 100.0) * rect.height()
                if i == 0:
                    path.moveTo(x, y)
                    area.moveTo(x, rect.bottom())
                    area.lineTo(x, y)
                else:
                    path.lineTo(x, y)
                    area.lineTo(x, y)
            area.lineTo(rect.right(), rect.bottom())
            area.closeSubpath()

            grad = QLinearGradient(0, rect.top(), 0, rect.bottom())
            grad.setColorAt(0.0, fill_top)
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillPath(area, grad)
            p.setPen(QPen(QColor(stroke), 2.5))
            p.drawPath(path)

        draw_series(self.ram_data, "#10b981", QColor(16, 185, 129, 55))
        draw_series(self.cpu_data, "#2563eb", QColor(37, 99, 235, 65))

        # Legend
        p.setPen(QColor("#0f172a"))
        p.fillRect(rect.left(), rect.bottom() + 12, 12, 4, QColor("#2563eb"))
        p.drawText(rect.left() + 18, rect.bottom() + 18, "CPU %")
        p.fillRect(rect.left() + 80, rect.bottom() + 12, 12, 4, QColor("#10b981"))
        p.drawText(rect.left() + 98, rect.bottom() + 18, "RAM %")


def dir_size_bytes(path: Path) -> int:
    total = 0
    for root, _, files in os.walk(path, followlinks=False):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                continue
    return total


class ScanWorker(QObject):
    finished = Signal(dict)

    def __init__(self, targets: dict[str, Path]) -> None:
        super().__init__()
        self.targets = targets

    def run(self) -> None:
        sizes = {label: dir_size_bytes(p) for label, p in self.targets.items()}
        self.finished.emit(sizes)


class DuplicateWorker(QObject):
    finished = Signal(list)

    def __init__(self, folder: Path) -> None:
        super().__init__()
        self.folder = folder

    def run(self) -> None:
        by_size: dict[int, list[Path]] = defaultdict(list)
        for root, _, files in os.walk(self.folder, followlinks=False):
            for name in files:
                p = Path(root) / name
                try:
                    sz = p.stat().st_size
                    if sz > 0:
                        by_size[sz].append(p)
                except OSError:
                    continue

        dups = []
        for sz, paths in by_size.items():
            if len(paths) < 2:
                continue
            by_hash: dict[str, list[Path]] = defaultdict(list)
            for p in paths:
                try:
                    h = hashlib.sha256()
                    with open(p, "rb") as f:
                        while chunk := f.read(65536):
                            h.update(chunk)
                    by_hash[h.hexdigest()].append(p)
                except OSError:
                    continue
            for _, group in by_hash.items():
                if len(group) > 1:
                    dups.append((sz, [str(g) for g in group]))
        dups.sort(key=lambda x: x[0] * (len(x[1]) - 1), reverse=True)
        self.finished.emit(dups[:100])


class LargeFileWorker(QObject):
    finished = Signal(list)

    def __init__(self, folder: Path, limit: int = 50) -> None:
        super().__init__()
        self.folder = folder
        self.limit = limit

    def run(self) -> None:
        found = []
        for root, _, files in os.walk(self.folder, followlinks=False):
            for name in files:
                p = Path(root) / name
                try:
                    sz = p.stat().st_size
                    if sz >= 1024 * 1024:
                        found.append((sz, str(p)))
                except OSError:
                    continue
        found.sort(key=lambda x: x[0], reverse=True)
        self.finished.emit(found[: self.limit])


class PyAcerWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.backend = get_backend()
        self.setWindowTitle(f"PyAcer Pro — Dynamic System Optimizer ({platform.system()})")
        self.resize(1220, 780)
        self.setStyleSheet(WHITE_QSS)

        self.history_len = 60
        self.cpu_hist = deque([0.0] * self.history_len, maxlen=self.history_len)
        self.ram_hist = deque([0.0] * self.history_len, maxlen=self.history_len)
        self.scan_results: dict[str, int] = {}

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(16, 14, 16, 14)
        root_layout.setSpacing(12)

        # Header Bar
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("PyAcer Pro")
        title.setObjectName("heroTitle")
        sub = QLabel(f"{platform.node()}  •  {platform.platform()}  •  {psutil.cpu_count(logical=True)} CPU threads")
        sub.setObjectName("muted")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        header.addLayout(title_box)
        header.addStretch()

        export_btn = QPushButton("Export Health Snapshot (JSON)")
        export_btn.setObjectName("secondary")
        export_btn.clicked.connect(self._export_snapshot)
        header.addWidget(export_btn)
        root_layout.addLayout(header)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_dashboard(), "Dashboard")
        self.tabs.addTab(self._build_resources(), "Resources")
        self.tabs.addTab(self._build_cleaner(), "Cleaner")
        self.tabs.addTab(self._build_duplicates(), "Duplicate Finder")
        self.tabs.addTab(self._build_large_files(), "Large File Radar")
        self.tabs.addTab(self._build_ports(), "Ports & Network")
        self.tabs.addTab(self._build_processes(), "Processes")
        self.tabs.addTab(self._build_startups(), "Startup")
        self.tabs.addTab(self._build_services(), "Services")
        self.tabs.addTab(self._build_apps(), "Uninstaller")
        root_layout.addWidget(self.tabs)

        self.setCentralWidget(root)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick_telemetry)
        self.timer.start(1000)
        self._tick_telemetry()

    def _make_card(self, title: str, widget: QWidget) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lbl = QLabel(title)
        lbl.setStyleSheet("font-weight: 700; color: #334155;")
        lay.addWidget(lbl)
        lay.addWidget(widget)
        return card

    def _build_dashboard(self) -> QWidget:
        w = QWidget()
        grid = QGridLayout(w)
        grid.setSpacing(14)

        self.cpu_bar = QProgressBar()
        self.ram_bar = QProgressBar()
        self.disk_bar = QProgressBar()
        self.batt_label = QLabel("Battery: Detecting...")

        grid.addWidget(self._make_card("CPU Usage", self.cpu_bar), 0, 0)
        grid.addWidget(self._make_card("Memory (RAM)", self.ram_bar), 0, 1)
        grid.addWidget(self._make_card("Root Disk Usage", self.disk_bar), 1, 0)
        grid.addWidget(self._make_card("Power & Uptime", self.batt_label), 1, 1)

        self.dash_chart = LiveChartWidget()
        grid.addWidget(self._make_card("Live Performance Pulse (60s)", self.dash_chart), 2, 0, 1, 2)
        return w

    def _build_resources(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        self.res_chart = LiveChartWidget()
        layout.addWidget(self._make_card("Real-Time CPU & RAM Utilization", self.res_chart))
        return w

    def _build_cleaner(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        row = QHBoxLayout()
        self.scan_btn = QPushButton("Scan Safe Caches")
        self.clean_btn = QPushButton("Clean Selected")
        self.clean_btn.setObjectName("danger")
        self.scan_btn.clicked.connect(self._start_scan)
        self.clean_btn.clicked.connect(self._clean_selected)
        row.addWidget(self.scan_btn)
        row.addWidget(self.clean_btn)
        row.addStretch()
        layout.addLayout(row)

        self.clean_list = QListWidget()
        layout.addWidget(self.clean_list)
        return w

    def _build_duplicates(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        row = QHBoxLayout()
        self.dup_path = QLineEdit(str(Path.home() / "Downloads"))
        pick_btn = QPushButton("Choose Folder")
        pick_btn.setObjectName("secondary")
        pick_btn.clicked.connect(lambda: self._pick_dir(self.dup_path))
        self.dup_scan_btn = QPushButton("Find Duplicates (SHA-256)")
        self.dup_scan_btn.clicked.connect(self._start_dup_scan)
        row.addWidget(self.dup_path)
        row.addWidget(pick_btn)
        row.addWidget(self.dup_scan_btn)
        layout.addLayout(row)

        self.dup_table = QTableWidget(0, 3)
        self.dup_table.setAlternatingRowColors(True)
        self.dup_table.setHorizontalHeaderLabels(["File Size (MB)", "Copies", "Paths"])
        self.dup_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        layout.addWidget(self.dup_table)
        return w

    def _build_large_files(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        row = QHBoxLayout()
        self.large_path = QLineEdit(str(Path.home()))
        pick_btn = QPushButton("Choose Folder")
        pick_btn.setObjectName("secondary")
        pick_btn.clicked.connect(lambda: self._pick_dir(self.large_path))
        self.large_scan_btn = QPushButton("Scan Large Files")
        self.large_scan_btn.clicked.connect(self._start_large_scan)
        row.addWidget(self.large_path)
        row.addWidget(pick_btn)
        row.addWidget(self.large_scan_btn)
        layout.addLayout(row)

        self.large_table = QTableWidget(0, 2)
        self.large_table.setAlternatingRowColors(True)
        self.large_table.setHorizontalHeaderLabels(["Size (MB)", "File Path"])
        self.large_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.large_table)
        return w

    def _build_ports(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        btn = QPushButton("Refresh Listening Ports")
        btn.clicked.connect(self._refresh_ports)
        layout.addWidget(btn)
        self.ports_table = QTableWidget(0, 4)
        self.ports_table.setAlternatingRowColors(True)
        self.ports_table.setHorizontalHeaderLabels(["Protocol", "Local Address", "Status", "PID"])
        self.ports_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.ports_table)
        self._refresh_ports()
        return w

    def _build_processes(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        top = QHBoxLayout()
        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter processes by name...")
        kill_btn = QPushButton("Terminate Selected")
        kill_btn.setObjectName("danger")
        kill_btn.clicked.connect(self._kill_selected_proc)
        top.addWidget(self.filter_input)
        top.addWidget(kill_btn)
        layout.addLayout(top)

        self.proc_table = QTableWidget(0, 4)
        self.proc_table.setAlternatingRowColors(True)
        self.proc_table.setHorizontalHeaderLabels(["PID", "Name", "CPU %", "RAM (MB)"])
        self.proc_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.proc_table)
        return w

    def _build_startups(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        btn = QPushButton("Refresh Startup Entries")
        btn.clicked.connect(self._refresh_startups)
        layout.addWidget(btn)
        self.startup_table = QTableWidget(0, 3)
        self.startup_table.setAlternatingRowColors(True)
        self.startup_table.setHorizontalHeaderLabels(["Name", "Command", "Status"])
        self.startup_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.startup_table)
        self._refresh_startups()
        return w

    def _build_services(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        btn = QPushButton("Refresh Services")
        btn.clicked.connect(self._refresh_services)
        layout.addWidget(btn)
        self.services_table = QTableWidget(0, 3)
        self.services_table.setAlternatingRowColors(True)
        self.services_table.setHorizontalHeaderLabels(["Service", "State", "Type/Sub"])
        self.services_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        layout.addWidget(self.services_table)
        self._refresh_services()
        return w

    def _build_apps(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        btn = QPushButton("Refresh Installed Applications")
        btn.clicked.connect(self._refresh_apps)
        layout.addWidget(btn)
        self.apps_table = QTableWidget(0, 2)
        self.apps_table.setAlternatingRowColors(True)
        self.apps_table.setHorizontalHeaderLabels(["Application / Package", "Version"])
        self.apps_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        layout.addWidget(self.apps_table)
        self._refresh_apps()
        return w

    def _pick_dir(self, target: QLineEdit) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Select Folder", target.text())
        if chosen:
            target.setText(chosen)

    def _tick_telemetry(self) -> None:
        cpu = psutil.cpu_percent(interval=None)
        ram = psutil.virtual_memory().percent
        root_mount = "C:\\" if platform.system().lower() == "windows" else "/"
        disk = psutil.disk_usage(root_mount).percent

        self.cpu_bar.setValue(int(cpu))
        self.ram_bar.setValue(int(ram))
        self.disk_bar.setValue(int(disk))

        batt = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        if batt:
            state = "Charging" if batt.power_plugged else "Discharging"
            self.batt_label.setText(f"Battery: {batt.percent:.0f}% ({state})")
        else:
            self.batt_label.setText("AC / Desktop Power")

        self.cpu_hist.append(cpu)
        self.ram_hist.append(ram)
        c_list, r_list = list(self.cpu_hist), list(self.ram_hist)
        self.dash_chart.update_data(c_list, r_list)
        self.res_chart.update_data(c_list, r_list)

        if self.tabs.currentIndex() == 6:
            self._refresh_procs()

    def _refresh_ports(self) -> None:
        rows = []
        try:
            for c in psutil.net_connections(kind="inet"):
                laddr = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "—"
                proto = "TCP" if c.type == 1 else "UDP"
                rows.append((proto, laddr, c.status or "—", str(c.pid or "—")))
        except (psutil.AccessDenied, PermissionError):
            rows.append(("N/A", "Run with elevated permissions to view all ports", "Denied", "—"))
        self.ports_table.setRowCount(len(rows[:150]))
        for i, (proto, laddr, status, pid) in enumerate(rows[:150]):
            self.ports_table.setItem(i, 0, QTableWidgetItem(proto))
            self.ports_table.setItem(i, 1, QTableWidgetItem(laddr))
            self.ports_table.setItem(i, 2, QTableWidgetItem(status))
            self.ports_table.setItem(i, 3, QTableWidgetItem(pid))

    def _refresh_procs(self) -> None:
        needle = self.filter_input.text().strip().lower()
        rows = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
            try:
                info = p.info
                name = info.get("name") or ""
                if needle and needle not in name.lower():
                    continue
                rss_mb = (info["memory_info"].rss / (1024 * 1024)) if info.get("memory_info") else 0.0
                rows.append((info["pid"], name, info.get("cpu_percent") or 0.0, rss_mb))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        rows.sort(key=lambda r: r[2], reverse=True)
        rows = rows[:150]
        self.proc_table.setRowCount(len(rows))
        for i, (pid, name, cpu, rss_mb) in enumerate(rows):
            self.proc_table.setItem(i, 0, QTableWidgetItem(str(pid)))
            self.proc_table.setItem(i, 1, QTableWidgetItem(name))
            self.proc_table.setItem(i, 2, QTableWidgetItem(f"{cpu:.1f}"))
            self.proc_table.setItem(i, 3, QTableWidgetItem(f"{rss_mb:.1f}"))

    def _refresh_startups(self) -> None:
        items = self.backend.list_startups()
        self.startup_table.setRowCount(len(items))
        for i, row in enumerate(items):
            self.startup_table.setItem(i, 0, QTableWidgetItem(row["name"]))
            self.startup_table.setItem(i, 1, QTableWidgetItem(row["command"]))
            self.startup_table.setItem(i, 2, QTableWidgetItem(row["status"]))

    def _refresh_services(self) -> None:
        items = self.backend.list_services()
        self.services_table.setRowCount(len(items))
        for i, row in enumerate(items):
            self.services_table.setItem(i, 0, QTableWidgetItem(row["name"]))
            self.services_table.setItem(i, 1, QTableWidgetItem(row["state"]))
            self.services_table.setItem(i, 2, QTableWidgetItem(row["sub"]))

    def _refresh_apps(self) -> None:
        items = self.backend.list_installed_apps()
        self.apps_table.setRowCount(len(items))
        for i, row in enumerate(items):
            self.apps_table.setItem(i, 0, QTableWidgetItem(row["name"]))
            self.apps_table.setItem(i, 1, QTableWidgetItem(row["version"]))

    def _kill_selected_proc(self) -> None:
        row = self.proc_table.currentRow()
        if row < 0:
            return
        pid = int(self.proc_table.item(row, 0).text())
        if pid in (0, 4):
            QMessageBox.warning(self, "Protected", "Refusing to terminate core kernel process.")
            return
        try:
            psutil.Process(pid).terminate()
            self._refresh_procs()
        except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _start_scan(self) -> None:
        self.scan_btn.setEnabled(False)
        targets = self.backend.get_clean_targets()
        self.scan_thread = QThread(self)
        self.scan_worker = ScanWorker(targets)
        self.scan_worker.moveToThread(self.scan_thread)
        self.scan_thread.started.connect(self.scan_worker.run)
        self.scan_worker.finished.connect(self._on_scan_done)
        self.scan_worker.finished.connect(self.scan_thread.quit)
        self.scan_thread.start()

    def _on_scan_done(self, sizes: dict[str, int]) -> None:
        self.scan_results = sizes
        self.clean_list.clear()
        for label, size in sizes.items():
            mb = size / (1024 * 1024)
            self.clean_list.addItem(f"{label} — {mb:.1f} MB")
        self.scan_btn.setEnabled(True)

    def _clean_selected(self) -> None:
        targets = self.backend.get_clean_targets()
        idx = self.clean_list.currentRow()
        if idx < 0:
            return
        label = list(self.scan_results.keys())[idx]
        target = targets.get(label)
        if not target:
            return
        confirm = QMessageBox.question(self, "Confirm Clean", f"Delete contents of {target}?")
        if confirm != QMessageBox.Yes:
            return
        for child in target.iterdir():
            try:
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink(missing_ok=True)
            except OSError:
                continue
        self._start_scan()

    def _start_dup_scan(self) -> None:
        folder = Path(self.dup_path.text())
        if not folder.exists():
            return
        self.dup_scan_btn.setEnabled(False)
        self.dup_thread = QThread(self)
        self.dup_worker = DuplicateWorker(folder)
        self.dup_worker.moveToThread(self.dup_thread)
        self.dup_thread.started.connect(self.dup_worker.run)
        self.dup_worker.finished.connect(self._on_dup_done)
        self.dup_worker.finished.connect(self.dup_thread.quit)
        self.dup_thread.start()

    def _on_dup_done(self, dups: list) -> None:
        self.dup_table.setRowCount(len(dups))
        for i, (sz, paths) in enumerate(dups):
            self.dup_table.setItem(i, 0, QTableWidgetItem(f"{sz / (1024 * 1024):.2f}"))
            self.dup_table.setItem(i, 1, QTableWidgetItem(str(len(paths))))
            self.dup_table.setItem(i, 2, QTableWidgetItem("  |  ".join(paths)))
        self.dup_scan_btn.setEnabled(True)

    def _start_large_scan(self) -> None:
        folder = Path(self.large_path.text())
        if not folder.exists():
            return
        self.large_scan_btn.setEnabled(False)
        self.large_thread = QThread(self)
        self.large_worker = LargeFileWorker(folder)
        self.large_worker.moveToThread(self.large_thread)
        self.large_thread.started.connect(self.large_worker.run)
        self.large_worker.finished.connect(self._on_large_done)
        self.large_worker.finished.connect(self.large_thread.quit)
        self.large_thread.start()

    def _on_large_done(self, found: list) -> None:
        self.large_table.setRowCount(len(found))
        for i, (sz, path_str) in enumerate(found):
            self.large_table.setItem(i, 0, QTableWidgetItem(f"{sz / (1024 * 1024):.2f}"))
            self.large_table.setItem(i, 1, QTableWidgetItem(path_str))
        self.large_scan_btn.setEnabled(True)

    def _export_snapshot(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save Health Snapshot", "pyacer_snapshot.json", "JSON (*.json)")
        if not path:
            return
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "host": platform.node(),
            "os": platform.platform(),
            "cpu_percent": psutil.cpu_percent(interval=None),
            "ram_percent": psutil.virtual_memory().percent,
            "disk_percent": psutil.disk_usage("C:\\" if platform.system().lower() == "windows" else "/").percent,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=2)
        QMessageBox.information(self, "Saved", f"Health snapshot saved to {path}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = PyAcerWindow()
    win.show()
    sys.exit(app.exec())
