from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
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
    table.setColumnWidth(7, 168)
    return table


class DashboardView(QWidget):
    """Main dashboard matching Alert Monitor Security Dashboard.png."""

    view_all_requested = Signal()
    view_alert_requested = Signal(dict)
    mark_as_read_requested = Signal(dict)
    mark_all_read_requested = Signal()
    toggle_app_requested = Signal(int, str)
    focus_app_requested = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 20)
        layout.setSpacing(16)

        # KPI Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.active_card = KPICard("Active Alerts", "#FEE2E2", "#DC2626", "!", "active", "Requires immediate review")
        self.total_card = KPICard("Total Alerts", "#DBEAFE", "#1D4ED8", "🔔", "total", "Recorded across cameras")
        self.resolved_card = KPICard("Resolved", "#DCFCE7", "#047857", "✓", "resolved", "Verified & closed")
        self.pending_card = KPICard("Pending", "#EDE9FE", "#6D28D9", "⏱", "pending", "Queued for inspection")
        for card in (self.active_card, self.total_card, self.resolved_card, self.pending_card):
            kpi_row.addWidget(card)
        layout.addLayout(kpi_row)

        # Middle Row: Live Alert Notification (Left) + Application Status (Right)
        mid_row = QHBoxLayout()
        mid_row.setSpacing(16)

        self.live_alert_card = LiveAlertCard()
        self.app_status_card = ApplicationStatusCard()
        self.app_status_card.toggle_app_requested.connect(self.toggle_app_requested.emit)
        self.app_status_card.focus_app_requested.connect(self.focus_app_requested.emit)

        mid_row.addWidget(self.live_alert_card, stretch=5)
        mid_row.addWidget(self.app_status_card, stretch=5)
        layout.addLayout(mid_row, stretch=2)

        # Bottom: Recent Alerts Panel
        alerts_panel = QFrame()
        alerts_panel.setObjectName("PanelCard")
        ap_layout = QVBoxLayout(alerts_panel)
        ap_layout.setContentsMargins(18, 14, 18, 14)
        ap_layout.setSpacing(10)

        ap_header = QHBoxLayout()
        ap_title = QLabel("Recent Alerts")
        ap_title.setObjectName("SectionTitle")
        mark_all_btn = QPushButton("✓  Mark All Read")
        mark_all_btn.setObjectName("SecondaryButton")
        mark_all_btn.setCursor(Qt.PointingHandCursor)
        mark_all_btn.clicked.connect(self.mark_all_read_requested.emit)
        view_all_btn = QPushButton("View All →")
        view_all_btn.setObjectName("PrimaryButton")
        view_all_btn.setCursor(Qt.PointingHandCursor)
        view_all_btn.clicked.connect(self.view_all_requested.emit)
        ap_header.addWidget(ap_title)
        ap_header.addStretch()
        ap_header.addWidget(view_all_btn)
        ap_header.addWidget(mark_all_btn)
        ap_layout.addLayout(ap_header)

        self.recent_table = build_alerts_table()
        self.recent_table.setMinimumHeight(235)
        ap_layout.addWidget(self.recent_table)
        layout.addWidget(alerts_panel, stretch=3)

        self._last_recent_sig = None

    def refresh(self, kpis: dict, recent_alerts: list, apps: list, db_ok: bool, cam_count: int, latest_active) -> None:
        self.active_card.set_value(kpis["active"])
        self.total_card.set_value(kpis["total"])
        self.resolved_card.set_value(kpis["resolved"])
        self.pending_card.set_value(kpis["pending"])

        recent_sig = [(a["id"], a["status"]) for a in recent_alerts]
        if recent_sig != self._last_recent_sig:
            self._last_recent_sig = recent_sig
            populate_alerts_table(
                self.recent_table,
                recent_alerts,
                self.view_alert_requested.emit,
                self.mark_as_read_requested.emit,
            )
        self.app_status_card.update_status(apps, db_ok, cam_count, kpis["active"])
        self.live_alert_card.set_alert(latest_active)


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

        filter_bar.addWidget(self.search_input, stretch=3)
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
        layout.setContentsMargins(20, 16, 20, 20)
        layout.setSpacing(16)

        title = QLabel("Settings")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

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
        prof_combo = QComboBox()
        prof_combo.addItems(["Fire & Smoke Detection", "Camera Tampering", "All Modules"])
        col_prof.addWidget(prof_combo)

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
        tg_col1.addWidget(self.tg_id_input)

        tg_col2 = QVBoxLayout()
        tg_col2.addWidget(QLabel("Telegram Chat ID"))
        self.tg_chat_input = QLineEdit(tg_chat)
        self.tg_chat_input.setPlaceholderText("Enter Chat ID")
        tg_col2.addWidget(self.tg_chat_input)

        tg_row.addLayout(tg_col1)
        tg_row.addLayout(tg_col2)
        db_layout.addLayout(tg_row)
        db_layout.addStretch()

        db_btns = QHBoxLayout()
        db_btns.addStretch()
        test_btn = QPushButton("Test Connection")
        test_btn.setObjectName("SecondaryButton")
        save_db_btn = QPushButton("Save Changes")
        save_db_btn.setObjectName("PrimaryButton")
        save_db_btn.clicked.connect(self._save_telegram_config)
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
        det_title = QLabel("🎚  Detection & Alerts")
        det_title.setObjectName("SectionTitle")
        det_hdr.addWidget(det_title)
        det_hdr.addStretch()
        det_hdr.addWidget(QLabel("Cameras Linked"))
        det_layout.addLayout(det_hdr)

        fire_val = db.get_fire_threshold()
        self._sliders = {}
        for label_text, default_val in [
            ("Fire & Smoke Detection", fire_val),
            ("Camera Tampering Detection", 78),
            ("Restricted Area Detection", 80),
        ]:
            row = QHBoxLayout()
            chk = QCheckBox(label_text)
            chk.setChecked(True)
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
            row.addWidget(chk, stretch=3)
            row.addWidget(slider, stretch=4)
            row.addWidget(spin)
            det_layout.addLayout(row)
            self._sliders[label_text] = slider

        chime_chk = QCheckBox("Audible Desktop Siren (auto-stops after 5 mins)")
        chime_chk.setChecked(True)
        arch_chk = QCheckBox("Auto-Snapshot Archiving (24h retention)")
        arch_chk.setChecked(True)
        det_layout.addWidget(chime_chk)
        det_layout.addWidget(arch_chk)
        det_layout.addStretch()

        det_btns = QHBoxLayout()
        det_btns.addStretch()
        reset_btn = QPushButton("Reset Defaults")
        reset_btn.setObjectName("SecondaryButton")
        save_det_btn = QPushButton("Save Thresholds")
        save_det_btn.setObjectName("PrimaryButton")
        save_det_btn.clicked.connect(self._save_thresholds)
        det_btns.addWidget(reset_btn)
        det_btns.addWidget(save_det_btn)
        det_layout.addLayout(det_btns)

        top_row.addWidget(db_card, stretch=5)
        top_row.addWidget(det_card, stretch=5)
        layout.addLayout(top_row, stretch=3)

        # Bottom Card: Connected Cameras
        cam_card = QFrame()
        cam_card.setObjectName("PanelCard")
        cam_layout = QVBoxLayout(cam_card)
        cam_layout.setContentsMargins(18, 14, 18, 14)
        cam_layout.setSpacing(10)

        cam_hdr = QHBoxLayout()
        cam_title = QLabel("📹  Connected Cameras")
        cam_title.setObjectName("SectionTitle")
        add_cam_btn = QPushButton("Add Camera")
        add_cam_btn.setObjectName("PrimaryButton")
        cam_hdr.addWidget(cam_title)
        cam_hdr.addStretch()
        cam_hdr.addWidget(add_cam_btn)
        cam_layout.addLayout(cam_hdr)

        cam_table = QTableWidget(2, 4)
        cam_table.setHorizontalHeaderLabels(["Camera ID", "Zone", "Assigned Module", "Stream Status"])
        cam_table.verticalHeader().setVisible(False)
        cam_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        cam_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for r, vals in enumerate([
            ("Camera 1", "Entry", "Fire & Smoke Detection", "Online"),
            ("Camera 2", "Entry Gate", "Camera Tampering", "Online"),
        ]):
            for c, v in enumerate(vals):
                cam_table.setItem(r, c, QTableWidgetItem(v))
        cam_layout.addWidget(cam_table)
        layout.addWidget(cam_card, stretch=2)

    def _save_telegram_config(self) -> None:
        ok, msg = DatabaseManager().update_telegram_config(self.tg_id_input.text(), self.tg_chat_input.text())
        if ok:
            QMessageBox.information(self, "Settings Saved", msg)
        else:
            QMessageBox.warning(self, "Error", msg)

    def _save_thresholds(self) -> None:
        fire_pct = self._sliders["Fire & Smoke Detection"].value()
        ok, msg = DatabaseManager().update_fire_threshold(fire_pct)
        if ok:
            QMessageBox.information(self, "Settings Saved", msg)
        else:
            QMessageBox.warning(self, "Error", msg)


class AboutView(QWidget):
    """Application information view."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 20)
        layout.setSpacing(14)

        title = QLabel("About")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("PanelCard")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(20, 20, 20, 20)
        c_layout.setSpacing(8)
        c_layout.addWidget(QLabel(f"<b>{APP_VERSION}</b>"))
        c_layout.addWidget(QLabel("Stay Informed, Stay Secure"))
        c_layout.addWidget(
            QLabel("Real-time security alert monitoring dashboard built with PySide6 and MySQL.")
        )
        layout.addWidget(card)
        layout.addStretch()
