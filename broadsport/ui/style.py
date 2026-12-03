"""Aspeto da interface (tema escuro). Mude as cores aqui."""

ACCENT = "#D4FF3A"
BG = "#11151C"
PANEL = "#1A202B"
PANEL_2 = "#232B38"
TEXT = "#E8EDF4"
MUTED = "#8A97AA"
ON_AIR = "#E5383B"

QSS = f"""
* {{ font-family: "Segoe UI", "Inter", "DejaVu Sans"; font-size: 13px; color: {TEXT}; }}
QMainWindow, QWidget#Page, QDialog {{ background: {BG}; }}
QGroupBox {{ background: {PANEL}; border: 1px solid #2A3342; border-radius: 8px; margin-top: 18px;
             padding: 12px 10px 10px 10px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; color: {MUTED}; }}
QLabel#H1 {{ font-size: 28px; font-weight: 700; }}
QLabel#H2 {{ font-size: 18px; font-weight: 600; }}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#Score {{ font-size: 26px; font-weight: 700; font-family: "Bahnschrift", "Segoe UI"; }}
QLabel#Status {{ color: {ACCENT}; font-weight: 700; font-size: 16px; }}
QPushButton {{ background: {PANEL_2}; border: 1px solid #334055; border-radius: 6px; padding: 7px 12px; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:pressed {{ background: #2C3646; }}
QPushButton:disabled {{ color: #556070; border-color: #2A3342; }}
QPushButton#Primary {{ background: {ACCENT}; color: #0B1F3A; font-weight: 700; border: none; }}
QPushButton#Primary:hover {{ background: #E2FF70; }}
QPushButton#Big {{ font-size: 20px; font-weight: 700; padding: 18px; }}
QPushButton#OnAir {{ background: {ON_AIR}; border-color: {ON_AIR}; font-weight: 700; }}
QPushButton#Danger {{ background: #5A1E22; border-color: {ON_AIR}; }}
QPushButton:checked {{ background: #3A4A1A; border-color: {ACCENT}; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit, QDateEdit {{
    background: #0E1218; border: 1px solid #2E3848; border-radius: 5px; padding: 5px 7px; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {PANEL}; selection-background-color: #2E3B52; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: {PANEL}; padding: 9px 18px; border-top-left-radius: 6px; border-top-right-radius: 6px;
                margin-right: 2px; color: {MUTED}; }}
QTabBar::tab:selected {{ background: {PANEL_2}; color: {TEXT}; }}
QTableWidget, QListWidget, QTreeWidget {{ background: #0E1218; border: 1px solid #2A3342; gridline-color: #232B38;
    alternate-background-color: #141A23; }}
QHeaderView::section {{ background: {PANEL_2}; border: none; padding: 6px; color: {MUTED}; }}
QScrollArea {{ border: none; background: transparent; }}
QListWidget#SettingsNav, QTreeWidget#HelpNav {{ background: {PANEL}; border: none; border-right: 1px solid #232B38;
    padding: 14px 8px; font-size: 14px; outline: 0; }}
QListWidget#SettingsNav::item, QTreeWidget#HelpNav::item {{ padding: 9px 12px; border-radius: 6px; margin: 1px 0; }}
QListWidget#SettingsNav::item:selected, QTreeWidget#HelpNav::item:selected {{ background: {PANEL_2}; color: {ACCENT}; }}
QListWidget#SettingsNav::item:hover:!selected, QTreeWidget#HelpNav::item:hover:!selected {{ background: #1F2734; }}
QStackedWidget#SettingsBody {{ background: {BG}; }}
QTreeWidget#HelpNav {{ show-decoration-selected: 0; }}
QTreeWidget#HelpNav::branch {{ background: transparent; }}
QTreeWidget#HelpNav::branch:selected {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{ background: #2E3848; border-radius: 4px; min-height: 30px; min-width: 30px; }}
QScrollBar::handle:hover {{ background: #3D4A5E; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QTextBrowser#NewsView, QTextBrowser#HelpView {{ background: {BG}; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QStatusBar {{ background: #0B0E13; color: {MUTED}; }}
QMenuBar {{ background: #0B0E13; }} QMenuBar::item:selected {{ background: {PANEL_2}; }}
QMenu {{ background: {PANEL}; border: 1px solid #2A3342; }} QMenu::item:selected {{ background: #2E3B52; }}
QProgressBar {{ background: #0E1218; border: 1px solid #2E3848; border-radius: 5px; text-align: center; height: 18px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}
QFrame#Card {{ background: {PANEL}; border: 1px solid #2A3342; border-radius: 12px; }}
QFrame#Card:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; }}
"""
