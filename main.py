import ctypes
import sys
import winsound
from datetime import datetime
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QThread, QTimer, Signal
import qtawesome as qta
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from config import ALERT_POPUP_SECONDS, APP_VERSION, DBConfig, SYNC_INTERVAL_MS
from database import DatabaseManager
from ui.modals import AddApplicationModal, AlertDetailModal, AlertPopup
from ui.styles import APP_STYLESHEET, DARK_STYLESHEET, LIGHT_STYLESHEET
from ui.views import AlertsView, DashboardView, SettingsView
from ui.widgets import SidebarBackground


class SirenThread(QThread):
    """Plays the configured alert sound in the background."""

    def __init__(self, sound_type: str = "Siren (Two-Tone)", volume: int = 100, parent=None) -> None:
        super().__init__(parent)
        self.sound_type = sound_type
        self.volume = max(0, min(100, int(volume)))
        self._running = True

    def _apply_volume(self) -> None:
        lvl = int((self.volume / 100.0) * 0xFFFF)
        ctypes.windll.winmm.waveOutSetVolume(0, (lvl << 16) | lvl)

    def run(self) -> None:
        self._apply_volume()
        while self._running:
            if self.sound_type == "Fast Beep":
                winsound.Beep(1200, 180)
                self.msleep(150)
            elif self.sound_type == "System Chime":
                winsound.PlaySound("SystemHand", winsound.SND_ALIAS)
                self.msleep(800)
            elif self.sound_type.lower().endswith(".wav"):
                winsound.PlaySound(self.sound_type, winsound.SND_FILENAME)
                self.msleep(500)
            else:
                winsound.Beep(950, 280)
                if not self._running:
                    break
                winsound.Beep(650, 280)

    def stop(self) -> None:
        self._running = False
        self.wait(1000)


class SyncWorker(QThread):
    """Runs MySQL sync and dashboard queries off the main UI thread."""

    data_ready = Signal(dict)

    def __init__(self, db: DatabaseManager, parent=None) -> None:
        super().__init__(parent)
        self.db = db

    def run(self) -> None:
        self.db.config = DBConfig.from_env()
        db_ok, db_msg = self.db.test_connection()
        payload = {"db_ok": db_ok, "db_msg": db_msg}
        if db_ok:
            self.db.cleanup_old_alerts()
            self.db.sync_from_fire_smoke_db()
            self.db.update_application_statuses()
            payload["kpis"] = self.db.get_kpis()
            payload["recent"] = self.db.get_alerts(limit=10)
            payload["apps"] = self.db.get_applications()
            payload["cam_count"] = self.db.get_camera_count()
            payload["cameras"] = self.db.get_all_source_cameras()
            payload["latest_active"] = self.db.get_latest_active_alert()
        self.data_ready.emit(payload)


class MainWindow(QMainWindow):
    """Main window for Alert Monitor v1.0."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_VERSION)
        self.resize(1280, 820)

        self.db = DatabaseManager()
        self.db.initialize_schema_and_seed()

        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        self.sidebar = self._build_sidebar()
        main_layout.addWidget(self.sidebar)

        # Right content area
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        # Global Top Header Controls (visible on all tabs)
        global_hdr = QWidget()
        global_hdr_layout = QHBoxLayout(global_hdr)
        global_hdr_layout.setContentsMargins(20, 10, 20, 0)
        global_hdr_layout.setSpacing(8)
        global_hdr_layout.addStretch()

        self.global_live_pill = QLabel("●  Live")
        self.global_live_pill.setStyleSheet("color: #22C55E; font-size: 13px; font-weight: 700;")
        self.global_time_lbl = QLabel(datetime.now().strftime("%d %b %Y, %I:%M %p"))
        self.global_time_lbl.setObjectName("LastSyncLabel")
        global_hdr_layout.addWidget(self.global_live_pill)
        global_hdr_layout.addSpacing(8)
        global_hdr_layout.addWidget(QLabel("|"))
        global_hdr_layout.addSpacing(8)
        global_hdr_layout.addWidget(self.global_time_lbl)
        global_hdr_layout.addSpacing(8)

        for icon_name, tip, slot in [
            ("fa5s.bell", "View Alerts", lambda: self._switch_page(1)),
            ("fa5s.expand", "Toggle Fullscreen", self._toggle_fullscreen),
            ("fa5s.sun", "Toggle Light / Dark Theme", self._toggle_theme),
        ]:
            ibtn = QPushButton()
            ibtn.setObjectName("SecondaryButton")
            ibtn.setFixedSize(36, 36)
            ibtn.setIcon(qta.icon(icon_name, color="#64748B"))
            ibtn.setIconSize(QSize(16, 16))
            ibtn.setToolTip(tip)
            ibtn.setCursor(Qt.PointingHandCursor)
            ibtn.setFocusPolicy(Qt.NoFocus)
            ibtn.clicked.connect(slot)
            global_hdr_layout.addWidget(ibtn)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(
            lambda: self.global_time_lbl.setText(datetime.now().strftime("%d %b %Y, %I:%M %p"))
        )
        self._clock_timer.start(15000)

        right_col.addWidget(global_hdr)

        self.stack = QStackedWidget()
        self.dashboard_view = DashboardView()
        self.alerts_view = AlertsView()
        self.settings_view = SettingsView()

        self.stack.addWidget(self.dashboard_view)
        self.stack.addWidget(self.alerts_view)
        self.stack.addWidget(self.settings_view)
        right_col.addWidget(self.stack)

        main_layout.addLayout(right_col, stretch=1)

        # Signals
        self.dashboard_view.view_all_requested.connect(lambda: self._switch_page(1))
        self.dashboard_view.view_alert_requested.connect(self._open_alert_modal)
        self.dashboard_view.mark_as_read_requested.connect(self._on_mark_as_read)
        self.dashboard_view.mark_all_read_requested.connect(self._on_mark_all_read)
        self.dashboard_view.toggle_app_requested.connect(self._on_toggle_application)
        self.dashboard_view.focus_app_requested.connect(self._on_focus_application)
        self.dashboard_view.add_app_requested.connect(self._on_add_application)
        self.dashboard_view.remove_app_requested.connect(self._on_remove_application)
        self.dashboard_view.fullscreen_requested.connect(self._toggle_fullscreen)
        self.dashboard_view.theme_toggle_requested.connect(self._toggle_theme)
        self.alerts_view.view_alert_requested.connect(self._open_alert_modal)
        self.alerts_view.mark_as_read_requested.connect(self._on_mark_as_read)
        self.alerts_view.filter_changed.connect(self._refresh_alerts_view)

        # Live sync timer (runs in background thread so UI never hangs)
        self._sync_worker = None
        self._last_notified_alert_id = None
        self._muted_camera_events = set()
        self._active_popup = None
        self._siren_thread = None
        self._sound_stop_timer = QTimer(self)
        self._sound_stop_timer.setSingleShot(True)
        self._sound_stop_timer.timeout.connect(self._stop_siren)

        self.sync_timer = QTimer(self)
        self.sync_timer.timeout.connect(self.refresh_all)
        self.sync_timer.start(SYNC_INTERVAL_MS)

        self._switch_page(0)
        self._set_dark_title_bar(True)
        self.refresh_all()

    def _set_dark_title_bar(self, dark: bool) -> None:
        try:
            hwnd = int(self.winId())
            dwmapi = ctypes.windll.dwmapi
            val = ctypes.c_int(1 if dark else 0)
            dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
            # DWMWA_CAPTION_COLOR (35) in 0x00BBGGRR format: #0E1320 -> 0x0020130E
            caption_color = ctypes.c_int(0x0020130E if dark else 0x00FFFFFF)
            dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color))
        except Exception:
            pass

    def _build_sidebar(self) -> QWidget:
        sidebar = SidebarBackground()
        sidebar.setFixedWidth(220)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 24, 16, 24)
        layout.setSpacing(8)

        bell = QLabel()
        bell.setAlignment(Qt.AlignCenter)
        bell.setPixmap(qta.icon("fa5s.shield-alt", color="#38BDF8").pixmap(44, 44))
        layout.addWidget(bell)

        title = QLabel("Cairo Alert Engine")
        title.setObjectName("BrandTitle")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Stay Informed, Stay Secure")
        subtitle.setObjectName("BrandSubtitle")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)

        layout.addSpacing(24)

        self.nav_buttons = []
        nav_items = [
            ("Dashboard", "fa5s.home", 0),
            ("Alerts", "fa5s.bell", 1),
            ("Settings", "fa5s.cog", 2),
        ]
        for label, icon_name, idx in nav_items:
            btn = QPushButton(f"  {label}")
            btn.setObjectName("NavButton")
            btn.setIcon(qta.icon(icon_name, color="#B9CBE8", color_on="#FFFFFF"))
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            layout.addWidget(btn)
            self.nav_buttons.append(btn)

        layout.addStretch()

        self.sidebar_status_card = QFrame()
        self.sidebar_status_card.setObjectName("PanelCard")
        ss_layout = QVBoxLayout(self.sidebar_status_card)
        ss_layout.setContentsMargins(12, 10, 12, 10)
        ss_layout.setSpacing(4)
        self.sidebar_status_title = QLabel("●  All systems normal")
        self.sidebar_status_title.setStyleSheet("color: #34D399; font-size: 12px; font-weight: 700;")
        self.sidebar_status_sub = QLabel("Monitoring cameras & DB.")
        self.sidebar_status_sub.setWordWrap(True)
        self.sidebar_status_sub.setStyleSheet("color: #94A3B8; font-size: 11px;")
        ss_layout.addWidget(self.sidebar_status_title)
        ss_layout.addWidget(self.sidebar_status_sub)
        layout.addWidget(self.sidebar_status_card)
        layout.addSpacing(8)

        self._is_dark = True
        return sidebar

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showMaximized()
        else:
            self.showFullScreen()

    def _toggle_theme(self) -> None:
        self._is_dark = not self._is_dark
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(DARK_STYLESHEET if self._is_dark else LIGHT_STYLESHEET)
        self.sidebar.set_dark(self._is_dark)
        self._set_dark_title_bar(self._is_dark)

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(68)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 10, 20, 10)
        layout.setSpacing(20)

        self.db_card = QFrame()
        self.db_card.setObjectName("DbStatusCard")
        db_layout = QVBoxLayout(self.db_card)
        db_layout.setContentsMargins(12, 6, 16, 6)
        db_layout.setSpacing(2)
        self.db_status_lbl = QLabel("●  Connected to Database")
        self.db_status_lbl.setObjectName("DbStatusTitle")
        self.db_sub_lbl = QLabel("Application: Restricted Area Detection")
        self.db_sub_lbl.setObjectName("DbStatusSub")
        db_layout.addWidget(self.db_status_lbl)
        db_layout.addWidget(self.db_sub_lbl)
        layout.addWidget(self.db_card)

        self.last_sync_lbl = QLabel("Last Sync:\n--")
        self.last_sync_lbl.setObjectName("LastSyncLabel")
        layout.addWidget(self.last_sync_lbl)

        layout.addStretch()

        app_running_lbl = QLabel("▶  Application Running")
        app_running_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #16A34A;")
        layout.addWidget(app_running_lbl)
        return bar

    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        page = self.stack.currentWidget()
        if page is not None:
            effect = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", self)
            anim.setDuration(180)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.finished.connect(lambda: page.setGraphicsEffect(None))
            anim.start()
            self._tab_anim = anim
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 1:
            self._refresh_alerts_view()

    def refresh_all(self) -> None:
        if self._sync_worker is not None and self._sync_worker.isRunning():
            return
        self._sync_worker = SyncWorker(self.db, self)
        self._sync_worker.data_ready.connect(self._on_sync_data_ready)
        self._sync_worker.start()

    def _on_sync_data_ready(self, payload: dict) -> None:
        db_ok = payload["db_ok"]
        if not db_ok:
            return

        self.dashboard_view.refresh(
            payload["kpis"],
            payload["recent"],
            payload["apps"],
            db_ok,
            payload["cam_count"],
            payload["latest_active"],
            payload.get("cameras"),
        )
        active_cnt = payload["kpis"]["active"]
        if active_cnt > 0:
            self.sidebar_status_title.setText("●  Attention needed")
            self.sidebar_status_title.setStyleSheet("color: #F87171; font-size: 12px; font-weight: 700;")
            self.sidebar_status_sub.setText(f"{active_cnt} active alert(s) require review.")
        else:
            self.sidebar_status_title.setText("●  All systems normal")
            self.sidebar_status_title.setStyleSheet("color: #34D399; font-size: 12px; font-weight: 700;")
            self.sidebar_status_sub.setText(f"{payload['cam_count']} cameras monitored, database connected.")
        self._check_new_alert_popup(payload["latest_active"], payload["apps"])
        if self.stack.currentIndex() == 1:
            self._refresh_alerts_view()

    def _check_new_alert_popup(self, latest_active, apps=None) -> None:
        if not latest_active:
            self._stop_siren()
            return
        alert_id = latest_active["id"]
        if self._last_notified_alert_id is None:
            self._last_notified_alert_id = alert_id
            return
        if alert_id > self._last_notified_alert_id:
            self._last_notified_alert_id = alert_id
            cam = latest_active.get("camera", "")
            atype = latest_active.get("alert_type", "").lower()

            # Clear mute for this camera if a different event type arrived
            self._muted_camera_events = {
                (c, t) for (c, t) in self._muted_camera_events if c != cam or t == atype
            }
            if (cam, atype) in self._muted_camera_events:
                return

            if self._active_popup is not None:
                try:
                    self._active_popup.close()
                except RuntimeError:
                    pass
                self._active_popup = None
            popup = AlertPopup(latest_active, duration_sec=ALERT_POPUP_SECONDS, parent=self)
            popup.mark_as_read_requested.connect(self._on_mark_as_read)
            popup.destroyed.connect(lambda: setattr(self, "_active_popup", None))
            # Position at bottom-right of main window
            geo = self.geometry()
            popup.move(geo.right() - popup.width() - 24, geo.bottom() - 160)
            popup.show()
            self._active_popup = popup

            sound_allowed = True
            sound_type = "Siren (Two-Tone)"
            sound_volume = 100
            if apps is not None:
                app_name = latest_active.get("application", "")
                for a in apps:
                    if a["name"] == app_name:
                        sound_allowed = bool(a.get("sound_enabled", 1))
                        sound_type = a.get("sound_type") or "Siren (Two-Tone)"
                        sound_volume = int(a.get("sound_volume", 100))
                        break
            if sound_allowed and atype != "normal":
                self._start_siren(sound_type, sound_volume)

    def _start_siren(self, sound_type: str = "Siren (Two-Tone)", volume: int = 100) -> None:
        if self._siren_thread is None or not self._siren_thread.isRunning():
            self._siren_thread = SirenThread(sound_type, volume, self)
            self._siren_thread.start()
        # Auto-stop siren after 5 minutes if not marked as read
        self._sound_stop_timer.start(5 * 60 * 1000)

    def _stop_siren(self) -> None:
        self._sound_stop_timer.stop()
        if self._siren_thread is not None and self._siren_thread.isRunning():
            self._siren_thread.stop()

    def _on_mark_as_read(self, alert: dict) -> None:
        reply = QMessageBox.question(
            self,
            "Confirm Mark as Read",
            "Are you sure you want to mark this alert as read?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self._stop_siren()
        cam = alert.get("camera", "")
        atype = alert.get("alert_type", "").lower()
        if cam and atype:
            self._muted_camera_events.add((cam, atype))
        self.db.update_alert_status(alert["id"], "Acknowledged")
        self.refresh_all()

    def _on_mark_all_read(self) -> None:
        reply = QMessageBox.question(
            self,
            "Confirm Mark All Read",
            "Are you sure you want to mark all active alerts as read?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self._stop_siren()
        self.db.mark_all_alerts_read()
        self.refresh_all()

    def _on_toggle_application(self, app_id: int, action: str) -> None:
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if action == "start":
                ok, msg = self.db.start_application(app_id)
            else:
                ok, msg = self.db.stop_application(app_id)
        finally:
            QApplication.restoreOverrideCursor()
        if not ok:
            QMessageBox.warning(self, "Application Control", msg)
        elif action == "start":
            QMessageBox.information(self, "Application Control", f"{msg}\nApplication started in background.")
        self.refresh_all()

    def _on_focus_application(self, app_id: int) -> None:
        ok, msg = self.db.focus_application(app_id)
        if not ok:
            QMessageBox.warning(self, "Application Window", msg)

    def _on_add_application(self) -> None:
        modal = AddApplicationModal(self)
        if modal.exec() != AddApplicationModal.Accepted:
            return
        name, db_name, exe_path = modal.get_values()
        ok, msg = self.db.add_application(name, db_name, exe_path)
        if ok:
            self.db.config = DBConfig.from_env()
            self.settings_view.refresh_apps()
            QMessageBox.information(self, "Add Application", msg)
            self.dashboard_view.app_status_card._last_status_sig = None
            apps = self.db.get_applications()
            kpis = self.db.get_kpis()
            cam_count = self.db.get_camera_count()
            self.dashboard_view.app_status_card.update_status(apps, True, cam_count, kpis["active"])
            self.refresh_all()
        else:
            QMessageBox.warning(self, "Add Application", msg)

    def _on_remove_application(self, app_id: int, app_name: str) -> None:
        reply = QMessageBox.question(
            self,
            "Confirm Remove Application",
            f"Are you sure you want to remove '{app_name}' from the application and database?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        ok, msg = self.db.remove_application(app_id, app_name)
        if ok:
            self.db.config = DBConfig.from_env()
            self.settings_view.refresh_apps()
            self.dashboard_view.app_status_card._last_status_sig = None
            apps = self.db.get_applications()
            kpis = self.db.get_kpis()
            cam_count = self.db.get_camera_count()
            self.dashboard_view.app_status_card.update_status(apps, True, cam_count, kpis["active"])
            QMessageBox.information(self, "Remove Application", msg)
            self.refresh_all()
        else:
            QMessageBox.warning(self, "Remove Application", msg)

    def closeEvent(self, event) -> None:
        self._stop_siren()
        if self._sync_worker is not None and self._sync_worker.isRunning():
            self._sync_worker.wait(2000)
        super().closeEvent(event)

    def _refresh_alerts_view(self) -> None:
        date_filter = (
            self.alerts_view._selected_date.toString("yyyy-MM-dd")
            if self.alerts_view._selected_date is not None
            else None
        )
        alerts = self.db.get_alerts(
            status_filter=self.alerts_view.status_combo.currentText(),
            type_filter=self.alerts_view.type_combo.currentText(),
            search_text=self.alerts_view.search_input.text().strip(),
            date_filter=date_filter,
        )
        analytics = self.db.get_alert_analytics()
        self.alerts_view.refresh(alerts, analytics)

    def _open_alert_modal(self, alert: dict) -> None:
        modal = AlertDetailModal(alert, self)
        modal.status_changed.connect(self._on_status_changed)
        modal.exec()

    def _on_status_changed(self, alert_id: int, new_status: str) -> None:
        self.db.update_alert_status(alert_id, new_status)
        self.refresh_all()


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    window = MainWindow()
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
