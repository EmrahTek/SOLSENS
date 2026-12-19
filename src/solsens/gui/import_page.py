"""Select the location and measurement files."""
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QComboBox, QCheckBox, QFileDialog, QMessageBox, QFormLayout
)
from solsens.processing.swisstopo import load_locations, search_locations

DATA = Path(__file__).resolve().parents[1] / "resources"


class ImportPage(QWidget):
    def __init__(self, start):
        super().__init__()
        self.start = start
        self.files = []
        self.places = load_locations(DATA / "AMTOVZ_CSV_WGS84.csv")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel = QWidget()
        panel.setObjectName("panel")
        panel.setFixedWidth(690)
        form = QVBoxLayout(panel)
        form.setContentsMargins(30, 26, 30, 28)
        form.setSpacing(14)
        form.addWidget(QLabel("<h2>Neue Messung</h2>"))
        files = QHBoxLayout()
        self.filename = QLabel("Keine Datei ausgewählt")
        self.filename.setTextFormat(Qt.TextFormat.PlainText)
        self.filename.setWordWrap(True)
        select = QPushButton("CSV auswählen …")
        select.clicked.connect(self.choose)
        files.addWidget(self.filename, 1)
        files.addWidget(select)
        form.addLayout(files)

        fields = QFormLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("PLZ, Ort oder Gemeinde")
        self.locations = QComboBox()
        self.locations.setMinimumContentsLength(25)
        self.locations.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.search.textChanged.connect(self.find)
        fields.addRow("Standort", self.search)
        fields.addRow("©swisstopo", self.locations)
        form.addLayout(fields)
        self.mask = QCheckBox("Auffällig schwache oder konstante Kanäle ausschliessen")
        self.mask.setChecked(True)
        form.addWidget(self.mask)
        self.submit = QPushButton("CSV importieren und auswerten")
        self.submit.setObjectName("primary")
        self.submit.clicked.connect(self.import_data)
        form.addWidget(self.submit)
        layout.addWidget(panel)

    def find(self, text):
        self.locations.clear()
        if not text.strip():
            return
        rows = search_locations(self.places, text).head(80)
        for _, row in rows.iterrows():
            label = f"{row.postal_code} {row.locality} · Gemeinde {row.municipality} ({row.canton})"
            self.locations.addItem(label, row.to_dict())

    def choose(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Messdateien", str(Path.home()), "Messdaten (*.csv *.CSV)")
        if paths:
            self.set_files([Path(p) for p in paths])

    def set_files(self, paths):
        self.files = paths
        self.search.clear()
        self.filename.setText(paths[0].name if len(paths) == 1 else f"{len(paths)} Dateien")

    def import_data(self):
        place = self.locations.currentData()
        if not self.files or not place:
            QMessageBox.information(self, "Import", "Bitte Messdatei und Standort wählen.")
            return
        options = dict(files=self.files, name=place["locality"], mask=self.mask.isChecked(),
                       latitude=place["latitude"], longitude=place["longitude"])
        self.start(options)
