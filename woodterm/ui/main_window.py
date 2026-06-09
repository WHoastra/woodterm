"""Main application window: tabbed sessions, menu bar, theme."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QWidget,
)

CONFIG_DIR = Path.home() / "woodterm_configs"

from .. import __app_name__, __author__, __version__
from .help_dialog import open_howto
from .session_tab import SessionTab

_MIN_FONT = 7
_MAX_FONT = 28


class MainWindow(QMainWindow):
    """The Wood Term main window."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(__app_name__)
        self.resize(1100, 760)
        self._font_size = 10

        icon_path = Path(__file__).resolve().parents[2] / "assets" / "woodterm_icon.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.setCentralWidget(self.tabs)

        # "+" button in the tab bar corner to add a new session.
        add_btn = QPushButton("+")
        add_btn.setFixedSize(28, 24)
        add_btn.setToolTip("New session")
        add_btn.clicked.connect(self.new_session)
        self.tabs.setCornerWidget(add_btn, Qt.Corner.TopRightCorner)

        self._build_menus()
        self.new_session()  # start with one session

    # --- menus ------------------------------------------------------------
    def _build_menus(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&File")
        new_act = QAction("&New Session", self)
        new_act.setShortcut(QKeySequence.StandardKey.New)
        new_act.triggered.connect(self.new_session)
        file_menu.addAction(new_act)

        close_act = QAction("&Close Session", self)
        close_act.setShortcut(QKeySequence("Ctrl+W"))
        close_act.triggered.connect(lambda: self._close_tab(self.tabs.currentIndex()))
        file_menu.addAction(close_act)

        file_menu.addSeparator()
        save_sess = QAction("&Save Session Config…", self)
        save_sess.setShortcut(QKeySequence.StandardKey.Save)
        save_sess.triggered.connect(self._save_session_config)
        file_menu.addAction(save_sess)
        load_sess = QAction("&Open Session Config…", self)
        load_sess.setShortcut(QKeySequence.StandardKey.Open)
        load_sess.triggered.connect(self._load_session_config)
        file_menu.addAction(load_sess)

        file_menu.addSeparator()
        save_ws = QAction("Save &Workspace (All Tabs)…", self)
        save_ws.triggered.connect(self._save_workspace)
        file_menu.addAction(save_ws)
        load_ws = QAction("Open Workspac&e…", self)
        load_ws.triggered.connect(self._load_workspace)
        file_menu.addAction(load_ws)

        file_menu.addSeparator()
        exit_act = QAction("E&xit", self)
        exit_act.setShortcut(QKeySequence("Ctrl+Q"))
        exit_act.triggered.connect(self.close)
        file_menu.addAction(exit_act)

        view_menu = menubar.addMenu("&View")
        font_menu = view_menu.addMenu("Font Size")
        inc = QAction("Increase", self)
        inc.setShortcut(QKeySequence.StandardKey.ZoomIn)
        inc.triggered.connect(lambda: self._adjust_font(1))
        font_menu.addAction(inc)
        dec = QAction("Decrease", self)
        dec.setShortcut(QKeySequence.StandardKey.ZoomOut)
        dec.triggered.connect(lambda: self._adjust_font(-1))
        font_menu.addAction(dec)
        reset = QAction("Reset", self)
        reset.triggered.connect(self._reset_font)
        font_menu.addAction(reset)

        theme_menu = view_menu.addMenu("Theme")
        dark_act = QAction("Dark (default)", self)
        dark_act.setCheckable(True)
        dark_act.setChecked(True)
        theme_menu.addAction(dark_act)

        help_menu = menubar.addMenu("&Help")
        howto_act = QAction("&How To / User Guide", self)
        howto_act.setShortcut(QKeySequence.StandardKey.HelpContents)
        howto_act.triggered.connect(self._show_howto)
        help_menu.addAction(howto_act)
        help_menu.addSeparator()
        about_act = QAction("&About", self)
        about_act.triggered.connect(self._about)
        help_menu.addAction(about_act)

    # --- session/tab management ------------------------------------------
    def new_session(self) -> SessionTab:
        session = SessionTab()
        session.data_view.set_font_point_size(self._font_size)
        index = self.tabs.addTab(session, "New Session")
        session.title_changed.connect(
            lambda summary, s=session: self._on_title_changed(s, summary)
        )
        self.tabs.setCurrentIndex(index)
        return session

    def _on_title_changed(self, session: SessionTab, summary: str) -> None:
        idx = self.tabs.indexOf(session)
        if idx >= 0:
            self.tabs.setTabText(idx, summary)

    def _close_tab(self, index: int) -> None:
        if index < 0:
            return
        widget = self.tabs.widget(index)
        if isinstance(widget, SessionTab):
            widget.shutdown()
        self.tabs.removeTab(index)
        widget.deleteLater()
        if self.tabs.count() == 0:
            self.new_session()  # always keep at least one session

    # --- view actions -----------------------------------------------------
    def _adjust_font(self, delta: int) -> None:
        self._font_size = max(_MIN_FONT, min(_MAX_FONT, self._font_size + delta))
        self._apply_font()

    def _reset_font(self) -> None:
        self._font_size = 10
        self._apply_font()

    def _apply_font(self) -> None:
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, SessionTab):
                widget.data_view.set_font_point_size(self._font_size)

    # --- save / load configs ---------------------------------------------
    def _config_dir(self) -> Path:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        return CONFIG_DIR

    def _save_session_config(self) -> None:
        sess = self.tabs.currentWidget()
        if not isinstance(sess, SessionTab):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save session config",
            str(self._config_dir() / "session.json"),
            "Wood Term config (*.json);;All files (*)",
        )
        if not path:
            return
        try:
            Path(path).write_text(json.dumps(sess.to_config(), indent=2), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "Save failed", str(exc))

    def _load_session_config(self) -> None:
        data = self._read_config("Open session config")
        if data is None:
            return
        if data.get("type") == "woodterm.workspace":
            self._apply_workspace(data)
        else:
            self._open_session_from_config(data)

    def _save_workspace(self) -> None:
        sessions = [
            self.tabs.widget(i).to_config()
            for i in range(self.tabs.count())
            if isinstance(self.tabs.widget(i), SessionTab)
        ]
        data = {"type": "woodterm.workspace", "version": 1, "sessions": sessions}
        path, _ = QFileDialog.getSaveFileName(
            self, "Save workspace",
            str(self._config_dir() / "workspace.json"),
            "Wood Term config (*.json);;All files (*)",
        )
        if not path:
            return
        try:
            Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "Save failed", str(exc))

    def _load_workspace(self) -> None:
        data = self._read_config("Open workspace")
        if data is None:
            return
        if data.get("type") == "woodterm.session":
            self._open_session_from_config(data)
        else:
            self._apply_workspace(data)

    def _read_config(self, title: str) -> Optional[dict]:
        path, _ = QFileDialog.getOpenFileName(
            self, title, str(self._config_dir()),
            "Wood Term config (*.json);;All files (*)",
        )
        if not path:
            return None
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Load failed", str(exc))
            return None

    def _apply_workspace(self, data: dict) -> None:
        sessions = data.get("sessions", [])
        if not sessions:
            QMessageBox.information(self, "Workspace", "No sessions found in file.")
            return
        for cfg in sessions:
            self._open_session_from_config(cfg)

    def _open_session_from_config(self, cfg: dict) -> SessionTab:
        sess = self.new_session()
        sess.apply_config(cfg)
        self._title_from_config(sess)
        return sess

    def _title_from_config(self, sess: SessionTab) -> None:
        idx = self.tabs.indexOf(sess)
        if idx < 0:
            return
        try:
            # Build (not open) a connection just to derive the summary label.
            title = sess.connection_panel.build_connection().config_summary()
            self.tabs.setTabText(idx, title)
        except Exception:  # noqa: BLE001 - keep default title if config incomplete
            pass

    # --- help -------------------------------------------------------------
    def _show_howto(self) -> None:
        # Generate the standalone HTML guide and open it in the default browser.
        open_howto(self)

    def _about(self) -> None:
        QMessageBox.about(
            self,
            f"About {__app_name__}",
            f"<h3>{__app_name__}</h3>"
            f"<p>Version {__version__}</p>"
            f"<p>Serial + network terminal for offshore survey device testing.</p>"
            f"<p>Serial · TCP client/server · UDP (unicast/multicast/broadcast)</p>"
            f"<p><b>Bridge serial data to the network</b> — repeat any serial "
            f"(or other) input out over UDP (unicast / broadcast / multicast).</p>"
            f"<p><b>Replay previously recorded data</b> — play back saved protocol "
            f"files to simulate a device for testing.</p>"
            f"<p>{__author__}</p>",
        )

    # --- shutdown ---------------------------------------------------------
    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, SessionTab):
                widget.shutdown()
        super().closeEvent(event)
