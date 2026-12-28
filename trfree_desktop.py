from __future__ import annotations

import csv
import json
import os
import platform
import subprocess
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import psutil
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QStackedWidget, QLineEdit,
    QListWidget, QListWidgetItem, QDialog, QFormLayout, QComboBox,
    QSpinBox, QCheckBox, QMessageBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog
)

APP_NAME = "TRfree Desktop"
APP_VERSION = "0.1.0"
DATA_DIR = Path.home() / ".trfree-desktop"
CONFIG_FILE = DATA_DIR / "settings.json"
ACCENT, PANEL = "#ff3038", "#19191f"


def load_settings():
    settings = {"interval_ms": 1000, "cpu_alert": 90, "memory_alert": 90, "alerts_enabled": True}
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if CONFIG_FILE.exists():
            stored = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                settings.update(stored)
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary = CONFIG_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    temporary.replace(CONFIG_FILE)


def fmt_bytes(value):
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{amount:.1f} TB"


class Sparkline(QWidget):
    def __init__(self, color):
        super().__init__()
        self.values = deque(maxlen=48)
        self.color = QColor(color)
        self.setMinimumHeight(40)

    def push(self, value):
        self.values.append(max(0.0, min(100.0, float(value))))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(PANEL))
        if len(self.values) < 2:
            return
        rect = self.rect().adjusted(2, 4, -2, -4)
        points = [QPoint(
            int(rect.left() + i * rect.width() / (len(self.values) - 1)),
            int(rect.bottom() - value / 100 * rect.height())
        ) for i, value in enumerate(self.values)]
        painter.setPen(QPen(self.color, 2))
        for a, b in zip(points, points[1:]):
            painter.drawLine(a, b)


class MetricTile(QFrame):
    def __init__(self, title, color):
        super().__init__()
        self.setObjectName("metricTile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 13, 15, 12)
        top = QHBoxLayout()
        name = QLabel(title.upper())
        name.setObjectName("muted")
        self.value = QLabel("--")
        self.value.setObjectName("metricValue")
        top.addWidget(name)
        top.addStretch()
        layout.addLayout(top)
        layout.addWidget(self.value)
        self.detail = QLabel("In attesa dei dati…")
        self.detail.setObjectName("muted")
        layout.addWidget(self.detail)
        self.graph = Sparkline(color)
        layout.addWidget(self.graph)

    def update_value(self, value, detail, graph_value):
        self.value.setText(value)
        self.detail.setText(detail)
        self.graph.push(graph_value)


class PulsePage(QWidget):
    """Live TRfree Pulse monitor embedded in TRfree Desktop."""

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.history = deque(maxlen=86400)
        self.last_net = psutil.net_io_counters()
        self.last_sample = time.monotonic()
        self.last_alert = {}
        self.build()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(int(settings.get("interval_ms", 1000)))
        self.refresh()

    def build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        header = QHBoxLayout()
        title = QLabel("TRfree <b>Pulse</b>")
        title.setObjectName("pageTitle")
        self.status = QLabel("● LIVE")
        self.status.setObjectName("live")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.status)
        layout.addLayout(header)
        subtitle = QLabel("Monitoraggio locale delle risorse del Mac.")
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)

        grid = QGridLayout()
        grid.setSpacing(14)
        self.tiles = {
            "cpu": MetricTile("Processore", ACCENT),
            "ram": MetricTile("Memoria", "#55b8ff"),
            "disk": MetricTile("Disco di sistema", "#b58cff"),
            "network": MetricTile("Rete", "#53d6a5")
        }
        for i, tile in enumerate(self.tiles.values()):
            grid.addWidget(tile, i // 2, i % 2)
        layout.addLayout(grid)

        system = QFrame()
        system.setObjectName("surface")
        info = QGridLayout(system)
        info.setContentsMargins(15, 12, 15, 12)
        values = [
            ("SISTEMA", QLabel(f"{platform.system()} {platform.release()} · {platform.machine()}")),
            ("CPU", QLabel(f"{psutil.cpu_count(logical=False) or '?'} core fisici · {psutil.cpu_count()} logici")),
            ("AVVIO", QLabel(datetime.fromtimestamp(psutil.boot_time()).strftime("%d/%m/%Y %H:%M"))),
        ]
        self.uptime = QLabel("—")
        values.append(("UPTIME", self.uptime))
        for row, (label, value) in enumerate(values):
            caption = QLabel(label)
            caption.setObjectName("muted")
            info.addWidget(caption, row, 0)
            info.addWidget(value, row, 1)
        layout.addWidget(system)

        actions = QHBoxLayout()
        process_button = QPushButton("Processi")
        process_button.clicked.connect(self.show_processes)
        refresh_button = QPushButton("Aggiorna")
        refresh_button.clicked.connect(self.refresh)
        export_button = QPushButton("Esporta CSV")
        export_button.clicked.connect(self.export_csv)
        actions.addWidget(process_button)
        actions.addWidget(refresh_button)
        actions.addWidget(export_button)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addStretch()

    def refresh(self):
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage(os.path.abspath(os.sep))
            net = psutil.net_io_counters()
            now = time.monotonic()
            elapsed = max(0.001, now - self.last_sample)
            sent = max(0, net.bytes_sent - self.last_net.bytes_sent) / elapsed
            received = max(0, net.bytes_recv - self.last_net.bytes_recv) / elapsed
            self.last_net, self.last_sample = net, now
            self.tiles["cpu"].update_value(f"{cpu:.1f}%", f"{psutil.cpu_count() or 0} core logici", cpu)
            self.tiles["ram"].update_value(f"{ram.percent:.1f}%", f"{fmt_bytes(ram.used)} / {fmt_bytes(ram.total)}", ram.percent)
            self.tiles["disk"].update_value(f"{disk.percent:.1f}%", f"{fmt_bytes(disk.free)} disponibili", disk.percent)
            self.tiles["network"].update_value(
                f"↑ {fmt_bytes(sent)}/s  ↓ {fmt_bytes(received)}/s",
                "Traffico aggregato", min(100, (sent + received) / (1024 * 1024) * 10))
            uptime = max(0, int(time.time() - psutil.boot_time()))
            days, rem = divmod(uptime, 86400)
            hours, rem = divmod(rem, 3600)
            minutes, seconds = divmod(rem, 60)
            self.uptime.setText(f"{days}g {hours:02}h {minutes:02}m {seconds:02}s")
            self.history.append((datetime.now().isoformat(timespec="seconds"), cpu, ram.percent, disk.percent, sent, received))
            self.check_alerts(cpu, ram.percent)
        except (OSError, psutil.Error) as exc:
            self.status.setText(f"● ERRORE: {exc}")

    def export_csv(self):
        if not self.history:
            QMessageBox.information(self, "TRfree Pulse", "Non ci sono ancora campioni da esportare.")
            return
        filename = f"trfree-pulse-{datetime.now():%Y%m%d-%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Esporta telemetria", filename, "CSV (*.csv)")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["datetime", "cpu_percent", "memory_percent", "disk_percent",
                                 "network_sent_bytes_per_second", "network_received_bytes_per_second"])
                writer.writerows(self.history)
            QMessageBox.information(self, "TRfree Pulse", f"Esportati {len(self.history)} campioni.")
        except OSError as exc:
            QMessageBox.critical(self, "Esportazione CSV", str(exc))

    def check_alerts(self, cpu, memory):
        if not self.settings.get("alerts_enabled", True):
            self.status.setText("● LIVE")
            return
        now = time.monotonic()
        warning = None
        for label, value, key in (("CPU", cpu, "cpu_alert"), ("RAM", memory, "memory_alert")):
            if value >= float(self.settings.get(key, 90)) and now - self.last_alert.get(label, 0) > 60:
                self.last_alert[label] = now
                warning = f"● {label} ELEVATA · {value:.0f}%"
        self.status.setText(warning or "● LIVE")

    def show_processes(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("TRfree Pulse · Processi")
        dialog.resize(760, 500)
        layout = QVBoxLayout(dialog)
        search = QLineEdit()
        search.setPlaceholderText("Filtra per nome o PID…")
        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["PID", "Processo", "CPU %", "Memoria %"])
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(search)
        layout.addWidget(table)

        def populate():
            query = search.text().strip().lower()
            rows = []
            for proc in psutil.process_iter(["pid", "name", "memory_percent"]):
                try:
                    data = proc.info
                    name, pid = data.get("name") or "Sconosciuto", data.get("pid") or 0
                    if query and query not in name.lower() and query not in str(pid):
                        continue
                    rows.append((pid, name, proc.cpu_percent(None), data.get("memory_percent") or 0))
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue
            rows.sort(key=lambda item: item[3], reverse=True)
            table.setRowCount(min(250, len(rows)))
            for row, values in enumerate(rows[:250]):
                for col, value in enumerate(values):
                    table.setItem(row, col, QTableWidgetItem(f"{value:.1f}" if isinstance(value, float) else str(value)))

        search.textChanged.connect(populate)
        populate()
        dialog.exec()


class LauncherDialog(QDialog):
    APPS = [
        ("Finder", "Finder"), ("Safari", "Safari"), ("Terminale", "Terminal"),
        ("Preferenze di Sistema", "System Preferences"),
        ("Monitoraggio Attività", "Activity Monitor"), ("TRfree Pulse", "__pulse__")
    ]

    @classmethod
    def available_apps(cls):
        apps = list(cls.APPS)
        known = {command.lower() for _, command in apps}
        if sys.platform == "darwin":
            roots = [Path("/Applications"), Path("/System/Applications"), Path.home() / "Applications"]
            for root in roots:
                if not root.exists():
                    continue
                try:
                    candidates = sorted(root.glob("*.app")) + sorted(root.glob("*/*.app"))
                    for bundle in candidates:
                        name = bundle.stem
                        if name.lower() not in known:
                            apps.append((name, str(bundle)))
                            known.add(name.lower())
                except OSError:
                    continue
        return apps

    def __init__(self, open_pulse, parent=None):
        super().__init__(parent)
        self.open_pulse = open_pulse
        self.setWindowTitle("TRfree Launcher")
        self.setMinimumSize(420, 450)
        layout = QVBoxLayout(self)
        title = QLabel("TRfree <b>Launcher</b>")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Cerca un'applicazione…")
        layout.addWidget(self.search)
        self.items = QListWidget()
        for label, command in self.available_apps():
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, command)
            self.items.addItem(item)
        layout.addWidget(self.items)
        self.search.textChanged.connect(self.filter_items)
        self.items.itemActivated.connect(self.launch)

    def filter_items(self, text):
        for i in range(self.items.count()):
            item = self.items.item(i)
            item.setHidden(text.lower() not in item.text().lower())

    def launch(self, item):
        app = item.data(Qt.ItemDataRole.UserRole)
        if app == "__pulse__":
            self.open_pulse()
            self.accept()
            return
        try:
            if sys.platform == "darwin":
                if app.startswith("/"):
                    subprocess.Popen(["open", app])
                else:
                    subprocess.Popen(["open", "-a", app])
            else:
                subprocess.Popen([app])
            self.accept()
        except OSError as exc:
            QMessageBox.warning(self, "Launcher", f"Avvio di {app} non riuscito:\n{exc}")


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("TRfree Desktop · Impostazioni")
        self.settings = settings
        self.setMinimumWidth(390)
        layout = QVBoxLayout(self)
        title = QLabel("Impostazioni")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        form = QFormLayout()
        self.interval = QComboBox()
        for label, value in (("1 secondo", 1000), ("2 secondi", 2000), ("5 secondi", 5000), ("10 secondi", 10000)):
            self.interval.addItem(label, value)
        self.interval.setCurrentIndex(max(0, self.interval.findData(settings.get("interval_ms", 1000))))
        form.addRow("Intervallo Pulse", self.interval)
        self.alerts = QCheckBox("Avvisi per uso elevato")
        self.alerts.setChecked(settings.get("alerts_enabled", True))
        form.addRow("", self.alerts)
        self.cpu = QSpinBox()
        self.cpu.setRange(50, 100)
        self.cpu.setSuffix(" %")
        self.cpu.setValue(int(settings.get("cpu_alert", 90)))
        form.addRow("Soglia CPU", self.cpu)
        self.ram = QSpinBox()
        self.ram.setRange(50, 100)
        self.ram.setSuffix(" %")
        self.ram.setValue(int(settings.get("memory_alert", 90)))
        form.addRow("Soglia RAM", self.ram)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        cancel = QPushButton("Annulla")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Salva")
        save.clicked.connect(self.accept)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def values(self):
        return {"interval_ms": self.interval.currentData(), "alerts_enabled": self.alerts.isChecked(),
                "cpu_alert": self.cpu.value(), "memory_alert": self.ram.value()}


class DesktopWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = load_settings()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.setMinimumSize(900, 620)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnBottomHint)
        self.build()
        self.apply_theme()
        self.showMaximized()
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.update_clock)
        self.clock.start(1000)
        self.update_clock()

    def build(self):
        root = QWidget()
        root.setObjectName("desktopRoot")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("topbar")
        top = QHBoxLayout(topbar)
        top.setContentsMargins(20, 0, 18, 0)
        brand = QLabel("TRfree")
        brand.setObjectName("brand")
        self.section = QLabel("DESKTOP")
        self.section.setObjectName("muted")
        self.clock_label = QLabel()
        self.clock_label.setObjectName("muted")
        settings_button = QPushButton("⚙")
        settings_button.setObjectName("iconButton")
        settings_button.clicked.connect(self.open_settings)
        top.addWidget(brand)
        top.addSpacing(24)
        top.addWidget(self.section)
        top.addStretch()
        top.addWidget(self.clock_label)
        top.addWidget(settings_button)
        outer.addWidget(topbar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(195)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(13, 18, 13, 16)
        self.nav = {}
        for key, label in (("home", "⌂   Panoramica"), ("pulse", "◉   TRfree Pulse")):
            button = QPushButton(label)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, name=key: self.navigate(name))
            side.addWidget(button)
            self.nav[key] = button
        side.addStretch()
        launcher = QPushButton("＋   Launcher")
        launcher.clicked.connect(self.open_launcher)
        side.addWidget(launcher)
        body.addWidget(sidebar)

        self.pages = QStackedWidget()
        self.pages.addWidget(self.home_page())
        self.pulse_page = PulsePage(self.settings)
        self.pages.addWidget(self.pulse_page)
        body.addWidget(self.pages, 1)
        outer.addLayout(body, 1)

        dock_frame = QFrame()
        dock_frame.setObjectName("dock")
        dock = QHBoxLayout(dock_frame)
        dock.setContentsMargins(0, 9, 0, 12)
        dock.addStretch()
        for symbol, callback in (
            ("⌂", lambda: self.navigate("home")),
            ("◉", lambda: self.navigate("pulse")),
            ("▦", self.open_launcher),
            ("⚙", self.open_settings)
        ):
            button = QPushButton(symbol)
            button.setObjectName("dockButton")
            button.setFixedSize(52, 44)
            button.clicked.connect(callback)
            dock.addWidget(button)
        dock.addStretch()
        outer.addWidget(dock_frame)
        self.setCentralWidget(root)
        self.navigate("home")

    def home_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 28, 30, 28)
        title = QLabel("Benvenuto in TRfree Desktop")
        title.setObjectName("heroTitle")
        subtitle = QLabel("Technology without limits.")
        subtitle.setObjectName("muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(20)
        grid = QGridLayout()
        grid.setSpacing(14)
        cards = [
            ("TRfree Pulse", "CPU, RAM, disco, rete e processi.", lambda: self.navigate("pulse")),
            ("Applicazioni", "Apri le applicazioni installate sul Mac.", self.open_launcher),
            ("Impostazioni", "Configura aggiornamento e soglie.", self.open_settings),
            ("Informazioni", "Architettura e limiti della shell TRfree.", self.show_about)
        ]
        for index, (name, detail, callback) in enumerate(cards):
            card = QFrame()
            card.setObjectName("homeCard")
            box = QVBoxLayout(card)
            heading = QLabel(name)
            heading.setObjectName("cardTitle")
            description = QLabel(detail)
            description.setObjectName("muted")
            description.setWordWrap(True)
            action = QPushButton("Apri")
            action.clicked.connect(callback)
            box.addWidget(heading)
            box.addWidget(description)
            box.addStretch()
            box.addWidget(action)
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch()
        footer = QLabel("TRfree Desktop · macOS Edition · TRfree Pulse integrato")
        footer.setObjectName("muted")
        layout.addWidget(footer)
        return page

    def apply_theme(self):
        self.setStyleSheet("""
            QWidget { color: #eeeeF2; font-family: -apple-system, 'Helvetica Neue'; font-size: 13px; }
            QWidget#desktopRoot, QStackedWidget { background: #101014; }
            QFrame#topbar { background: #19191f; border-bottom: 1px solid #303038; min-height: 48px; max-height: 48px; }
            QLabel#brand { color: #ff3038; font-size: 18px; font-weight: 800; }
            QLabel#muted { color: #9999a5; }
            QFrame#sidebar { background: #15151a; border-right: 1px solid #2b2b33; }
            QPushButton { background: #292930; border: 1px solid #383841; border-radius: 8px; padding: 10px 13px; font-weight: 600; }
            QPushButton:hover { background: #383840; border-color: #555560; }
            QPushButton#navButton { text-align: left; background: transparent; border: 0; padding: 12px 10px; color: #bcbcc6; }
            QPushButton#navButton:checked { background: #302126; color: #fff; border-left: 3px solid #ff3038; }
            QPushButton#iconButton { border: 0; background: transparent; font-size: 17px; }
            QFrame#dock { background: #15151a; border-top: 1px solid #303038; }
            QPushButton#dockButton { background: #292930; border: 1px solid #41414a; border-radius: 13px; font-size: 20px; padding: 0; }
            QLabel#heroTitle { font-size: 30px; font-weight: 750; }
            QLabel#pageTitle { font-size: 25px; font-weight: 750; }
            QLabel#cardTitle { font-size: 17px; font-weight: 700; }
            QFrame#homeCard, QFrame#metricTile, QFrame#surface { background: #19191f; border: 1px solid #303038; border-radius: 12px; }
            QFrame#homeCard { min-height: 155px; }
            QLabel#metricValue { font-size: 28px; font-weight: 750; }
            QLabel#live { color: #53d6a5; font-weight: 700; }
            QLineEdit, QComboBox, QSpinBox, QListWidget, QTableWidget { background: #19191f; border: 1px solid #393941; border-radius: 6px; padding: 8px; selection-background-color: #76232d; }
            QHeaderView::section { background: #292930; padding: 8px; border: 0; }
            QCheckBox { spacing: 8px; }
        """)

    def navigate(self, key):
        self.pages.setCurrentIndex(0 if key == "home" else 1)
        for name, button in self.nav.items():
            button.setChecked(name == key)
        self.section.setText("DESKTOP" if key == "home" else "SYSTEM MONITOR")

    def update_clock(self):
        self.clock_label.setText(datetime.now().strftime("%a %d %b  ·  %H:%M:%S"))

    def open_launcher(self):
        LauncherDialog(lambda: self.navigate("pulse"), self).exec()

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.settings.update(dialog.values())
            try:
                save_settings(self.settings)
                self.pulse_page.settings = self.settings
                self.pulse_page.timer.setInterval(int(self.settings["interval_ms"]))
            except OSError as exc:
                QMessageBox.critical(self, "Impostazioni", str(exc))

    def show_about(self):
        QMessageBox.information(
            self, "TRfree Desktop",
            f"<b>TRfree Desktop {APP_VERSION}</b><br>Shell grafica sperimentale per macOS.<br><br>"
            "Aqua, Quartz, WindowServer, Finder e il window manager restano componenti di macOS. "
            "TRfree Desktop offre un workspace alternativo sopra il sistema."
        )

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.showMinimized()
        elif event.key() == Qt.Key.Key_Space and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.open_launcher()
        else:
            super().keyPressEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("TRfree")
    app.setStyle("Fusion")
    window = DesktopWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
