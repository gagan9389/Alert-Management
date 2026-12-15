from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from ui.styles import PILL_COLORS


class KPICard(QFrame):
    """Clean KPI summary card matching the Operations Dashboard design."""

    def __init__(
        self,
        title: str,
        bg_color: str,
        accent_color: str,
        icon_text: str,
        variant: str = "total",
        subtitle: str = "",
    ) -> None:
        super().__init__()
        self.setObjectName("PanelCard")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("KPITitle")
        self.value_lbl = QLabel("0")
        self.value_lbl.setObjectName(f"KPIValue_{variant}")
        sub_lbl = QLabel(subtitle)
        sub_lbl.setObjectName("KPISubtitle")
        text_col.addWidget(title_lbl)
        text_col.addWidget(self.value_lbl)
        text_col.addWidget(sub_lbl)
        layout.addLayout(text_col)
        layout.addStretch()

        icon_lbl = QLabel(icon_text)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setFixedSize(40, 40)
        icon_lbl.setStyleSheet(
            f"background-color: {bg_color}; color: {accent_color}; border-radius: 8px; font-size: 18px; font-weight: 700;"
        )
        layout.addWidget(icon_lbl, alignment=Qt.AlignVCenter)

    def set_value(self, value: int) -> None:
        self.value_lbl.setText(str(value))


def make_pill_label(text: str) -> QWidget:
    """Create a centered pill badge widget for table cells."""
    bg, fg = PILL_COLORS.get(text, ("#E2E8F0", "#334155"))
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(4, 2, 4, 2)
    layout.setAlignment(Qt.AlignCenter)

    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet(
        f"background-color: {bg}; color: {fg}; border-radius: 10px; "
        "padding: 3px 10px; font-size: 11px; font-weight: 700;"
    )
    layout.addWidget(lbl)
    return container


def _make_eye_icon() -> QIcon:
    """Draw a clean outline eye icon matching the user's design."""
    pm = QPixmap(24, 24)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor("#F8FAFC"), 2.0)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    path = QPainterPath()
    path.moveTo(2, 12)
    path.quadTo(12, 4, 22, 12)
    path.quadTo(12, 20, 2, 12)
    p.drawPath(path)
    p.drawEllipse(9, 9, 6, 6)
    p.end()
    return QIcon(pm)


class ApplicationStatusCard(QFrame):
    """Bottom-left panel showing running applications, DB status, and camera summary."""

    toggle_app_requested = Signal(int, str)
    focus_app_requested = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("PanelCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel("Application Status")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setObjectName("AppStatusScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        rows_container = QWidget()
        rows_container.setObjectName("AppStatusContainer")
        self.rows_layout = QVBoxLayout(rows_container)
        self.rows_layout.setContentsMargins(0, 0, 4, 0)
        self.rows_layout.setSpacing(10)
        self.rows_layout.addStretch()

        scroll.setWidget(rows_container)
        layout.addWidget(scroll, stretch=1)
        self._last_status_sig = None

        self.footer_lbl = QLabel("Total Cameras: 0  |  Active Alerts: 0")
        self.footer_lbl.setObjectName("AppStatusFooter")
        self.footer_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.footer_lbl)

    def update_status(self, apps, db_connected: bool, total_cameras: int, active_alerts: int) -> None:
        sig = ([(a["id"], a["status"]) for a in apps], db_connected, total_cameras, active_alerts)
        if sig == self._last_status_sig:
            return
        self._last_status_sig = sig

        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for app in apps:
            self._add_row(app["name"], app["status"], app["status"] == "Running", app_id=app["id"])
        self._add_row("Database", "Connected" if db_connected else "Disconnected", db_connected)
        self.rows_layout.addStretch()
        self.footer_lbl.setText(f"Total Cameras: {total_cameras}   |   Active Alerts: {active_alerts}")

    def _add_row(self, name: str, status_text: str, ok: bool, app_id: int = None) -> None:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 2, 0, 2)
        h.setSpacing(10)
        name_lbl = QLabel(name)
        name_lbl.setObjectName("AppStatusName")
        dot_color = "#16A34A" if ok else "#DC2626"
        status_lbl = QLabel(f"●  {status_text}")
        status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {dot_color};")
        h.addWidget(name_lbl)
        h.addStretch()
        h.addWidget(status_lbl)
        if app_id is not None:
            action = "stop" if ok else "start"
            btn = QPushButton("Stop" if ok else "Start")
            btn.setObjectName("SecondaryButton" if ok else "PrimaryButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedSize(64, 24)
            btn.clicked.connect(lambda _=False, aid=app_id, act=action: self.toggle_app_requested.emit(aid, act))
            h.addWidget(btn)

            if ok:
                eye_btn = QPushButton("")
                eye_btn.setIcon(_make_eye_icon())
                eye_btn.setIconSize(QSize(18, 18))
                eye_btn.setObjectName("SecondaryButton")
                eye_btn.setToolTip("Show Application Window")
                eye_btn.setCursor(Qt.PointingHandCursor)
                eye_btn.setFixedSize(32, 24)
                eye_btn.clicked.connect(lambda _=False, aid=app_id: self.focus_app_requested.emit(aid))
                h.addWidget(eye_btn)
        self.rows_layout.addWidget(row)


class LiveAlertCard(QFrame):
    """Bottom-right panel highlighting the latest active alert."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("LiveAlertCard")
        self._current_alert = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(12)

        header = QLabel("Live Alert Notification")
        header.setObjectName("SectionTitle")
        outer.addWidget(header)

        body = QHBoxLayout()
        body.setSpacing(16)

        self.preview_lbl = QLabel("Camera Snapshot\n(No Active Alert)")
        self.preview_lbl.setObjectName("LiveAlertPreview")
        self.preview_lbl.setAlignment(Qt.AlignCenter)
        self.preview_lbl.setFixedSize(440, 250)
        self.preview_lbl.setCursor(Qt.PointingHandCursor)
        self.preview_lbl.mousePressEvent = self._on_preview_clicked
        body.addWidget(self.preview_lbl)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)

        self.alert_title = QLabel("No Active Alerts")
        self.alert_title.setObjectName("LiveAlertTitle")
        self.alert_details = QLabel("All monitored areas are currently normal.")
        self.alert_details.setObjectName("LiveAlertDetails")
        self.alert_details.setWordWrap(True)
        self.alert_time = QLabel("")
        self.alert_time.setObjectName("LiveAlertTime")

        info_col.addWidget(self.alert_title)
        info_col.addWidget(self.alert_details)
        info_col.addWidget(self.alert_time)
        info_col.addStretch()

        body.addLayout(info_col)
        outer.addLayout(body)

    def set_alert(self, alert) -> None:
        new_id = alert["id"] if alert else None
        old_id = self._current_alert["id"] if self._current_alert else None
        if new_id == old_id and self._current_alert is not None:
            return
        self._current_alert = alert
        if not alert:
            self.alert_title.setText("No Active Alerts")
            self.alert_details.setText("All monitored areas are currently normal.")
            self.alert_time.setText("")
            self.preview_lbl.setText("All Clear")
            return

        self.alert_title.setText(f"{alert['alert_type']} Alert!")
        self.alert_details.setText(alert["details"])
        ts = alert["timestamp"].strftime("%d-%m-%Y %I:%M:%S %p")
        self.alert_time.setText(f"🕒  {ts}")

        pixmap = QPixmap()
        if alert.get("snapshot_blob"):
            pixmap.loadFromData(bytes(alert["snapshot_blob"]))
        elif alert.get("snapshot_path"):
            pixmap.load(alert["snapshot_path"])

        if not pixmap.isNull():
            self.preview_lbl.setPixmap(
                pixmap.scaled(self.preview_lbl.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            )
        else:
            self.preview_lbl.setPixmap(QPixmap())
            self.preview_lbl.setText(f"[{alert['alert_type']}]\n{alert['camera']}")

    def _on_preview_clicked(self, _event) -> None:
        if not self._current_alert:
            return
        snap_path = self._current_alert.get("snapshot_path") or ""
        if snap_path:
            from ui.modals import ImagePreviewModal
            ImagePreviewModal(
                snap_path,
                self._current_alert.get("details", "Detection Image"),
                alert=self._current_alert,
                parent=self,
            ).exec()


class BarChartWidget(QWidget):
    """Lightweight horizontal bar chart rendered with QPainter."""

    def __init__(self, title: str, bar_color: str = "#3B82F6", parent=None) -> None:
        super().__init__(parent)
        self.title = title
        self.bar_color = QColor(bar_color)
        self._data = []
        self.setMinimumHeight(150)

    def set_data(self, items: list) -> None:
        self._data = [(str(d["label"]), int(d["cnt"])) for d in items]
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        painter.setPen(QColor("#94A3B8"))
        painter.setFont(QFont("Segoe UI", 10, QFont.Bold))
        painter.drawText(8, 18, self.title)

        if not self._data:
            painter.setPen(QColor("#64748B"))
            painter.setFont(QFont("Segoe UI", 9))
            painter.drawText(8, 50, "No data available")
            return

        max_val = max(cnt for _, cnt in self._data) or 1
        y = 32
        row_h = 22
        label_w = 110
        bar_area_w = max(40, w - label_w - 50)

        painter.setFont(QFont("Segoe UI", 9))
        for label, cnt in self._data[:5]:
            painter.setPen(QColor("#CBD5E1"))
            painter.drawText(8, y, label_w - 8, row_h, Qt.AlignVCenter | Qt.AlignLeft, label[:14])

            bar_w = int((cnt / max_val) * bar_area_w)
            painter.setBrush(self.bar_color)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(label_w, y + 4, max(4, bar_w), row_h - 8, 4, 4)

            painter.setPen(QColor("#94A3B8"))
            painter.drawText(label_w + bar_w + 8, y, 36, row_h, Qt.AlignVCenter | Qt.AlignLeft, str(cnt))
            y += row_h
