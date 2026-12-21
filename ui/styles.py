LIGHT_STYLESHEET = """
QMainWindow {
    background-color: #F8FAFC;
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
    border: 1px solid #E2E8F0;
    border-radius: 10px;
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
    background-color: #0B0F19;
}

QWidget#Sidebar {
    background-color: #0E1320;
    border-right: 1px solid #1E293B;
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
    background-color: #1D6FE8;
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
    background-color: #131926;
    border: 1px solid #1E293B;
    border-radius: 12px;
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

QFrame#KPICard_active {
    background-color: #2A161B;
    border: 1px solid #7F1D1D;
    border-radius: 10px;
}
QFrame#KPICard_total {
    background-color: #17253B;
    border: 1px solid #1E40AF;
    border-radius: 10px;
}
QFrame#KPICard_resolved {
    background-color: #112921;
    border: 1px solid #065F46;
    border-radius: 10px;
}
QFrame#KPICard_pending {
    background-color: #221B38;
    border: 1px solid #5B21B6;
    border-radius: 10px;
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
    background-color: #24161B;
    border: 1px solid #7F1D1D;
    border-radius: 10px;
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
    background-color: #3B82F6;
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 7px 15px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #2563EB;
}

QPushButton#SecondaryButton {
    background-color: #1E293B;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 7px 15px;
    font-size: 13px;
    font-weight: 600;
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

QLineEdit, QComboBox, QDateEdit {
    background-color: #0B0F19;
    border: 1px solid #1E293B;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
    color: #F8FAFC;
}

QLabel {
    color: #E2E8F0;
}

QCheckBox {
    color: #E2E8F0;
    font-size: 13px;
}

QMessageBox QLabel {
    color: #0F172A;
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
