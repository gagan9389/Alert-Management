LIGHT_STYLESHEET = """
QMainWindow {
    background-color: #EEF4FF;
}

QWidget#Sidebar {
    background-color: #FFFFFF;
    border-right: 1px solid #CBD5E1;
}

QLabel#BrandTitle {
    color: #1A1B23;
    font-size: 20px;
    font-weight: 700;
}

QLabel#BrandSubtitle {
    color: #64748B;
    font-size: 11px;
}

QPushButton#NavButton {
    background-color: transparent;
    color: #434655;
    border: none;
    border-radius: 8px;
    padding: 12px 16px;
    text-align: left;
    font-size: 14px;
    font-weight: 600;
}

QPushButton#NavButton:hover {
    background-color: #F1F5F9;
    color: #1A1B23;
}

QPushButton#NavButton[active="true"] {
    background-color: #0037B0;
    color: #FFFFFF;
}

QFrame#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}

QFrame#DbStatusCard {
    background-color: #ECFDF5;
    border: 1px solid #6EE7B7;
    border-radius: 8px;
}

QFrame#DbStatusCard[connected="false"] {
    background-color: #FEF2F2;
    border: 1px solid #FCA5A5;
}

QFrame#PanelCard {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 16px;
}

QLabel#SectionTitle {
    color: #1E293B;
    font-size: 16px;
    font-weight: 700;
}

QLabel#DbStatusTitle {
    color: #065F46;
    font-size: 13px;
    font-weight: 700;
}

QLabel#DbStatusSub {
    color: #047857;
    font-size: 11px;
}

QLabel#LastSyncLabel {
    color: #334155;
    font-size: 12px;
    font-weight: 600;
}

QLabel#AppStatusName {
    color: #1E293B;
    font-size: 13px;
    font-weight: 600;
}

QLabel#AppStatusFooter {
    color: #334155;
    font-size: 13px;
    font-weight: 600;
    border-top: 1px solid #E2E8F0;
    padding-top: 10px;
}

QFrame#MiniKPIBox {
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
}

QLabel#MiniKPITitle {
    font-size: 11px;
    color: #475569;
    background: transparent;
    border: none;
}

QFrame#KPICard_active {
    background-color: #FEE2E2;
    border: 1px solid #FECACA;
    border-radius: 10px;
}
QFrame#KPICard_total {
    background-color: #DBEAFE;
    border: 1px solid #BFDBFE;
    border-radius: 10px;
}
QFrame#KPICard_resolved {
    background-color: #DCFCE7;
    border: 1px solid #BBF7D0;
    border-radius: 10px;
}
QFrame#KPICard_pending {
    background-color: #EDE9FE;
    border: 1px solid #DDD6FE;
    border-radius: 10px;
}
QLabel#KPIValue_active {
    font-size: 28px;
    font-weight: 800;
    color: #BA1A1A;
}
QLabel#KPIValue_total {
    font-size: 28px;
    font-weight: 800;
    color: #0F172A;
}
QLabel#KPIValue_resolved {
    font-size: 28px;
    font-weight: 800;
    color: #047857;
}
QLabel#KPIValue_pending {
    font-size: 28px;
    font-weight: 800;
    color: #6D28D9;
}
QLabel#KPITitle {
    font-size: 13px;
    font-weight: 600;
    color: #475569;
}
QLabel#KPISubtitle {
    font-size: 11px;
    color: #64748B;
}
QFrame#LiveAlertCard {
    background-color: #FFF5F5;
    border: 1px solid #FECACA;
    border-radius: 10px;
}
QLabel#LiveAlertTitle {
    color: #DC2626;
    font-size: 17px;
    font-weight: 800;
}
QLabel#LiveAlertDetails {
    color: #334155;
    font-size: 13px;
}
QLabel#LiveAlertTime {
    color: #64748B;
    font-size: 12px;
}
QLabel#LiveAlertPreview {
    background-color: #F1F5F9;
    color: #475569;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    border: 1px solid #CBD5E1;
}

QPushButton#PrimaryButton {
    background-color: #0037B0;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #1D4ED8;
}

QPushButton#SecondaryButton {
    background-color: #E2E8F0;
    color: #1E293B;
    border: none;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#SecondaryButton:hover {
    background-color: #CBD5E1;
}

QTableWidget {
    background-color: #FFFFFF;
    border: none;
    gridline-color: #F1F5F9;
    font-size: 13px;
    color: #1E293B;
    selection-background-color: #EFF6FF;
    selection-color: #1E293B;
}

QHeaderView::section {
    background-color: #F8FAFC;
    color: #475569;
    font-weight: 700;
    font-size: 12px;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #E2E8F0;
}

QLineEdit, QComboBox, QDateEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    color: #1E293B;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #1E293B;
    selection-background-color: #DBEAFE;
    selection-color: #1E293B;
    border: 1px solid #CBD5E1;
}

QCheckBox {
    color: #1E293B;
    font-size: 13px;
}

QScrollArea#AppStatusScroll, QWidget#AppStatusContainer {
    background: transparent;
    border: none;
}
"""

DARK_STYLESHEET = """
QMainWindow {
    background-color: #080F1E;
}

QWidget#Sidebar {
    background: qlineargradient(
        x1:0, y1:0, x2:0, y2:1,
        stop:0 #101B32,
        stop:0.65 #0B1427,
        stop:1 #10234D
    );
    border-right: 1px solid #253653;
}

QLabel#BrandTitle {
    color: #F8FAFC;
    font-size: 20px;
    font-weight: 700;
}

QLabel#BrandSubtitle {
    color: #94A3B8;
    font-size: 11px;
}

QPushButton#NavButton {
    background-color: transparent;
    color: #CBD5E1;
    border: none;
    border-radius: 8px;
    padding: 12px 16px;
    text-align: left;
    font-size: 14px;
    font-weight: 600;
}

QPushButton#NavButton:hover {
    background-color: #1E293B;
    color: #FFFFFF;
}

QPushButton#NavButton[active="true"] {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 #19A6FF,
        stop:0.45 #1764FF,
        stop:1 #163BCC
    );
    border: 1px solid #4A8EFF;
    color: #FFFFFF;
}

QFrame#TopBar {
    background-color: #1E293B;
    border-bottom: 1px solid #334155;
}

QFrame#DbStatusCard {
    background-color: #064E3B;
    border: 1px solid #10B981;
    border-radius: 8px;
}

QFrame#DbStatusCard[connected="false"] {
    background-color: #7F1D1D;
    border: 1px solid #EF4444;
}

QFrame#PanelCard {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 #142d4a,
        stop:0.55 #0c1c33,
        stop:1 #171c42
    );
    border: 1px solid #286293;
    border-radius: 20px;
}

QLabel#SectionTitle {
    color: #F8FAFC;
    font-size: 16px;
    font-weight: 700;
}

QLabel#DbStatusTitle {
    color: #A7F3D0;
    font-size: 13px;
    font-weight: 700;
}

QLabel#DbStatusSub {
    color: #6EE7B7;
    font-size: 11px;
}

QLabel#LastSyncLabel {
    color: #CBD5E1;
    font-size: 12px;
    font-weight: 600;
}

QLabel#AppStatusName {
    color: #E2E8F0;
    font-size: 13px;
    font-weight: 600;
}

QLabel#AppStatusFooter {
    color: #CBD5E1;
    font-size: 13px;
    font-weight: 600;
    border-top: 1px solid #334155;
    padding-top: 10px;
}

QFrame#MiniKPIBox {
    background-color: rgba(15, 23, 42, 140);
    border: 1px solid #1E293B;
    border-radius: 10px;
}

QLabel#MiniKPITitle {
    font-size: 11px;
    color: #94A3B8;
    background: transparent;
    border: none;
}

QFrame#KPICard_active {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #30172C, stop:1 #141B30);
    border: 1px solid #673044;
    border-radius: 16px;
}
QFrame#KPICard_total {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #112E57, stop:1 #0D1A31);
    border: 1px solid #254B7E;
    border-radius: 16px;
}
QFrame#KPICard_resolved {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0B393B, stop:1 #101F2E);
    border: 1px solid #236052;
    border-radius: 16px;
}
QFrame#KPICard_pending {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #29204E, stop:1 #141A34);
    border: 1px solid #493879;
    border-radius: 16px;
}
QLabel#KPIValue_active {
    font-size: 28px;
    font-weight: 800;
    color: #F87171;
}
QLabel#KPIValue_total {
    font-size: 28px;
    font-weight: 800;
    color: #F8FAFC;
}
QLabel#KPIValue_resolved {
    font-size: 28px;
    font-weight: 800;
    color: #34D399;
}
QLabel#KPIValue_pending {
    font-size: 28px;
    font-weight: 800;
    color: #A78BFA;
}
QLabel#KPITitle {
    font-size: 13px;
    font-weight: 600;
    color: #CBD5E1;
}
QLabel#KPISubtitle {
    font-size: 11px;
    color: #94A3B8;
}
QFrame#LiveAlertCard {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1A1018, stop:1 #120E18);
    border: 1px solid #991B1B;
    border-radius: 14px;
}
QLabel#LiveAlertTitle {
    color: #F87171;
    font-size: 17px;
    font-weight: 800;
}
QLabel#LiveAlertDetails {
    color: #E2E8F0;
    font-size: 13px;
}
QLabel#LiveAlertTime {
    color: #94A3B8;
    font-size: 12px;
}
QLabel#LiveAlertPreview {
    background-color: #0F172A;
    color: #CBD5E1;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    border: 2px solid #EF4444;
}

QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #075BFF, stop:0.55 #1648FF, stop:1 #00A8FF);
    color: #FFFFFF;
    border: 1px solid #299CFF;
    border-radius: 12px;
    padding: 7px 16px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background: #168BFF;
    border: 1px solid #6AD8FF;
}

QPushButton#SecondaryButton {
    background: #12243B;
    color: #EAF4FF;
    border: 1px solid #355276;
    border-radius: 10px;
    padding: 7px 16px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#SecondaryButton:hover {
    background: #1A3657;
    border: 1px solid #43BFFF;
}

QPushButton#SecondaryButton:hover {
    background-color: #334155;
}

QTableWidget {
    background-color: #131926;
    border: none;
    gridline-color: #1E293B;
    font-size: 13px;
    color: #E2E8F0;
    selection-background-color: #1E293B;
    selection-color: #F8FAFC;
}

QHeaderView::section {
    background-color: #0E1320;
    color: #94A3B8;
    font-weight: 700;
    font-size: 11px;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #1E293B;
}

QLineEdit, QComboBox, QDateEdit, QSpinBox {
    background-color: #071222;
    border: 1px solid #294465;
    border-radius: 9px;
    padding: 7px 12px;
    font-size: 13px;
    color: #F0F6FF;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #00BFFF;
    background-color: #0A1C34;
}

QSlider::groove:horizontal {
    height: 6px;
    background: #263C5B;
    border-radius: 3px;
}

QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2355FF, stop:1 #00D5FF);
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #8BEAFF;
    border: 2px solid #009DFF;
    width: 13px;
    height: 13px;
    margin: -5px 0;
    border-radius: 8px;
}

QLabel {
    color: #E2E8F0;
}

QCheckBox {
    color: #E2E8F0;
    font-size: 13px;
}

QMessageBox {
    background-color: #0E172A;
}

QMessageBox QLabel {
    color: #F8FAFC;
}

QScrollArea#AppStatusScroll, QWidget#AppStatusContainer {
    background: transparent;
    border: none;
}
"""

PILL_COLORS = {
    "Fire": ("#FEE2E2", "#DC2626"),
    "Smoke": ("#FEF3C7", "#D97706"),
    "Intrusion": ("#FEE2E2", "#DC2626"),
    "Fence Breach": ("#FEE2E2", "#DC2626"),
    "High Crowd": ("#FEF3C7", "#D97706"),
    "Normal": ("#DCFCE7", "#16A34A"),
    "Active": ("#FEE2E2", "#DC2626"),
    "Acknowledged": ("#FEF3C7", "#D97706"),
    "Resolved": ("#DCFCE7", "#16A34A"),
}

APP_STYLESHEET = DARK_STYLESHEET
