import base64
import ctypes
from datetime import datetime
import os
import threading
import winsound
from PySide6.QtCore import QDate, QSize, Qt, Signal
from PySide6.QtGui import QPixmap, QTextDocument
import qtawesome as qta
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCalendarWidget,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from config import APP_VERSION, DBConfig, SYNC_INTERVAL_MS
from database import DatabaseManager
from ui.modals import ImagePreviewModal
from ui.widgets import ApplicationStatusCard, BarChartWidget, KPICard, LiveAlertCard, make_pill_label


_THUMBNAIL_CACHE = {}


def _get_thumbnail(snap_path: str) -> QPixmap:
    """Return a cached 72x42 thumbnail QPixmap for snap_path."""
    if not snap_path:
        return QPixmap()
    if snap_path in _THUMBNAIL_CACHE:
        return _THUMBNAIL_CACHE[snap_path]
    pixmap = QPixmap(snap_path)
    if not pixmap.isNull():
        pixmap = pixmap.scaled(72, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    if len(_THUMBNAIL_CACHE) > 200:
        _THUMBNAIL_CACHE.clear()
    _THUMBNAIL_CACHE[snap_path] = pixmap
    return pixmap


def populate_alerts_table(table: QTableWidget, alerts: list, on_view_clicked, on_mark_read=None) -> None:
    """Populate an alerts QTableWidget with consistent styling and View buttons."""
    table.setRowCount(0)
    for idx, alert in enumerate(alerts, start=1):
        row = table.rowCount()
        table.insertRow(row)
        table.setRowHeight(row, 50)

        num_item = QTableWidgetItem(str(idx))
        num_item.setTextAlignment(Qt.AlignCenter)
        table.setItem(row, 0, num_item)

        ts_str = alert["timestamp"].strftime("%d-%m-%Y %I:%M:%S %p")
        table.setItem(row, 1, QTableWidgetItem(ts_str))
        table.setItem(row, 2, QTableWidgetItem(alert["application"]))
        table.setCellWidget(row, 3, make_pill_label(alert["alert_type"]))
        table.setItem(row, 4, QTableWidgetItem(alert["details"]))

        img_lbl = QLabel()
        img_lbl.setAlignment(Qt.AlignCenter)
        snap_path = alert.get("snapshot_path") or ""
        pixmap = _get_thumbnail(snap_path)
        if not pixmap.isNull():
            img_lbl.setPixmap(pixmap)
            img_lbl.setCursor(Qt.PointingHandCursor)

            def _open_preview(_ev, p=snap_path, t=alert["details"], a=alert):
                modal = ImagePreviewModal(p, t, alert=a, parent=table)
                if on_mark_read is not None:
                    modal.mark_as_read_requested.connect(on_mark_read)
                modal.exec()

            img_lbl.mousePressEvent = _open_preview
        else:
            img_lbl.setText("—")
        table.setCellWidget(row, 5, img_lbl)

        table.setCellWidget(row, 6, make_pill_label(alert["status"]))

        view_btn = QPushButton("View")
        view_btn.setObjectName("PrimaryButton")
        view_btn.setCursor(Qt.PointingHandCursor)
        view_btn.setFixedHeight(28)
        view_btn.clicked.connect(lambda _=False, a=alert: on_view_clicked(a))

        btn_wrap = QWidget()
        btn_layout = QHBoxLayout(btn_wrap)
        btn_layout.setContentsMargins(4, 4, 4, 4)
        btn_layout.setSpacing(6)
        btn_layout.addWidget(view_btn)
        if alert.get("status") == "Active" and on_mark_read is not None:
            read_btn = QPushButton("Mark Read")
            read_btn.setObjectName("SecondaryButton")
            read_btn.setStyleSheet("padding: 2px 8px;")
            read_btn.setCursor(Qt.PointingHandCursor)
            read_btn.setFixedHeight(28)
            read_btn.clicked.connect(lambda _=False, a=alert: on_mark_read(a))
            btn_layout.addWidget(read_btn)
        table.setCellWidget(row, 7, btn_wrap)


def build_alerts_table() -> QTableWidget:
    table = QTableWidget(0, 8)
    table.setHorizontalHeaderLabels(
        ["#", "Time", "Application", "Alert Type", "Details", "Image", "Status", "Action"]
    )
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setFocusPolicy(Qt.NoFocus)

    header = table.horizontalHeader()
    header.setSectionResizeMode(0, QHeaderView.Fixed)
    table.setColumnWidth(0, 42)
    header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
    header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
    header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
    header.setSectionResizeMode(4, QHeaderView.Stretch)
    header.setSectionResizeMode(5, QHeaderView.Fixed)
    table.setColumnWidth(5, 84)
    header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
    header.setSectionResizeMode(7, QHeaderView.Fixed)
    table.setColumnWidth(7, 190)
    return table


class DashboardView(QWidget):
    """Main dashboard matching Alert Monitor Security Dashboard.png."""

    view_all_requested = Signal()
    view_alert_requested = Signal(dict)
    mark_as_read_requested = Signal(dict)
    mark_all_read_requested = Signal()
    toggle_app_requested = Signal(int, str)
    focus_app_requested = Signal(int)
    add_app_requested = Signal()
    remove_app_requested = Signal(int, str)
    fullscreen_requested = Signal()
    theme_toggle_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 20)
        layout.setSpacing(14)

        # Top Header Bar
        top_hdr = QHBoxLayout()
        hdr_left = QVBoxLayout()
        hdr_left.setSpacing(2)
        h_title = QLabel("Alert Engine - Dashboard")
        h_title.setObjectName("SectionTitle")
        h_title.setStyleSheet("font-size: 20px; font-weight: 700;")
        h_sub = QLabel("Real-time monitoring and alert management")
        h_sub.setStyleSheet("font-size: 12px; color: #94A3B8;")
        hdr_left.addWidget(h_title)
        hdr_left.addWidget(h_sub)
        top_hdr.addLayout(hdr_left)
        top_hdr.addStretch()
        layout.addLayout(top_hdr)

        # KPI Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.active_card = KPICard("Active Alerts", "#FEE2E2", "#ED1453", "fa5s.bell", "active", "Requires immediate review")
        self.total_card = KPICard("Total Alerts", "#DBEAFE", "#176BFF", "fa5s.video", "total", "Recorded across cameras")
        self.resolved_card = KPICard("Resolved", "#DCFCE7", "#00B879", "fa5s.check", "resolved", "Verified & closed")
        self.pending_card = KPICard("Pending", "#EDE9FE", "#813BFA", "fa5s.hourglass-half", "pending", "Queued for inspection")
        for card in (self.active_card, self.total_card, self.resolved_card, self.pending_card):
            kpi_row.addWidget(card)
        layout.addLayout(kpi_row)

        # Middle Row: Live Alert Notification (Left) + Application Status (Right)
        mid_row = QHBoxLayout()
        mid_row.setSpacing(16)

        self.live_alert_card = LiveAlertCard()
        self.live_alert_card.setMinimumHeight(290)
        self.app_status_card = ApplicationStatusCard()
        self.app_status_card.toggle_app_requested.connect(self.toggle_app_requested.emit)
        self.app_status_card.focus_app_requested.connect(self.focus_app_requested.emit)
        self.app_status_card.add_app_requested.connect(self.add_app_requested.emit)
        self.app_status_card.remove_app_requested.connect(self.remove_app_requested.emit)

        mid_row.addWidget(self.live_alert_card, stretch=6)
        mid_row.addWidget(self.app_status_card, stretch=4)
        layout.addLayout(mid_row, stretch=3)

        # Bottom: Recent Alerts Panel
        alerts_panel = QFrame()
        alerts_panel.setObjectName("PanelCard")
        ap_layout = QVBoxLayout(alerts_panel)
        ap_layout.setContentsMargins(18, 14, 18, 14)
        ap_layout.setSpacing(10)

        ap_header = QHBoxLayout()
        ap_title = QLabel("Recent Alerts")
        ap_title.setObjectName("SectionTitle")
        self.recent_app_filter = QComboBox()
        self.recent_app_filter.addItems([
            "All Applications",
            "Fire & Smoke Detection",
            "Camera Tampering",
            "Restricted Area Detection",
        ])
        self.recent_app_filter.currentTextChanged.connect(self._on_recent_filter_changed)
        mark_all_btn = QPushButton("✓  Mark All Read")
        mark_all_btn.setObjectName("SecondaryButton")
        mark_all_btn.setCursor(Qt.PointingHandCursor)
        mark_all_btn.clicked.connect(self.mark_all_read_requested.emit)
        view_all_btn = QPushButton("View All →")
        view_all_btn.setObjectName("PrimaryButton")
        view_all_btn.setCursor(Qt.PointingHandCursor)
        view_all_btn.clicked.connect(self.view_all_requested.emit)
        ap_header.addWidget(ap_title)
        ap_header.addSpacing(12)
        ap_header.addWidget(self.recent_app_filter)
        ap_header.addStretch()
        ap_header.addWidget(view_all_btn)
        ap_header.addWidget(mark_all_btn)
        ap_layout.addLayout(ap_header)

        self.recent_table = build_alerts_table()
        self.recent_table.setMinimumHeight(200)
        ap_layout.addWidget(self.recent_table)

        # Bottom Row: Recent Alerts (Left) + Camera Status & Logs (Right)
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(16)
        bottom_row.addWidget(alerts_panel, stretch=6)

        cam_logs_panel = QFrame()
        cam_logs_panel.setObjectName("PanelCard")
        cl_layout = QVBoxLayout(cam_logs_panel)
        cl_layout.setContentsMargins(16, 14, 16, 14)
        cl_layout.setSpacing(10)

        cl_hdr = QHBoxLayout()
        cl_icon = QLabel()
        cl_icon.setPixmap(qta.icon("fa5s.video", color="#38BDF8").pixmap(18, 18))
        cl_title = QLabel("Camera Status & Logs")
        cl_title.setObjectName("SectionTitle")
        cl_live = QLabel("Live")
        cl_live.setStyleSheet(
            "background-color: #064E3B; color: #34D399; border: 1px solid #059669; "
            "border-radius: 9px; padding: 2px 10px; font-size: 11px; font-weight: 700;"
        )
        cl_hdr.addWidget(cl_icon)
        cl_hdr.addSpacing(6)
        cl_hdr.addWidget(cl_title)
        cl_hdr.addStretch()
        cl_hdr.addWidget(cl_live)
        cl_layout.addLayout(cl_hdr)

        # 3 mini KPI boxes: Online, Offline, Total
        cam_kpi_row = QHBoxLayout()
        cam_kpi_row.setSpacing(10)
        self.cam_online_val = self._make_mini_kpi(cam_kpi_row, "Online", "#34D399")
        self.cam_offline_val = self._make_mini_kpi(cam_kpi_row, "Offline", "#F87171")
        self.cam_total_val = self._make_mini_kpi(cam_kpi_row, "Total", "#60A5FA")
        cl_layout.addLayout(cam_kpi_row)

        ch_hdr = QHBoxLayout()
        ch_lbl = QLabel("Camera health")
        ch_lbl.setStyleSheet("font-size: 13px; font-weight: 700;")
        self.cam_sync_lbl = QLabel("Last sync: --")
        self.cam_sync_lbl.setStyleSheet("font-size: 11px; color: #94A3B8;")
        ch_hdr.addWidget(ch_lbl)
        ch_hdr.addStretch()
        ch_hdr.addWidget(self.cam_sync_lbl)
        cl_layout.addLayout(ch_hdr)

        self.cam_health_layout = QVBoxLayout()
        self.cam_health_layout.setSpacing(6)
        cl_layout.addLayout(self.cam_health_layout)

        act_lbl = QLabel("Activity log")
        act_lbl.setStyleSheet("font-size: 13px; font-weight: 700; border-top: 1px solid #1E293B; padding-top: 6px;")
        cl_layout.addWidget(act_lbl)

        self.logs_box = QLabel("Waiting for sync logs...")
        self.logs_box.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.logs_box.setWordWrap(True)
        self.logs_box.setStyleSheet("font-size: 11px; color: #94A3B8;")
        cl_layout.addWidget(self.logs_box, stretch=1)

        bottom_row.addWidget(cam_logs_panel, stretch=4)
        layout.addLayout(bottom_row, stretch=2)

        self._last_recent_sig = None
        self._last_recent_alerts = []
        self._last_app_names = []

    def _make_mini_kpi(self, parent_layout: QHBoxLayout, title: str, color: str) -> QLabel:
        box = QFrame()
        box.setObjectName("MiniKPIBox")
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 8, 12, 8)
        v.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setObjectName("MiniKPITitle")
        val_lbl = QLabel("0")
        val_lbl.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {color}; background: transparent; border: none;")
        v.addWidget(t_lbl)
        v.addWidget(val_lbl)
        parent_layout.addWidget(box, 1)
        return val_lbl

    def _on_recent_filter_changed(self) -> None:
        self._last_recent_sig = None
        self._render_recent_table()

    def _render_recent_table(self) -> None:
        selected = self.recent_app_filter.currentText()
        filtered = (
            self._last_recent_alerts
            if selected == "All Applications"
            else [a for a in self._last_recent_alerts if a.get("application") == selected]
        )
        recent_sig = (selected, [(a["id"], a["status"]) for a in filtered])
        if recent_sig != self._last_recent_sig:
            self._last_recent_sig = recent_sig
            populate_alerts_table(
                self.recent_table,
                filtered,
                self.view_alert_requested.emit,
                self.mark_as_read_requested.emit,
            )

    def refresh(self, kpis: dict, recent_alerts: list, apps: list, db_ok: bool, cam_count: int, latest_active, cameras: list = None) -> None:
        self.active_card.set_value(kpis["active"])
        self.total_card.set_value(kpis["total"])
        self.resolved_card.set_value(kpis["resolved"])
        self.pending_card.set_value(kpis["pending"])

        app_names = [a["name"] for a in apps]
        if app_names != self._last_app_names:
            self._last_app_names = app_names
            cur_sel = self.recent_app_filter.currentText()
            self.recent_app_filter.blockSignals(True)
            self.recent_app_filter.clear()
            self.recent_app_filter.addItems(["All Applications"] + app_names)
            idx = self.recent_app_filter.findText(cur_sel)
            self.recent_app_filter.setCurrentIndex(idx if idx >= 0 else 0)
            self.recent_app_filter.blockSignals(False)

        self._last_recent_alerts = recent_alerts
        self._render_recent_table()
        self.app_status_card.update_status(apps, db_ok, cam_count, kpis["active"])
        self.live_alert_card.set_alert(latest_active)

        if cameras is not None:
            online_cnt = sum(1 for c in cameras if c.get("is_active"))
            offline_cnt = len(cameras) - online_cnt
            self.cam_online_val.setText(str(online_cnt))
            self.cam_offline_val.setText(str(offline_cnt))
            self.cam_total_val.setText(str(len(cameras)))

            while self.cam_health_layout.count():
                item = self.cam_health_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

            for c in cameras[:3]:
                row_w = QWidget()
                rh = QHBoxLayout(row_w)
                rh.setContentsMargins(0, 2, 0, 2)
                rh.setSpacing(10)
                c_icon = QLabel()
                c_icon.setFixedSize(28, 28)
                c_icon.setAlignment(Qt.AlignCenter)
                c_icon.setStyleSheet("background-color: #172554; border: 1px solid #1D4ED8; border-radius: 7px;")
                c_icon.setPixmap(qta.icon("fa5s.video", color="#60A5FA").pixmap(14, 14))
                c_name = QLabel(c["name"])
                c_name.setObjectName("AppStatusName")
                is_on = bool(c.get("is_active"))
                pill = QLabel("Online" if is_on else "Offline")
                pill.setStyleSheet(
                    "background-color: #064E3B; color: #34D399; border-radius: 9px; padding: 2px 10px; font-size: 11px; font-weight: 700;"
                    if is_on
                    else "background-color: #7F1D1D; color: #FCA5A5; border-radius: 9px; padding: 2px 10px; font-size: 11px; font-weight: 700;"
                )
                rh.addWidget(c_icon)
                rh.addWidget(c_name)
                rh.addStretch()
                rh.addWidget(pill)
                self.cam_health_layout.addWidget(row_w)

        now_t = datetime.now().strftime("%I:%M:%S %p")
        self.cam_sync_lbl.setText(f"Last sync: {now_t}")
        self.logs_box.setText(
            f"● Database connected  ({now_t} · Sync completed)\n"
            f"● {cam_count} active camera(s) monitored · {len(recent_alerts)} recent alert(s)"
        )


class AlertsView(QWidget):
    """Full searchable and filterable alert history view."""

    filter_changed = Signal()
    view_alert_requested = Signal(dict)
    mark_as_read_requested = Signal(dict)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 20)
        layout.setSpacing(12)

        header = QLabel("All Alerts")
        header.setObjectName("SectionTitle")
        layout.addWidget(header)

        filter_bar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search details, application, or camera...")
        self.search_input.textChanged.connect(lambda _: self.filter_changed.emit())

        self.status_combo = QComboBox()
        self.status_combo.addItems(["All", "Active", "Acknowledged", "Resolved"])
        self.status_combo.currentTextChanged.connect(lambda _: self.filter_changed.emit())

        self.type_combo = QComboBox()
        self.type_combo.addItems(["All", "Fire", "Smoke", "Intrusion", "Fence Breach", "High Crowd", "Normal"])
        self.type_combo.currentTextChanged.connect(lambda _: self.filter_changed.emit())

        self._selected_date = None
        self.date_btn = QPushButton("📅")
        self.date_btn.setObjectName("SecondaryButton")
        self.date_btn.setToolTip("Filter by Date")
        self.date_btn.setCursor(Qt.PointingHandCursor)
        self.date_btn.setFixedHeight(34)
        self.date_btn.clicked.connect(self._open_calendar_popup)

        filter_bar.addWidget(self.search_input, stretch=2)
        filter_bar.addWidget(self.date_btn)
        filter_bar.addWidget(QLabel("Status:"))
        filter_bar.addWidget(self.status_combo, stretch=1)
        filter_bar.addWidget(QLabel("Type:"))
        filter_bar.addWidget(self.type_combo, stretch=1)
        layout.addLayout(filter_bar)

        panel = QFrame()
        panel.setObjectName("PanelCard")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(12, 12, 12, 12)
        self.table = build_alerts_table()
        panel_layout.addWidget(self.table)
        layout.addWidget(panel, stretch=3)

        # Analytics / Trends Panel
        charts_panel = QFrame()
        charts_panel.setObjectName("PanelCard")
        charts_layout = QHBoxLayout(charts_panel)
        charts_layout.setContentsMargins(14, 10, 14, 10)
        charts_layout.setSpacing(20)
        self.camera_chart = BarChartWidget("Alerts by Camera", "#3B82F6")
        self.type_chart = BarChartWidget("Alerts by Type", "#EF4444")
        charts_layout.addWidget(self.camera_chart)
        charts_layout.addWidget(self.type_chart)
        layout.addWidget(charts_panel, stretch=1)

    def _open_calendar_popup(self) -> None:
        dlg = QDialog(self, Qt.Popup)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(6, 6, 6, 6)
        cal = QCalendarWidget()
        if self._selected_date:
            cal.setSelectedDate(self._selected_date)

        def _pick(qdate: QDate):
            self._selected_date = qdate
            self.date_btn.setText(f"📅 {qdate.toString('dd-MM-yyyy')}")
            dlg.accept()
            self.filter_changed.emit()

        def _clear():
            self._selected_date = None
            self.date_btn.setText("📅")
            dlg.accept()
            self.filter_changed.emit()

        cal.clicked.connect(_pick)
        clear_btn = QPushButton("Clear Date")
        clear_btn.setObjectName("SecondaryButton")
        clear_btn.clicked.connect(_clear)
        v.addWidget(cal)
        v.addWidget(clear_btn)
        dlg.move(self.date_btn.mapToGlobal(self.date_btn.rect().bottomLeft()))
        dlg.exec()

    def refresh(self, alerts: list, analytics: dict = None) -> None:
        populate_alerts_table(
            self.table,
            alerts,
            self.view_alert_requested.emit,
            self.mark_as_read_requested.emit,
        )
        if analytics:
            self.camera_chart.set_data(analytics.get("by_camera", []))
            self.type_chart.set_data(analytics.get("by_type", []))


class SettingsView(QWidget):
    """Database, detection thresholds, and connected cameras settings view."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 20)
        layout.setSpacing(14)

        # Top Header Bar
        top_hdr = QHBoxLayout()
        hdr_left = QVBoxLayout()
        hdr_left.setSpacing(2)
        h_title = QLabel("Alert Monitor Dashboard")
        h_title.setObjectName("SectionTitle")
        h_title.setStyleSheet("font-size: 20px; font-weight: 700;")
        h_sub = QLabel("Real-time monitoring and alert management")
        h_sub.setStyleSheet("font-size: 12px; color: #94A3B8;")
        hdr_left.addWidget(h_title)
        hdr_left.addWidget(h_sub)
        top_hdr.addLayout(hdr_left)
        top_hdr.addStretch()

        self.live_pill = QLabel("●  Live")
        hdr_row = QHBoxLayout()
        hdr_icon = QLabel()
        hdr_icon.setFixedSize(38, 38)
        hdr_icon.setAlignment(Qt.AlignCenter)
        hdr_icon.setStyleSheet("background-color: #1D4ED8; border-radius: 19px;")
        hdr_icon.setPixmap(qta.icon("fa5s.cog", color="white").pixmap(18, 18))
        hdr_txt = QVBoxLayout()
        hdr_txt.setSpacing(2)
        title = QLabel("Settings")
        title.setObjectName("SectionTitle")
        sub = QLabel("Configure your application preferences and monitoring options")
        sub.setStyleSheet("font-size: 12px; color: #94A3B8;")
        hdr_txt.addWidget(title)
        hdr_txt.addWidget(sub)
        hdr_row.addWidget(hdr_icon)
        hdr_row.addSpacing(10)
        hdr_row.addLayout(hdr_txt)
        hdr_row.addStretch()
        layout.addLayout(hdr_row)

        top_row = QHBoxLayout()
        top_row.setSpacing(16)

        # Left Card: Database & Sync
        db_card = QFrame()
        db_card.setObjectName("PanelCard")
        db_layout = QVBoxLayout(db_card)
        db_layout.setContentsMargins(18, 16, 18, 16)
        db_layout.setSpacing(12)

        db_hdr = QHBoxLayout()
        db_title = QLabel("🗄  Database & Sync")
        db_title.setObjectName("SectionTitle")
        db_pill = QLabel("● Connected")
        db_pill.setStyleSheet(
            "background-color: #DCFCE7; color: #065F46; border-radius: 10px; "
            "padding: 3px 10px; font-size: 11px; font-weight: 700;"
        )
        db_hdr.addWidget(db_title)
        db_hdr.addStretch()
        db_hdr.addWidget(db_pill)
        db_layout.addLayout(db_hdr)

        cfg = DBConfig()
        db_layout.addWidget(QLabel("Database Connection URI"))
        uri_input = QLineEdit(f"mysql://{cfg.user}@{cfg.host}:{cfg.port}/{cfg.database}")
        uri_input.setReadOnly(True)
        db_layout.addWidget(uri_input)

        row_2 = QHBoxLayout()
        col_sync = QVBoxLayout()
        col_sync.addWidget(QLabel("Sync Interval"))
        sync_combo = QComboBox()
        sync_combo.addItems([f"Every {int(SYNC_INTERVAL_MS / 1000)} seconds", "Every 10 seconds", "Every 30 seconds"])
        col_sync.addWidget(sync_combo)

        col_prof = QVBoxLayout()
        col_prof.addWidget(QLabel("Active Application Profile"))
        self.prof_combo = QComboBox()
        app_names = [a["name"] for a in DatabaseManager().get_applications()]
        self.prof_combo.addItems(app_names + ["All Modules"])
        col_prof.addWidget(self.prof_combo)

        row_2.addLayout(col_sync)
        row_2.addLayout(col_prof)
        db_layout.addLayout(row_2)

        db = DatabaseManager()
        tg_id, tg_chat = db.get_telegram_config()
        tg_row = QHBoxLayout()
        tg_col1 = QVBoxLayout()
        tg_col1.addWidget(QLabel("Telegram ID"))
        self.tg_id_input = QLineEdit(tg_id)
        self.tg_id_input.setPlaceholderText("Enter Telegram Bot Token / ID")
        self.tg_id_input.addAction(qta.icon("fa5s.paper-plane", color="#38BDF8"), QLineEdit.LeadingPosition)
        tg_col1.addWidget(self.tg_id_input)

        tg_col2 = QVBoxLayout()
        tg_col2.addWidget(QLabel("Telegram Chat ID"))
        self.tg_chat_input = QLineEdit(tg_chat)
        self.tg_chat_input.setPlaceholderText("Enter Chat ID")
        self.tg_chat_input.addAction(qta.icon("fa5s.comment-dots", color="#38BDF8"), QLineEdit.LeadingPosition)
        tg_col2.addWidget(self.tg_chat_input)

        tg_row.addLayout(tg_col1)
        tg_row.addLayout(tg_col2)
        db_layout.addLayout(tg_row)

        db_layout.addWidget(QLabel("Application Icon (Fire & Smoke)"))
        icon_row = QHBoxLayout()
        icon_row.setSpacing(10)
        self.icon_preview = QLabel()
        self.icon_preview.setFixedSize(36, 36)
        self.icon_preview.setAlignment(Qt.AlignCenter)
        self.icon_preview.setStyleSheet(
            "border: 1px solid #475569; border-radius: 6px; background-color: #0F172A;"
        )
        initial_icon = db.get_icon_path()
        self.icon_path_input = QLineEdit(initial_icon)
        self.icon_path_input.setPlaceholderText("Select icon file (.png, .ico, .jpg)")
        self._update_icon_preview(initial_icon)
        browse_icon_btn = QPushButton("📁  Upload Icon")
        browse_icon_btn.setObjectName("SecondaryButton")
        browse_icon_btn.setCursor(Qt.PointingHandCursor)
        browse_icon_btn.setFixedHeight(34)
        browse_icon_btn.clicked.connect(self._browse_icon)
        icon_row.addWidget(self.icon_preview)
        icon_row.addWidget(self.icon_path_input, stretch=1)
        icon_row.addWidget(browse_icon_btn)
        db_layout.addLayout(icon_row)

        db_layout.addWidget(QLabel("Model File (model_path)"))
        model_row = QHBoxLayout()
        model_row.setSpacing(10)
        self.model_path_input = QLineEdit(db.get_model_path())
        self.model_path_input.setPlaceholderText("Select model file (.pt, .onnx, .engine, .weights)")
        browse_model_btn = QPushButton("📁  Upload Model")
        browse_model_btn.setObjectName("SecondaryButton")
        browse_model_btn.setCursor(Qt.PointingHandCursor)
        browse_model_btn.setFixedHeight(34)
        browse_model_btn.clicked.connect(self._browse_model)
        model_row.addWidget(self.model_path_input, stretch=1)
        model_row.addWidget(browse_model_btn)
        db_layout.addLayout(model_row)
        db_layout.addStretch()

        db_btns = QHBoxLayout()
        db_btns.addStretch()
        report_btn = QPushButton(" Download Report")
        report_btn.setIcon(qta.icon("fa5s.download", color="#C6D8FF"))
        report_btn.setObjectName("SecondaryButton")
        report_btn.setCursor(Qt.PointingHandCursor)
        report_btn.clicked.connect(self._download_report)
        test_btn = QPushButton(" Test Connection")
        test_btn.setIcon(qta.icon("fa5s.plug", color="#C6D8FF"))
        test_btn.setObjectName("SecondaryButton")
        test_btn.setCursor(Qt.PointingHandCursor)
        test_btn.clicked.connect(self._test_connection)
        save_db_btn = QPushButton(" Save Changes")
        save_db_btn.setIcon(qta.icon("fa5s.save", color="#FFFFFF"))
        save_db_btn.setObjectName("PrimaryButton")
        save_db_btn.clicked.connect(self._save_telegram_config)
        db_btns.addWidget(report_btn)
        db_btns.addWidget(test_btn)
        db_btns.addWidget(save_db_btn)
        db_layout.addLayout(db_btns)

        # Right Card: Detection & Alerts
        det_card = QFrame()
        det_card.setObjectName("PanelCard")
        det_layout = QVBoxLayout(det_card)
        det_layout.setContentsMargins(18, 16, 18, 16)
        det_layout.setSpacing(10)

        det_hdr = QHBoxLayout()
        det_title = QLabel("🎚  Threshold Configuration")
        det_title.setObjectName("SectionTitle")
        det_hdr.addWidget(det_title)
        det_hdr.addStretch()
        cam_linked_pill = QLabel("●  Camera Linked")
        cam_linked_pill.setStyleSheet(
            "background-color: #064E3B; color: #34D399; border: 1px solid #059669; "
            "border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 700;"
        )
        det_hdr.addWidget(cam_linked_pill)
        det_layout.addLayout(det_hdr)

        det_scroll = QScrollArea()
        det_scroll.setObjectName("AppStatusScroll")
        det_scroll.setWidgetResizable(True)
        det_scroll.setFrameShape(QFrame.NoFrame)
        det_container = QWidget()
        det_container.setObjectName("AppStatusContainer")
        self._det_rows_layout = QVBoxLayout(det_container)
        self._det_rows_layout.setContentsMargins(0, 4, 6, 4)
        self._det_rows_layout.setSpacing(10)
        self._sliders = {}
        det_scroll.setWidget(det_container)
        det_layout.addWidget(det_scroll, stretch=1)

        det_btns = QHBoxLayout()
        det_btns.addStretch()
        reset_btn = QPushButton(" Reset Defaults")
        reset_btn.setIcon(qta.icon("fa5s.undo", color="#C6D8FF"))
        reset_btn.setObjectName("SecondaryButton")
        reset_btn.setCursor(Qt.PointingHandCursor)
        reset_btn.clicked.connect(self._reset_thresholds)
        save_det_btn = QPushButton(" Save Thresholds")
        save_det_btn.setIcon(qta.icon("fa5s.check", color="#FFFFFF"))
        save_det_btn.setObjectName("PrimaryButton")
        save_det_btn.clicked.connect(self._save_thresholds)
        det_btns.addWidget(reset_btn)
        det_btns.addWidget(save_det_btn)
        det_layout.addLayout(det_btns)

        top_row.addWidget(db_card, stretch=5)
        top_row.addWidget(det_card, stretch=5)
        layout.addLayout(top_row, stretch=3)

        # Bottom Card: Sound Configuration (per-application)
        sound_card = QFrame()
        sound_card.setObjectName("PanelCard")
        s_layout = QVBoxLayout(sound_card)
        s_layout.setContentsMargins(18, 14, 18, 14)
        s_layout.setSpacing(10)

        s_hdr = QHBoxLayout()
        s_title = QLabel("🔊  Sound Configuration")
        s_title.setObjectName("SectionTitle")
        save_sound_btn = QPushButton(" Save Sound Settings")
        save_sound_btn.setIcon(qta.icon("fa5s.check", color="#FFFFFF"))
        save_sound_btn.setObjectName("PrimaryButton")
        save_sound_btn.setCursor(Qt.PointingHandCursor)
        save_sound_btn.clicked.connect(self._save_sound_settings)
        s_hdr.addWidget(s_title)
        s_hdr.addStretch()
        s_hdr.addWidget(save_sound_btn)
        s_layout.addLayout(s_hdr)

        s_scroll = QScrollArea()
        s_scroll.setObjectName("AppStatusScroll")
        s_scroll.setWidgetResizable(True)
        s_scroll.setFrameShape(QFrame.NoFrame)
        s_container = QWidget()
        s_container.setObjectName("AppStatusContainer")
        self._s_rows_layout = QVBoxLayout(s_container)
        self._s_rows_layout.setContentsMargins(0, 4, 6, 4)
        self._s_rows_layout.setSpacing(8)
        self._sound_rows = {}
        s_scroll.setWidget(s_container)
        s_layout.addWidget(s_scroll)

        self.refresh_apps()

        opts_row = QHBoxLayout()
        opts_row.setSpacing(24)
        chime_chk = QCheckBox("Audible Desktop Siren (auto-stops after 5 mins)")
        chime_chk.setChecked(True)
        arch_chk = QCheckBox("Auto-Snapshot Archiving (24h retention)")
        arch_chk.setChecked(True)
        opts_row.addWidget(chime_chk)
        opts_row.addWidget(arch_chk)
        opts_row.addStretch()
        s_layout.addLayout(opts_row)

        layout.addWidget(sound_card, stretch=2)

    @staticmethod
    def _clear_layout(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
            elif item.layout() is not None:
                SettingsView._clear_layout(item.layout())

    def refresh_apps(self) -> None:
        """Rebuild Threshold Configuration, Active Application Profile, and Sound Configuration from DB."""
        db = DatabaseManager()
        apps = db.get_applications()

        # 1. Active Application Profile dropdown
        cur_prof = self.prof_combo.currentText()
        self.prof_combo.clear()
        app_names = [a["name"] for a in apps]
        self.prof_combo.addItems(app_names + ["All Modules"])
        if cur_prof in app_names or cur_prof == "All Modules":
            self.prof_combo.setCurrentText(cur_prof)

        # 2. Threshold Configuration rows
        self._clear_layout(self._det_rows_layout)
        self._sliders = {}
        fire_val = db.get_fire_threshold()
        for app in apps:
            label_text = app["name"]
            lname = label_text.lower()
            if "fire" in lname or "smoke" in lname:
                icon_name, icon_color, default_val = "fa5s.fire", "#F97316", fire_val
            elif "tamper" in lname or "camera" in lname:
                icon_name, icon_color, default_val = "fa5s.video", "#60A5FA", 78
            elif "restrict" in lname:
                icon_name, icon_color, default_val = "fa5s.ban", "#F87171", 80
            else:
                icon_name, icon_color, default_val = "fa5s.shield-alt", "#38BDF8", 50

            row = QHBoxLayout()
            chk = QCheckBox()
            chk.setChecked(True)
            t_icon = QLabel()
            t_icon.setPixmap(qta.icon(icon_name, color=icon_color).pixmap(16, 16))
            t_lbl = QLabel(label_text)
            slider = QSlider(Qt.Horizontal)
            slider.setRange(10, 100)
            slider.setValue(default_val)
            spin = QSpinBox()
            spin.setRange(10, 100)
            spin.setSuffix("%")
            spin.setValue(default_val)
            spin.setFixedWidth(70)
            slider.valueChanged.connect(spin.setValue)
            spin.valueChanged.connect(slider.setValue)
            row.addWidget(chk)
            row.addWidget(t_icon)
            row.addWidget(t_lbl, stretch=3)
            row.addWidget(slider, stretch=4)
            row.addWidget(spin)
            self._det_rows_layout.addLayout(row)
            self._sliders[label_text] = slider
        self._det_rows_layout.addStretch()

        # 3. Sound Configuration rows
        self._clear_layout(self._s_rows_layout)
        self._sound_rows = {}
        for app in apps:
            row = QHBoxLayout()
            row.setSpacing(14)
            chk = QCheckBox(app["name"])
            chk.setChecked(bool(app.get("sound_enabled", 1)))
            chk.setMinimumWidth(200)

            combo = QComboBox()
            combo.addItems(["Siren (Two-Tone)", "Fast Beep", "System Chime", "Custom WAV..."])
            cur_sound = app.get("sound_type") or "Siren (Two-Tone)"
            if cur_sound in ("Siren (Two-Tone)", "Fast Beep", "System Chime"):
                combo.setCurrentText(cur_sound)
            else:
                combo.setCurrentText("Custom WAV...")

            wav_input = QLineEdit("" if cur_sound in ("Siren (Two-Tone)", "Fast Beep", "System Chime") else cur_sound)
            wav_input.setPlaceholderText("Optional .wav file path")
            wav_input.setVisible(combo.currentText() == "Custom WAV...")

            browse_btn = QPushButton("Browse")
            browse_btn.setObjectName("SecondaryButton")
            browse_btn.setVisible(combo.currentText() == "Custom WAV...")

            def _on_combo(txt, wi=wav_input, bb=browse_btn):
                is_custom = txt == "Custom WAV..."
                wi.setVisible(is_custom)
                bb.setVisible(is_custom)

            combo.currentTextChanged.connect(_on_combo)

            def _browse(_=False, wi=wav_input):
                p, _ = QFileDialog.getOpenFileName(self, "Select Alert Sound", "", "WAV Audio (*.wav)")
                if p:
                    wi.setText(p)

            browse_btn.clicked.connect(_browse)

            vol_val = int(app.get("sound_volume", 100))
            vol_slider = QSlider(Qt.Horizontal)
            vol_slider.setRange(0, 100)
            vol_slider.setValue(vol_val)
            vol_slider.setFixedWidth(120)
            vol_lbl = QLabel(f"{vol_val}%")
            vol_lbl.setFixedWidth(36)
            vol_slider.valueChanged.connect(lambda v, l=vol_lbl: l.setText(f"{v}%"))

            combo.view().setMouseTracking(True)

            def _on_hover(idx, cb=combo, wi=wav_input, vs=vol_slider):
                txt = cb.itemText(idx)
                sound_val = wi.text().strip() if txt == "Custom WAV..." else txt
                if sound_val:
                    self._preview_sound(sound_val, vs.value())

            combo.highlighted.connect(_on_hover)

            row.addWidget(chk)
            row.addWidget(combo)
            row.addWidget(wav_input, stretch=1)
            row.addWidget(browse_btn)
            row.addWidget(QLabel("Vol:"))
            row.addWidget(vol_slider)
            row.addWidget(vol_lbl)
            self._s_rows_layout.addLayout(row)
            self._sound_rows[app["id"]] = (chk, combo, wav_input, vol_slider)
        self._s_rows_layout.addStretch()

    def _preview_sound(self, sound_type: str, volume: int = 100) -> None:
        """Play a short one-shot preview when hovering over a sound option."""
        def _play() -> None:
            try:
                lvl = int((max(0, min(100, int(volume))) / 100.0) * 0xFFFF)
                ctypes.windll.winmm.waveOutSetVolume(0, (lvl << 16) | lvl)
                if sound_type == "Fast Beep":
                    winsound.Beep(1200, 180)
                elif sound_type == "System Chime":
                    winsound.PlaySound("SystemHand", winsound.SND_ALIAS | winsound.SND_ASYNC)
                elif sound_type.lower().endswith(".wav") and os.path.isfile(sound_type):
                    winsound.PlaySound(sound_type, winsound.SND_FILENAME | winsound.SND_ASYNC)
                elif sound_type == "Siren (Two-Tone)":
                    winsound.Beep(950, 180)
                    winsound.Beep(650, 180)
            except Exception:
                pass

        threading.Thread(target=_play, daemon=True).start()

    def _update_icon_preview(self, path: str) -> None:
        pm = QPixmap(path) if path else QPixmap()
        if not pm.isNull():
            self.icon_preview.setPixmap(pm.scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.icon_preview.setPixmap(QPixmap())
            self.icon_preview.setText("🖼")

    def _browse_icon(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Application Icon", "", "Images (*.png *.ico *.jpg *.jpeg)"
        )
        if path:
            self.icon_path_input.setText(path)
            self._update_icon_preview(path)
            ok, msg = DatabaseManager().update_icon_path(path)
            if ok:
                QMessageBox.information(self, "Icon Updated", msg)
            else:
                QMessageBox.warning(self, "Error", msg)

    def _test_connection(self) -> None:
        ok, msg = DatabaseManager().test_connection()
        if ok:
            QMessageBox.information(self, "Database Connection", f"Connected successfully!\n\n{msg}")
        else:
            QMessageBox.warning(self, "Database Connection Failed", f"Could not connect to database.\n\n{msg}")

    def _browse_model(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Model File",
            "",
            "Model Files (*.pt *.onnx *.engine *.weights *.h5 *.pb *.bin);;All Files (*.*)",
        )
        if path:
            self.model_path_input.setText(path)
            ok, msg = DatabaseManager().update_model_path(path)
            if ok:
                QMessageBox.information(self, "Model Updated", msg)
            else:
                QMessageBox.warning(self, "Error", msg)

    def _save_telegram_config(self) -> None:
        db = DatabaseManager()
        ok1, msg1 = db.update_telegram_config(self.tg_id_input.text(), self.tg_chat_input.text())
        ok2, msg2 = db.update_icon_path(self.icon_path_input.text())
        ok3, msg3 = db.update_model_path(self.model_path_input.text())
        if ok1 and ok2 and ok3:
            QMessageBox.information(self, "Settings Saved", f"{msg1}\n{msg2}\n{msg3}")
        else:
            QMessageBox.warning(self, "Error", f"{msg1}\n{msg2}\n{msg3}")

    def _reset_thresholds(self) -> None:
        for slider in self._sliders.values():
            slider.setValue(50)
        ok, msg = DatabaseManager().update_fire_threshold(50)
        if ok:
            QMessageBox.information(self, "Defaults Restored", "Thresholds reset to 50%.")
        else:
            QMessageBox.warning(self, "Error", msg)

    def _save_thresholds(self) -> None:
        fire_pct = self._sliders["Fire & Smoke Detection"].value()
        ok, msg = DatabaseManager().update_fire_threshold(fire_pct)
        if ok:
            QMessageBox.information(self, "Settings Saved", msg)
        else:
            QMessageBox.warning(self, "Error", msg)

    def _save_sound_settings(self) -> None:
        db = DatabaseManager()
        for app_id, (chk, combo, wav_input, vol_slider) in self._sound_rows.items():
            sound_val = wav_input.text().strip() if combo.currentText() == "Custom WAV..." else combo.currentText()
            db.update_app_sound(app_id, chk.isChecked(), sound_val or "Siren (Two-Tone)", vol_slider.value())
        QMessageBox.information(self, "Sound Configuration", "Sound settings saved.")

    def _download_report(self) -> None:
        selected_app = self.prof_combo.currentText()
        slug = selected_app.lower().replace("&", "and").replace(" ", "_")
        while "__" in slug:
            slug = slug.replace("__", "_")
        default_name = f"{slug}_reports.pdf"
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save Alert Report", default_name, "PDF Files (*.pdf)"
        )
        if not save_path:
            return

        db = DatabaseManager()
        alerts = db.get_alerts()
        if selected_app != "All Modules":
            alerts = [a for a in alerts if a.get("application") == selected_app]
        report_title = f"{selected_app} - Report" if selected_app != "All Modules" else "Alert Monitor - Report"
        logo_path = db.get_icon_path()
        logo_html = ""
        if logo_path and os.path.isfile(logo_path):
            with open(logo_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            logo_html = f'<div style="text-align:center;"><img src="data:image/png;base64,{b64}" height="48"/></div>'

        now_str = datetime.now().strftime("%d/%m/%Y, %H:%M")
        today_str = datetime.now().strftime("%d-%m-%Y")
        rows_html = []
        for idx, a in enumerate(alerts, start=1):
            ts = a["timestamp"]
            d_str = ts.strftime("%d.%m.%Y")
            t_str = ts.strftime("%H:%M:%S")
            snap_html = "—"
            sp = a.get("snapshot_path") or ""
            if sp and os.path.isfile(sp):
                with open(sp, "rb") as sf:
                    sb64 = base64.b64encode(sf.read()).decode("ascii")
                snap_html = f'<img src="data:image/jpeg;base64,{sb64}" width="110" height="65"/>'
            rows_html.append(
                f"<tr>"
                f"<td align='center' valign='middle'>{idx}</td>"
                f"<td align='center' valign='middle'>{a['camera']}</td>"
                f"<td align='center' valign='middle'>{a['alert_type']}</td>"
                f"<td align='center' valign='middle'>{d_str}</td>"
                f"<td align='center' valign='middle'>{t_str}</td>"
                f"<td align='center' valign='middle' style='padding:0;'>{snap_html}</td>"
                f"</tr>"
            )

        html = f"""
        <html><body style="font-family: 'Times New Roman', Times, serif; font-size: 10pt; color: #000000;">
        <p style="margin-bottom: 4px;">Download Report Date: {now_str}</p>
        {logo_html}
        <p style="text-align:center; margin: 4px 0 8px 0;">{report_title}</p>
        <p style="margin: 0 0 6px 0;">From: {today_str},00:00<br/>To: {today_str},23:59</p>
        <table border="1" cellspacing="0" cellpadding="4" width="100%" style="border-collapse: collapse; border: 1px solid #000000;">
            <thead>
                <tr>
                    <th>S.NO</th><th>Camera Location</th><th>Object Name</th><th>Date</th><th>Time</th><th>Snapshot</th>
                </tr>
            </thead>
            <tbody>{''.join(rows_html)}</tbody>
        </table>
        </body></html>
        """

        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(save_path)
        doc = QTextDocument()
        doc.setHtml(html)
        doc.print_(printer)
        QMessageBox.information(self, "Report Downloaded", f"Saved report to:\n{save_path}")


class SoundConfigView(QWidget):
    """Per-application alert sound configuration view."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 20)
        layout.setSpacing(14)

        title = QLabel("Sound Configuration")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("PanelCard")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(20, 20, 20, 20)
        c_layout.setSpacing(12)

        subtitle = QLabel("Configure alert sound and enable/disable siren for each application:")
        c_layout.addWidget(subtitle)

        self._rows = {}
        for app in DatabaseManager().get_applications():
            row = QHBoxLayout()
            chk = QCheckBox(app["name"])
            chk.setChecked(bool(app.get("sound_enabled", 1)))
            chk.setMinimumWidth(220)

            combo = QComboBox()
            combo.addItems(["Siren (Two-Tone)", "Fast Beep", "System Chime", "Custom WAV..."])
            cur_sound = app.get("sound_type") or "Siren (Two-Tone)"
            if cur_sound in ("Siren (Two-Tone)", "Fast Beep", "System Chime"):
                combo.setCurrentText(cur_sound)
            else:
                combo.setCurrentText("Custom WAV...")

            wav_input = QLineEdit("" if cur_sound in ("Siren (Two-Tone)", "Fast Beep", "System Chime") else cur_sound)
            wav_input.setPlaceholderText("Optional .wav file path")
            wav_input.setVisible(combo.currentText() == "Custom WAV...")

            browse_btn = QPushButton("Browse")
            browse_btn.setObjectName("SecondaryButton")
            browse_btn.setVisible(combo.currentText() == "Custom WAV...")

            def _on_combo(txt, wi=wav_input, bb=browse_btn):
                is_custom = txt == "Custom WAV..."
                wi.setVisible(is_custom)
                bb.setVisible(is_custom)

            combo.currentTextChanged.connect(_on_combo)

            def _browse(_=False, wi=wav_input):
                p, _ = QFileDialog.getOpenFileName(self, "Select Alert Sound", "", "WAV Audio (*.wav)")
                if p:
                    wi.setText(p)

            browse_btn.clicked.connect(_browse)

            vol_val = int(app.get("sound_volume", 100))
            vol_slider = QSlider(Qt.Horizontal)
            vol_slider.setRange(0, 100)
            vol_slider.setValue(vol_val)
            vol_slider.setFixedWidth(120)
            vol_lbl = QLabel(f"{vol_val}%")
            vol_lbl.setFixedWidth(36)
            vol_slider.valueChanged.connect(lambda v, l=vol_lbl: l.setText(f"{v}%"))

            combo.view().setMouseTracking(True)

            def _on_hover(idx, cb=combo, wi=wav_input, vs=vol_slider):
                txt = cb.itemText(idx)
                sound_val = wi.text().strip() if txt == "Custom WAV..." else txt
                if sound_val:
                    self._preview_sound(sound_val, vs.value())

            combo.highlighted.connect(_on_hover)

            row.addWidget(chk)
            row.addWidget(combo)
            row.addWidget(wav_input, stretch=1)
            row.addWidget(browse_btn)
            row.addWidget(QLabel("Vol:"))
            row.addWidget(vol_slider)
            row.addWidget(vol_lbl)
            c_layout.addLayout(row)
            self._rows[app["id"]] = (chk, combo, wav_input, vol_slider)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        save_btn = QPushButton("Save Sound Settings")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)
        c_layout.addLayout(btn_row)

        layout.addWidget(card)
        layout.addStretch()

    def _save(self) -> None:
        db = DatabaseManager()
        for app_id, (chk, combo, wav_input, vol_slider) in self._rows.items():
            sound_val = wav_input.text().strip() if combo.currentText() == "Custom WAV..." else combo.currentText()
            db.update_app_sound(app_id, chk.isChecked(), sound_val or "Siren (Two-Tone)", vol_slider.value())
        QMessageBox.information(self, "Sound Configuration", "Sound settings saved.")
