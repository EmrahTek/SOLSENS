"""Application controls and menus."""
from PyQt6.QtCore import Qt, QLocale
from PyQt6.QtGui import QPalette, QColor
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QComboBox, QDateEdit, QSpinBox, QPushButton,
    QMenu, QSlider, QCheckBox, QButtonGroup
)

from solsens.plots.advanced import PAGES
from solsens.analysis import COMPASS, channel_label

STYLE = """
QMainWindow, QStackedWidget { background: #f4f5f6; }
QWidget { color: #151515; font-size: 14px; }
QWidget#panel { background: white; border: 1px solid #ccd8db; }
QLabel#brand { font-size: 21px; font-weight: bold; color: #000000; }
QAbstractItemView, QComboBox QAbstractItemView, QToolTip {
    color: black; background: white; selection-background-color: #465568;
    selection-color: white; alternate-background-color: #f5f6f8;
}
QCheckBox::indicator { width: 16px; height: 16px; }
QMenu::item:disabled, QDateEdit:disabled { color: #656565; }
QSpinBox { min-height: 29px; min-width: 66px; }
QPushButton, QComboBox, QDateEdit, QLineEdit {
    border: 1px solid #b5bac1; border-radius: 3px; background: white;
    padding: 5px 9px; min-height: 19px;
}
QPushButton:hover { border-color: #465568; }
QPushButton:checked, QPushButton#primary { background: #465568; color: white; }
QPushButton:disabled { color: #889595; }
QPushButton::menu-indicator { subcontrol-position: right center; right: 5px; }
QMenu { background: white; border: 1px solid #bacbcd; }
QMenu::item { padding: 7px 28px 7px 12px; }
QMenu::item:selected { color: white; background: #465568; }
QSlider::groove:horizontal { height: 5px; background: #c6d3d7; }
QSlider::sub-page:horizontal { background: #465568; }
QSlider::handle:horizontal { background: #465568; width: 15px; margin: -5px 0; border-radius: 7px; }
"""


def set_style(app):
    """Use a light palette even when the desktop uses a dark theme."""
    if hasattr(app.styleHints(), "setColorScheme"):
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    palette = app.style().standardPalette()
    role = QPalette.ColorRole
    for item in [role.Base, role.Button, role.ToolTipBase, role.HighlightedText]:
        palette.setColor(item, QColor("white"))
    for item in [role.Text, role.ButtonText, role.WindowText, role.ToolTipText]:
        palette.setColor(item, QColor("black"))
    palette.setColor(role.Window, QColor("#f4f5f6"))
    palette.setColor(role.Highlight, QColor("#465568"))
    palette.setColor(role.PlaceholderText, QColor("#616161"))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


def combo(items):
    box = QComboBox()
    box.addItems(items)
    return box


def angle_box(maximum):
    box = QSpinBox()
    box.setRange(0, maximum)
    box.setSingleStep(5)
    box.setSuffix("°")
    box.setKeyboardTracking(False)
    return box


def menu_button(title):
    button = QPushButton(title + "    ")
    button.setMenu(QMenu(button))
    return button


def navigation(window):
    bar = QHBoxLayout()
    brand = QLabel("SOLSENS")
    brand.setObjectName("brand")
    window.home = QPushButton("Übersicht")
    window.home.setCheckable(True)
    window.home.clicked.connect(lambda: window.open_page("Übersicht"))
    window.more = menu_button("Erweitert")
    for category, pages in PAGES.items():
        menu = window.more.menu()
        if len(pages) > 1:
            menu = menu.addMenu(category)
        for page in pages:
            action = menu.addAction(page)
            action.triggered.connect(lambda checked, p=page: window.open_page(p))
    window.place = QLabel()
    window.back = QPushButton("Zurück")
    window.back.clicked.connect(window.show_analysis)
    window.import_button = QPushButton("CSV importieren")
    window.import_button.clicked.connect(window.show_import)
    bar.addWidget(brand)
    bar.addSpacing(18)
    bar.addWidget(window.home)
    bar.addWidget(window.more)
    bar.addStretch()
    for control in [window.place, window.back, window.import_button]:
        bar.addWidget(control)
    return bar


def filters(window):
    row = QHBoxLayout()
    window.date = QDateEdit()
    window.date.setCalendarPopup(True)
    window.date.setLocale(QLocale("de_CH"))
    window.date.setDisplayFormat("dd.MM.yyyy")
    window.days = combo(["1 Tag", "3 Tage", "7 Tage", "Gesamte Messung"])
    window.res = combo(["10 s", "1 min", "5 min"])
    window.res.setCurrentIndex(2)
    window.date.dateChanged.connect(window.period_changed)
    window.days.currentIndexChanged.connect(window.period_changed)
    window.res.currentIndexChanged.connect(window.resolution_changed)
    window.az = angle_box(355)
    window.az.setWrapping(True)
    window.az.setValue(180)
    window.tilt = angle_box(90)
    window.tilt.setValue(45)
    window.az.valueChanged.connect(window.angle_changed)
    window.tilt.valueChanged.connect(window.angle_changed)
    window.mode = QButtonGroup(window)
    window.now = QPushButton("Momentan")
    window.sum = QPushButton("Kumuliert")
    for button in [window.now, window.sum]:
        button.setCheckable(True)
        window.mode.addButton(button)
        button.clicked.connect(window.build)
    window.now.setChecked(True)
    window.others = QCheckBox("Alle Sensoren")
    window.others.toggled.connect(window.build)
    for widget in [window.date, window.days, window.res]:
        row.addWidget(widget)
    row.addStretch()
    window.angle_fields = [QLabel("Azimut"), window.az, QLabel("Neigung"), window.tilt]
    window.channel_title = QLabel("Messkanal")
    window.channel_box = combo([channel_label(i) for i in range(17)])
    window.channel_box.currentIndexChanged.connect(window.select_channel)
    window.direction_title = QLabel("Ausrichtung")
    window.direction_box = combo([f"{name}  {i*45}°" for i, name in enumerate(COMPASS)])
    window.direction_box.currentIndexChanged.connect(window.select_direction)
    for widget in window.angle_fields:
        row.addWidget(widget)
    for widget in [window.channel_title, window.channel_box, window.direction_title,
                   window.direction_box, window.others, window.now, window.sum]:
        row.addWidget(widget)
    return row


def timeline(window):
    row = QHBoxLayout()
    window.play = QPushButton("Start")
    window.play.setMinimumWidth(76)
    window.play.clicked.connect(window.toggle_play)
    window.slider = QSlider(Qt.Orientation.Horizontal)
    window.slider.valueChanged.connect(window.refresh)
    window.slider.sliderPressed.connect(window.stop)
    window.stamp = QLabel()
    window.stamp.setMinimumWidth(211)
    row.addWidget(window.play)
    row.addWidget(window.slider, 1)
    row.addWidget(window.stamp)
    return row
