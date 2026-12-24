import math
from PySide6.QtCore import QEasingCurve, QPointF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QLinearGradient, QMovie, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
import qtawesome as qta
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from ui.styles import PILL_COLORS


def create_button(text: str, kind: str, icon_name: str, callback=None) -> QPushButton:
    """Create a QPushButton with a FontAwesome 5 Solid icon via qtawesome."""
    button = QPushButton(text)
    button.setProperty("kind", kind)
    button.setIcon(
        qta.icon(
            f"fa5s.{icon_name}",
            color="#FFFFFF",
            color_active="#FFFFFF",
            color_disabled="#78869E",
        )
    )
    button.setIconSize(QSize(14, 14))
    button.setCursor(Qt.PointingHandCursor)
    if callback is not None:
        button.clicked.connect(callback)
    return button


class SidebarBackground(QWidget):
    """Sidebar with dark navy gradient and subtle bottom radial blue glow."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self._is_dark = True

    def set_dark(self, dark: bool) -> None:
        self._is_dark = dark
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        bg = QLinearGradient(0, 0, 0, h)
        if self._is_dark:
            bg.setColorAt(0, QColor("#101B32"))
            bg.setColorAt(0.65, QColor("#0B1427"))
            bg.setColorAt(1, QColor("#10234D"))
        else:
            bg.setColorAt(0, QColor("#F8FAFC"))
            bg.setColorAt(0.65, QColor("#EFF6FF"))
            bg.setColorAt(1, QColor("#DBEAFE"))
        p.fillRect(self.rect(), bg)

        glow = QRadialGradient(w * 0.5, h * 0.80, w * 0.9)
        glow.setColorAt(0, QColor(20, 95, 255, 110))
        glow.setColorAt(0.5, QColor(20, 70, 180, 45))
        glow.setColorAt(1, QColor(10, 20, 45, 0))
        p.fillRect(self.rect(), glow)

        cam_pm = QPixmap("ui/sidebar_cam.jpg" if self._is_dark else "ui/sidebar_cam_light.png")
        if not cam_pm.isNull():
            scaled = cam_pm.scaledToWidth(w, Qt.SmoothTransformation)
            y = int(h * 0.62 - scaled.height() / 2)
            p.setOpacity(0.38 if self._is_dark else 0.42)
            p.drawPixmap(0, y, scaled)
            p.setOpacity(1.0)

            bg_c = QColor(11, 20, 39, 255) if self._is_dark else QColor(239, 246, 255, 255)
            bg_t = QColor(11, 20, 39, 0) if self._is_dark else QColor(239, 246, 255, 0)
            rad = QRadialGradient(w * 0.5, y + scaled.height() * 0.5, w * 0.58)
            rad.setColorAt(0.0, bg_t)
            rad.setColorAt(0.55, bg_t)
            rad.setColorAt(1.0, bg_c)
            p.fillRect(0, y, w, scaled.height(), rad)

        p.setPen(QColor("#253653"))
        p.drawLine(w - 1, 0, w - 1, h)
        p.end()


class NeonWave(QWidget):
    """Animated neon sparkline wave for KPI cards."""

    def __init__(self, color: str, parent=None) -> None:
        super().__init__(parent)
        self.color = QColor(color)
        self.phase = 0.0
        self.setMinimumWidth(80)
        self.setMinimumHeight(52)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate)
        self.timer.start(50)

    def _animate(self) -> None:
        self.phase += 0.035
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        points = []
        for i in range(101):
            t = i / 100
            x = t * w
            y = h * 0.78 - t * h * 0.52 + math.sin(t * 11 - self.phase) * h * 0.09 * t
            points.append(QPointF(x, y))
        path.moveTo(points[0])
        for pt in points[1:]:
            path.lineTo(pt)

        fill_path = QPainterPath(path)
        fill_path.lineTo(w, h)
        fill_path.lineTo(0, h)
        fill_path.closeSubpath()

        grad = QLinearGradient(0, 0, 0, h)
        top_c = QColor(self.color)
        top_c.setAlpha(100)
        bot_c = QColor(self.color)
        bot_c.setAlpha(0)
        grad.setColorAt(0, top_c)
        grad.setColorAt(1, bot_c)
        painter.fillPath(fill_path, QBrush(grad))

        glow = QColor(self.color)
        glow.setAlpha(65)
        painter.setPen(QPen(glow, 7))
        painter.drawPath(path)

        painter.setPen(QPen(self.color, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawPath(path)
        painter.end()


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
        self.setObjectName(f"KPICard_{variant}")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setStyleSheet(
            f"background-color: {accent_color}; border-radius: 24px; border: none;"
        )
        if icon_text.startswith("fa5"):
            icon_lbl.setPixmap(qta.icon(icon_text, color="white").pixmap(22, 22))
        else:
            icon_lbl.setText(icon_text)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(22)
        shadow.setOffset(0, 0)
        shadow.setColor(QColor(accent_color))
        icon_lbl.setGraphicsEffect(shadow)
        layout.addWidget(icon_lbl, alignment=Qt.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.value_lbl = QLabel("0")
        self.value_lbl.setObjectName(f"KPIValue_{variant}")
        title_lbl = QLabel(title)
        title_lbl.setObjectName("KPITitle")
        sub_lbl = QLabel(subtitle)
        sub_lbl.setObjectName("KPISubtitle")
        text_col.addWidget(self.value_lbl)
        text_col.addWidget(title_lbl)
        text_col.addWidget(sub_lbl)
        layout.addLayout(text_col)
        layout.addWidget(NeonWave(accent_color), 1)
        self._current_val = 0
        self._val_anim = None

    def set_value(self, value: int) -> None:
        target = int(value)
        if target == self._current_val:
            self.value_lbl.setText(str(target))
            return
        start = self._current_val
        self._current_val = target
        if self._val_anim is not None:
            self._val_anim.stop()
        anim = QVariantAnimation(self)
        anim.setDuration(300)
        anim.setStartValue(start)
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.valueChanged.connect(lambda v: self.value_lbl.setText(str(int(v))))
        anim.start()
        self._val_anim = anim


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
    add_app_requested = Signal()
    remove_app_requested = Signal(int, str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("PanelCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("Application Status")
        title.setObjectName("SectionTitle")
        self.online_pill = QLabel("All Systems Online  ✓")
        self.online_pill.setStyleSheet(
            "background-color: #064E3B; color: #34D399; border: 1px solid #059669; "
            "border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 700;"
        )
        add_btn = create_button("Add", "start", "plus", self.add_app_requested.emit)
        add_btn.setObjectName("PrimaryButton")
        add_btn.setStyleSheet("padding: 2px 10px;")
        add_btn.setFixedHeight(26)

        hdr.addWidget(title)
        hdr.addStretch()
        hdr.addWidget(add_btn)
        hdr.addWidget(self.online_pill)
        layout.addLayout(hdr)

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

        icon_name = "fa5s.database" if app_id is None else "fa5s.shield-alt"
        if "fire" in name.lower():
            icon_name = "fa5s.fire"
        elif "tamper" in name.lower():
            icon_name = "fa5s.video"
        app_icon = QLabel()
        app_icon.setFixedSize(26, 26)
        app_icon.setAlignment(Qt.AlignCenter)
        app_icon.setStyleSheet("background-color: #172554; border: 1px solid #1D4ED8; border-radius: 6px;")
        import os
        fire_gif = r"E:\Alert_Monitoring\assets\icons\Fire Flame GIF by RENOLIT Group.gif"
        if "fire" in name.lower() and os.path.isfile(fire_gif):
            movie = QMovie(fire_gif, parent=app_icon)
            movie.setScaledSize(QSize(22, 22))
            app_icon.setScaledContents(True)
            app_icon.setMovie(movie)
            app_icon._movie = movie
            movie.start()
        else:
            app_icon.setPixmap(qta.icon(icon_name, color="#60A5FA").pixmap(14, 14))
        h.addWidget(app_icon)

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
            btn = create_button(
                "Stop" if ok else "Start",
                action,
                "stop" if ok else "play",
                lambda _=False, aid=app_id, act=action: self.toggle_app_requested.emit(aid, act),
            )
            btn.setObjectName("SecondaryButton" if ok else "PrimaryButton")
            btn.setStyleSheet("padding: 2px 10px;")
            btn.setFixedSize(84, 30)
            h.addWidget(btn)

            if ok:
                eye_btn = QPushButton("")
                eye_btn.setIcon(qta.icon("fa5s.eye", color="#F8FAFC"))
                eye_btn.setIconSize(QSize(16, 16))
                eye_btn.setObjectName("SecondaryButton")
                eye_btn.setStyleSheet("padding: 2px;")
                eye_btn.setToolTip("Show / Hide Application Window")
                eye_btn.setCursor(Qt.PointingHandCursor)
                eye_btn.setFixedSize(34, 30)
                eye_btn.setProperty("showing", False)

                def _on_eye(_=False, aid=app_id, b=eye_btn):
                    showing = not bool(b.property("showing"))
                    b.setProperty("showing", showing)
                    b.setIcon(qta.icon("fa5s.eye-slash" if showing else "fa5s.eye", color="#F8FAFC"))
                    self.focus_app_requested.emit(aid)

                eye_btn.clicked.connect(_on_eye)
                h.addWidget(eye_btn)

            del_btn = QPushButton("")
            del_btn.setIcon(qta.icon("fa5s.trash", color="#F87171"))
            del_btn.setIconSize(QSize(13, 13))
            del_btn.setObjectName("SecondaryButton")
            del_btn.setStyleSheet("padding: 2px;")
            del_btn.setToolTip(f"Remove {name}")
            del_btn.setCursor(Qt.PointingHandCursor)
            del_btn.setFixedSize(30, 30)
            del_btn.clicked.connect(lambda _=False, aid=app_id, n=name: self.remove_app_requested.emit(aid, n))
            h.addWidget(del_btn)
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

        header = QLabel("●  Live Alert Notification")
        header.setObjectName("SectionTitle")
        outer.addWidget(header)

        # Empty state (centered full-width)
        self.empty_box = QFrame()
        self.empty_box.setStyleSheet(
            "background: transparent; border: 1px solid #DC2626; border-radius: 10px;"
        )
        eb_layout = QVBoxLayout(self.empty_box)
        eb_layout.setAlignment(Qt.AlignCenter)
        eb_layout.setSpacing(6)
        eb_icon = QLabel()
        eb_icon.setAlignment(Qt.AlignCenter)
        eb_icon.setStyleSheet("border: none; background: transparent;")
        import os
        if os.path.isfile("ui/no_alert.gif"):
            self._no_alert_movie = QMovie("ui/no_alert.gif")
            self._no_alert_movie.setScaledSize(QSize(90, 90))
            eb_icon.setMovie(self._no_alert_movie)
            self._no_alert_movie.start()
        else:
            eb_icon.setPixmap(qta.icon("fa5s.video", color="#94A3B8").pixmap(54, 54))
        eb_title = QLabel("No Alert Currently")
        eb_title.setObjectName("SectionTitle")
        eb_title.setAlignment(Qt.AlignCenter)
        eb_title.setStyleSheet("font-size: 16px; font-weight: 700; border: none;")
        eb_sub = QLabel("System is running normally")
        eb_sub.setAlignment(Qt.AlignCenter)
        eb_sub.setStyleSheet("color: #94A3B8; font-size: 13px; border: none;")
        eb_layout.addWidget(eb_icon)
        eb_layout.addWidget(eb_title)
        eb_layout.addWidget(eb_sub)
        outer.addWidget(self.empty_box, stretch=1)

        # Active alert state
        self.active_box = QWidget()
        body = QHBoxLayout(self.active_box)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(16)

        self.preview_lbl = QLabel("Camera Snapshot\n(No Active Alert)")
        self.preview_lbl.setObjectName("LiveAlertPreview")
        self.preview_lbl.setAlignment(Qt.AlignCenter)
        self.preview_lbl.setMinimumSize(640, 320)
        self.preview_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.preview_lbl.setCursor(Qt.PointingHandCursor)
        self.preview_lbl.mousePressEvent = self._on_preview_clicked
        body.addWidget(self.preview_lbl, stretch=3)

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
        outer.addWidget(self.active_box, stretch=1)
        self.active_box.hide()

        self._pulse_step = 0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._pulse_border)
        self._pulse_timer.start(80)

    def _pulse_border(self) -> None:
        if self.active_box.isVisible():
            self._pulse_step = (self._pulse_step + 1) % 20
            alpha = 120 + int(135 * abs(math.sin(self._pulse_step * math.pi / 10)))
            self.setStyleSheet(
                f"QFrame#LiveAlertCard {{ border: 2px solid rgba(239, 68, 68, {alpha}); border-radius: 14px; }}"
            )
        else:
            self.setStyleSheet("")

    def set_alert(self, alert) -> None:
        new_id = alert["id"] if alert else None
        old_id = self._current_alert["id"] if self._current_alert else None
        if new_id == old_id and self._current_alert is not None:
            return
        self._current_alert = alert
        if not alert:
            self.empty_box.show()
            self.active_box.hide()
            return

        self.empty_box.hide()
        self.active_box.show()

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
