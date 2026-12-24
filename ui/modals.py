from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)


class AlertDetailModal(QDialog):
    """Modal displaying full alert details and Acknowledge/Resolve actions."""

    status_changed = Signal(int, str)

    def __init__(self, alert: dict, parent=None) -> None:
        super().__init__(parent)
        self.alert = alert
        self.setWindowTitle(f"Alert #{alert['id']} — {alert['alert_type']}")
        self.setMinimumWidth(460)
        self.setStyleSheet("QDialog { background-color: #080F1E; }")

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel(f"{alert['alert_type']} ({alert['status']})")
        title.setObjectName("SectionTitle")
        title.setStyleSheet("font-size: 18px; font-weight: 700;")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("PanelCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(6)

        ts = alert["timestamp"].strftime("%d-%m-%Y %I:%M:%S %p")
        for label, val in [
            ("Time", ts),
            ("Application", alert["application"]),
            ("Camera", alert["camera"]),
            ("Details", alert["details"]),
        ]:
            row = QLabel(f"<b>{label}:</b> {val}")
            row.setWordWrap(True)
            row.setStyleSheet("font-size: 13px; color: #E2E8F0; background: transparent; border: none;")
            card_layout.addWidget(row)

        layout.addWidget(card)

        pixmap = QPixmap()
        if alert.get("snapshot_blob"):
            pixmap.loadFromData(bytes(alert["snapshot_blob"]))
        elif alert.get("snapshot_path"):
            pixmap.load(alert["snapshot_path"])
        if not pixmap.isNull():
            img_lbl = QLabel()
            img_lbl.setAlignment(Qt.AlignCenter)
            img_lbl.setPixmap(pixmap.scaled(420, 240, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            layout.addWidget(img_lbl)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        if alert["status"] == "Active":
            ack_btn = QPushButton("Acknowledge")
            ack_btn.setObjectName("SecondaryButton")
            ack_btn.clicked.connect(lambda: self._emit_status("Acknowledged"))
            btn_row.addWidget(ack_btn)

        if alert["status"] != "Resolved":
            res_btn = QPushButton("Mark Resolved")
            res_btn.setObjectName("PrimaryButton")
            res_btn.clicked.connect(lambda: self._emit_status("Resolved"))
            btn_row.addWidget(res_btn)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(close_btn)

        layout.addLayout(btn_row)

    def _emit_status(self, new_status: str) -> None:
        self.status_changed.emit(self.alert["id"], new_status)
        self.accept()


class AlertPopup(QDialog):
    """Toast-style popup for new alerts; auto-closes after duration_sec or on click."""

    mark_as_read_requested = Signal(dict)

    def __init__(self, alert: dict, duration_sec: int = 3, parent=None) -> None:
        super().__init__(parent)
        self.alert = alert
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setFixedWidth(380)
        self.setStyleSheet(
            """
            QDialog {
                background-color: #FEF2F2;
                border: 2px solid #DC2626;
                border-radius: 10px;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        is_fire = alert["alert_type"].lower() == "fire"
        title_text = "🔥 FIRE DETECTED!" if is_fire else f"⚠ {alert['alert_type']} Alert!"
        title = QLabel(title_text)
        title.setStyleSheet("color: #DC2626; font-size: 16px; font-weight: 800;")
        layout.addWidget(title)

        details = QLabel(alert["details"])
        details.setWordWrap(True)
        details.setStyleSheet("color: #1E293B; font-size: 13px; font-weight: 600;")
        layout.addWidget(details)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        read_btn = QPushButton("Mark as Read")
        read_btn.setObjectName("PrimaryButton")
        read_btn.setCursor(Qt.PointingHandCursor)
        read_btn.clicked.connect(self._on_mark_read)
        btn_row.addWidget(read_btn)
        layout.addLayout(btn_row)

        if duration_sec > 0:
            QTimer.singleShot(duration_sec * 1000, self.close)

        self.setWindowOpacity(0.0)
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(220)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._fade_anim.start()

    def mousePressEvent(self, event) -> None:
        self.close()
        super().mousePressEvent(event)

    def _on_mark_read(self) -> None:
        self.mark_as_read_requested.emit(self.alert)
        try:
            self.close()
        except RuntimeError:
            pass


class ImagePreviewModal(QDialog):
    """Modal for viewing a detection snapshot in large size."""

    mark_as_read_requested = Signal(dict)

    def __init__(self, image_path: str, title_text: str = "Detection Image", alert: dict = None, parent=None) -> None:
        super().__init__(parent)
        self.alert = alert
        self.setWindowTitle(title_text)
        self.setMinimumSize(780, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        img_lbl = QLabel()
        img_lbl.setAlignment(Qt.AlignCenter)
        pixmap = QPixmap(image_path)
        if not pixmap.isNull():
            img_lbl.setPixmap(pixmap.scaled(760, 460, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            img_lbl.setText("Image not found.")
        layout.addWidget(img_lbl, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        if self.alert and self.alert.get("status") == "Active":
            read_btn = QPushButton("Mark as Read")
            read_btn.setObjectName("PrimaryButton")
            read_btn.setCursor(Qt.PointingHandCursor)
            read_btn.clicked.connect(self._on_mark_read)
            btn_row.addWidget(read_btn)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    def _on_mark_read(self) -> None:
        if self.alert:
            self.mark_as_read_requested.emit(self.alert)
        self.accept()


class ConfirmMarkReadModal(QDialog):
    """Confirmation dialog with a Reason / Action Taken text box."""

    def __init__(self, message: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Confirm Mark as Read")
        self.setMinimumWidth(420)
        self.reason_text = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        msg_lbl = QLabel(message)
        msg_lbl.setWordWrap(True)
        msg_lbl.setStyleSheet("font-size: 14px; font-weight: 600;")
        layout.addWidget(msg_lbl)

        reason_lbl = QLabel("Reason / Action Taken:")
        reason_lbl.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(reason_lbl)

        self.reason_input = QTextEdit()
        self.reason_input.setPlaceholderText("Enter reason or action taken (optional)...")
        self.reason_input.setFixedHeight(80)
        layout.addWidget(self.reason_input)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("No")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self.reject)
        yes_btn = QPushButton("Yes")
        yes_btn.setObjectName("PrimaryButton")
        yes_btn.clicked.connect(self._on_yes)
        btn_row.addWidget(yes_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _on_yes(self) -> None:
        self.reason_text = self.reason_input.toPlainText().strip()
        self.accept()


class AddApplicationModal(QDialog):
    """Modal to add a new detection application with its database and .exe path."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add Application")
        self.setMinimumWidth(460)
        self.setStyleSheet("QDialog { background-color: #080F1E; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel("Add New Application")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        layout.addWidget(QLabel("Application Name"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Crowd Detection")
        layout.addWidget(self.name_input)

        layout.addWidget(QLabel("Database Name"))
        self.db_input = QLineEdit()
        self.db_input.setPlaceholderText("e.g., talabira_crowd_detection")
        layout.addWidget(self.db_input)

        layout.addWidget(QLabel("Application Executable (.exe) Path"))
        exe_row = QHBoxLayout()
        self.exe_input = QLineEdit()
        self.exe_input.setPlaceholderText("Select .exe file...")
        browse_btn = QPushButton("Browse")
        browse_btn.setObjectName("SecondaryButton")
        browse_btn.setCursor(Qt.PointingHandCursor)
        browse_btn.clicked.connect(self._browse_exe)
        exe_row.addWidget(self.exe_input, stretch=1)
        exe_row.addWidget(browse_btn)
        layout.addLayout(exe_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self.reject)
        add_btn = QPushButton("Add Application")
        add_btn.setObjectName("PrimaryButton")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self.accept)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(add_btn)
        layout.addLayout(btn_row)

    def _browse_exe(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Application Executable", "", "Executables (*.exe);;All Files (*)"
        )
        if path:
            self.exe_input.setText(path)

    def get_values(self):
        return (
            self.name_input.text().strip(),
            self.db_input.text().strip(),
            self.exe_input.text().strip(),
        )
