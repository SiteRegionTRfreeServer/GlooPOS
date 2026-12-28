from __future__ import annotations

import csv
import json
import os
import platform
import sys
import time
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import psutil
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPushButton, QProgressBar, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget, QFileDialog,
    QHeaderView, QLineEdit, QCheckBox, QSpinBox, QFormLayout, QGroupBox
)

APP_NAME = "TRfree Pulse"
APP_VERSION = "1.0.0"
DATA_DIR = Path.home() / ".trfree-pulse"
CONFIG_FILE = DATA_DIR / "settings.json"


@dataclass
class Snapshot:
    timestamp: float
    cpu: float
    memory: float
    disk: float
    sent: int
    received: int


class Sparkline(QWidget):
    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self.values = deque(maxlen=90)
        self.color = QColor(color)
        self.setMinimumHeight(52)

    def push(self, value: float):
        self.values.append(max(0.0, min(100.0, value)))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(2, 4, -2, -4)
        p.fillRect(self.rect(), QColor("#171a22"))
        if len(self.values) < 2:
            return
        points = list(self.values)
        path = []
        for i, value in enumerate(points):
            x = rect.left() + i * rect.width() / max(1, len(points) - 1)
            y = rect.bottom() - value / 100 * rect.height()
            path.append((int(x), int(y)))
        pen = QPen(self.color, 2)
        p.setPen(pen)
        for a, b in zip(path, path[1:]):
            p.drawLine(a[0], a[1], b[0], b[1])


class MetricCard(QFrame):
    def __init__(self, title: str, color: str):
        super().__init__()
        self.setObjectName("metricCard")
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        self.title = QLabel(title.upper())
        self.title.setObjectName("muted")
        self.value = QLabel("--")
        self.value.setObjectName("metricValue")
        self.detail = QLabel("Waiting for sample")
        self.detail.setObjectName("muted")
        header.addWidget(self.title)
        header.addStretch()
        layout.addLayout(header)
        layout.addWidget(self.value)
        layout.addWidget(self.detail)
        self.chart = Sparkline(color)
        layout.addWidget(self.chart)

    def update_metric(self, value: float, detail: str, suffix="%"):
        self.value.setText(f"{value:.1f}{suffix}")
        self.detail.setText(detail)
        self.chart.push(value)


class PulseWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} · {APP_VERSION}")
        self.resize(1120, 760)
        self.setMinimumSize(QSize(850, 620))
        self.config = self.load_config()
        self.history: deque[Snapshot] = deque(maxlen=86400)
        self.last_net = psutil.net_io_counters()
        self.last_time = time.time()
        self.latest = None
        self.build_ui()
        self.apply_theme()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(self.config.get("interval_ms", 1000))
        self.refresh()

    def load_config(self):
        defaults = {"interval_ms": 1000, "cpu_alert": 90, "memory_alert": 90,
                    "alerts_enabled": True}
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            if CONFIG_FILE.exists():
                defaults.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        return defaults

    def save_config(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(self.config, indent=2), encoding="utf-8")

    def build_ui(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        top = QHBoxLayout()
        brand = QLabel("TRfree <b>Pulse</b>")
        brand.setObjectName("brand")
        self.status = QLabel("INITIALIZING")
        self.status.setObjectName("status")
        top.addWidget(brand)
        top.addStretch()
        top.addWidget(self.status)
        outer.addLayout(top)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.dashboard_tab(), "Overview")
        self.tabs.addTab(self.process_tab(), "Processes")
        self.tabs.addTab(self.settings_tab(), "Settings")
        outer.addWidget(self.tabs)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Local system telemetry · no account or cloud required")

    def dashboard_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.cards = {}
        grid = QGridLayout()
        for index, (key, title, color) in enumerate([
            ("cpu", "CPU", "#ff5364"), ("memory", "Memory", "#55b8ff"),
            ("disk", "Disk", "#b58cff"), ("network", "Network", "#53d6a5")
        ]):
            card = MetricCard(title, color)
            self.cards[key] = card
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)

        info = QGroupBox("System information")
        form = QFormLayout(info)
        self.os_label = QLabel(f"{platform.system()} {platform.release()} · {platform.machine()}")
        self.cpu_label = QLabel(f"{psutil.cpu_count(logical=False) or '?'} physical / {psutil.cpu_count()} logical cores")
        self.boot_label = QLabel(datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S"))
        self.uptime_label = QLabel("--")
        form.addRow("Operating system", self.os_label)
        form.addRow("Processors", self.cpu_label)
        form.addRow("Boot time", self.boot_label)
        form.addRow("Uptime", self.uptime_label)
        layout.addWidget(info)

        actions = QHBoxLayout()
        export = QPushButton("Export history CSV")
        export.clicked.connect(self.export_csv)
        refresh = QPushButton("Refresh now")
        refresh.clicked.connect(self.refresh)
        actions.addWidget(export)
        actions.addWidget(refresh)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addStretch()
        return page

    def process_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        controls = QHBoxLayout()
        self.process_filter = QLineEdit()
        self.process_filter.setPlaceholderText("Filter by process name or PID…")
        self.process_filter.textChanged.connect(self.populate_processes)
        sort = QComboBox()
        sort.addItems(["Memory (high to low)", "CPU (high to low)", "PID"])
        sort.currentIndexChanged.connect(self.populate_processes)
        self.process_sort = sort
        controls.addWidget(self.process_filter, 1)
        controls.addWidget(sort)
        layout.addLayout(controls)
        self.process_table = QTableWidget(0, 5)
        self.process_table.setHorizontalHeaderLabels(["PID", "Process", "CPU %", "Memory %", "Status"])
        self.process_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.process_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.process_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.process_table.setAlternatingRowColors(True)
        layout.addWidget(self.process_table)
        note = QLabel("Process termination is intentionally not included: this monitor is read-only.")
        note.setObjectName("muted")
        layout.addWidget(note)
        return page

    def settings_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        group = QGroupBox("Monitoring")
        form = QFormLayout(group)
        self.interval = QComboBox()
        for label, value in [("1 second", 1000), ("2 seconds", 2000),
                             ("5 seconds", 5000), ("10 seconds", 10000)]:
            self.interval.addItem(label, value)
        idx = self.interval.findData(self.config["interval_ms"])
        self.interval.setCurrentIndex(max(0, idx))
        form.addRow("Sampling interval", self.interval)
        self.alerts = QCheckBox("Enable high-usage notifications")
        self.alerts.setChecked(self.config.get("alerts_enabled", True))
        form.addRow(self.alerts)
        self.cpu_threshold = QSpinBox()
        self.cpu_threshold.setRange(50, 100)
        self.cpu_threshold.setSuffix(" %")
        self.cpu_threshold.setValue(self.config.get("cpu_alert", 90))
        form.addRow("CPU alert threshold", self.cpu_threshold)
        self.memory_threshold = QSpinBox()
        self.memory_threshold.setRange(50, 100)
        self.memory_threshold.setSuffix(" %")
        self.memory_threshold.setValue(self.config.get("memory_alert", 90))
        form.addRow("Memory alert threshold", self.memory_threshold)
        layout.addWidget(group)
        save = QPushButton("Save settings")
        save.clicked.connect(self.save_settings)
        layout.addWidget(save)
        layout.addStretch()
        return page

    def apply_theme(self):
        self.setStyleSheet("""
            QWidget { background: #10131a; color: #e8ebf2; font-size: 13px; }
            QMainWindow, QTabWidget::pane { background: #10131a; }
            QLabel#brand { font-size: 23px; font-weight: 700; padding: 10px 2px; }
            QLabel#status { color: #53d6a5; font-weight: 700; letter-spacing: 1px; }
            QLabel#muted { color: #929aaa; }
            QLabel#metricValue { font-size: 30px; font-weight: 700; }
            QFrame#metricCard, QGroupBox {
                background: #191e29; border: 1px solid #2a3241; border-radius: 10px;
            }
            QFrame#metricCard { padding: 8px; }
            QGroupBox { margin-top: 12px; padding: 14px; font-weight: 600; }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; }
            QTabBar::tab { background: #191e29; padding: 11px 20px; margin-right: 4px; }
            QTabBar::tab:selected { background: #293449; color: #ffffff; }
            QPushButton { background: #e52d46; color: white; border: 0; border-radius: 6px;
                          padding: 9px 14px; font-weight: 600; }
            QPushButton:hover { background: #ff4058; }
            QLineEdit, QComboBox, QSpinBox, QTableWidget {
                background: #191e29; border: 1px solid #30394a; border-radius: 5px;
                padding: 7px; selection-background-color: #9c2639;
            }
            QHeaderView::section { background: #222a38; padding: 8px; border: 0; }
            QTableWidget { gridline-color: #2a3241; }
            QStatusBar { color: #929aaa; }
        """)

    def refresh(self):
        try:
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            disk_path = os.path.abspath(os.sep)
            disk = psutil.disk_usage(disk_path)
            net = psutil.net_io_counters()
            now = time.time()
            elapsed = max(0.001, now - self.last_time)
            sent_rate = max(0, net.bytes_sent - self.last_net.bytes_sent) / elapsed
            recv_rate = max(0, net.bytes_recv - self.last_net.bytes_recv) / elapsed
            self.last_net, self.last_time = net, now
            self.latest = Snapshot(now, cpu, mem.percent, disk.percent, net.bytes_sent, net.bytes_recv)
            self.history.append(self.latest)
            self.cards["cpu"].update_metric(cpu, f"{psutil.cpu_count() or 0} logical cores")
            self.cards["memory"].update_metric(mem.percent, f"{self.format_bytes(mem.used)} / {self.format_bytes(mem.total)}")
            self.cards["disk"].update_metric(disk.percent, f"{self.format_bytes(disk.free)} free on system volume")
            self.cards["network"].update_metric(min(100, (sent_rate + recv_rate) / (1024 * 1024) * 10),
                                                  f"↑ {self.format_bytes(sent_rate)}/s  ↓ {self.format_bytes(recv_rate)}/s")
            self.uptime_label.setText(self.format_duration(now - psutil.boot_time()))
            self.status.setText("MONITORING")
            self.populate_processes()
            self.check_alerts(cpu, mem.percent)
        except Exception as exc:
            self.status.setText("MONITOR ERROR")
            self.statusBar().showMessage(f"Telemetry error: {exc}")

    def populate_processes(self):
        if not hasattr(self, "process_table"):
            return
        query = self.process_filter.text().strip().lower()
        rows = []
        for proc in psutil.process_iter(["pid", "name", "memory_percent", "status"]):
            try:
                info = proc.info
                name = info.get("name") or "Unknown"
                pid = info.get("pid") or 0
                if query and query not in name.lower() and query not in str(pid):
                    continue
                rows.append((pid, name, proc.cpu_percent(None),
                             info.get("memory_percent") or 0.0, info.get("status") or ""))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        mode = self.process_sort.currentIndex()
        if mode == 0:
            rows.sort(key=lambda x: x[3], reverse=True)
        elif mode == 1:
            rows.sort(key=lambda x: x[2], reverse=True)
        else:
            rows.sort(key=lambda x: x[0])
        self.process_table.setSortingEnabled(False)
        self.process_table.setRowCount(min(len(rows), 250))
        for row, values in enumerate(rows[:250]):
            for col, value in enumerate(values):
                text = f"{value:.1f}" if isinstance(value, float) else str(value)
                self.process_table.setItem(row, col, QTableWidgetItem(text))
        self.process_table.setSortingEnabled(True)

    def check_alerts(self, cpu, memory):
        if not self.config.get("alerts_enabled", True):
            return
        now = time.time()
        if not hasattr(self, "_last_alert"):
            self._last_alert = {}
        for key, value, threshold in [
            ("CPU", cpu, self.config.get("cpu_alert", 90)),
            ("Memory", memory, self.config.get("memory_alert", 90))
        ]:
            if value >= threshold and now - self._last_alert.get(key, 0) > 60:
                self._last_alert[key] = now
                self.statusBar().showMessage(f"High {key.lower()} usage: {value:.1f}%")

    def save_settings(self):
        self.config.update({
            "interval_ms": self.interval.currentData(),
            "alerts_enabled": self.alerts.isChecked(),
            "cpu_alert": self.cpu_threshold.value(),
            "memory_alert": self.memory_threshold.value()
        })
        try:
            self.save_config()
            self.timer.setInterval(self.config["interval_ms"])
            QMessageBox.information(self, "Settings", "Settings saved.")
        except OSError as exc:
            QMessageBox.critical(self, "Settings error", str(exc))

    def export_csv(self):
        if not self.history:
            QMessageBox.information(self, "Export", "No telemetry samples yet.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export telemetry", f"trfree-pulse-{datetime.now():%Y%m%d-%H%M%S}.csv",
            "CSV files (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["timestamp", "datetime", "cpu_percent", "memory_percent",
                                 "disk_percent", "network_sent_bytes", "network_received_bytes"])
                for item in self.history:
                    writer.writerow([item.timestamp, datetime.fromtimestamp(item.timestamp).isoformat(),
                                     item.cpu, item.memory, item.disk, item.sent, item.received])
            QMessageBox.information(self, "Export complete", f"Saved {len(self.history)} samples.")
        except OSError as exc:
            QMessageBox.critical(self, "Export error", str(exc))

    @staticmethod
    def format_bytes(value):
        amount = float(value)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if amount < 1024 or unit == "TB":
                return f"{amount:.1f} {unit}"
            amount /= 1024
        return f"{amount:.1f} TB"

    @staticmethod
    def format_duration(seconds):
        seconds = max(0, int(seconds))
        days, seconds = divmod(seconds, 86400)
        hours, seconds = divmod(seconds, 3600)
        minutes, seconds = divmod(seconds, 60)
        return f"{days}d {hours:02}h {minutes:02}m {seconds:02}s"


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("TRfree")
    window = PulseWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
