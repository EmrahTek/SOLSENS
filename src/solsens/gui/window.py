"""Manage the main window, plots and shared timeline."""
from pathlib import Path
import numpy as np
import pandas as pd

from PyQt6.QtCore import QThread, QTimer, QDate, QStandardPaths
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QStackedWidget,
    QLabel, QMessageBox, QSizePolicy, QProgressBar
)
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

from solsens.gui import controls
from solsens.analysis import load_site, select_period
from solsens.gui.import_page import ImportPage
from solsens.plots.overview import Overview
from solsens.plots.advanced import Advanced
from solsens.plots.charts import time_x
from solsens.logger import setup_logger
from solsens.modelling.tilt_analysis import analyze_tilt


PERIODS = [1, 3, 7, 0]  # 0 selects the entire recording.


class Worker(QThread):
    """Perform calculations in the background. Keep Qt and Matplotlib on the main thread."""

    def __init__(self, task, log):
        super().__init__()
        self.task = task
        self.log = log
        self.error = ""

    def run(self):
        try:
            self.result = self.task()
        except Exception as error:
            self.log.exception("Analysis failed")
            self.error = str(error) or type(error).__name__


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SOLSENS · Messauswertung")
        self.resize(1260, 875)
        self.setMinimumSize(1040, 710)
        path = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
        self.log = setup_logger(Path(path) / "logs")
        self.data = None
        self.worker = None
        self.camera = (26, -78, 0)
        self.page = "Übersicht"
        self.press = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.change_period)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 12, 16, 10)
        layout.setSpacing(9)
        layout.addLayout(controls.navigation(self))
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)
        self.inputs = ImportPage(self.import_data)
        self.pages.addWidget(self.inputs)
        self.analysis = QWidget()
        self.pages.addWidget(self.analysis)
        view = QVBoxLayout(self.analysis)
        view.setContentsMargins(0, 0, 0, 0)
        view.addLayout(controls.filters(self))
        self.figure = Figure(figsize=(10, 6), dpi=100)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.canvas.mpl_connect("button_press_event", self.pressed)
        self.canvas.mpl_connect("button_release_event", self.released)
        view.addWidget(self.canvas, 1)
        view.addLayout(controls.timeline(self))
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setStyleSheet("font-size: 12px")
        view.addWidget(self.info)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setMaximumHeight(5)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.show_import()

    def show_import(self):
        self.stop()
        self.debounce.stop()
        if self.data:
            self.set_dates()
        self.pages.setCurrentWidget(self.inputs)
        self.place.setText("Neue Messung")
        self.back.setVisible(self.data is not None)
        for item in [self.home, self.more, self.import_button]:
            item.hide()

    def show_analysis(self):
        self.pages.setCurrentWidget(self.analysis)
        self.back.hide()
        for item in [self.home, self.more, self.import_button]:
            item.show()
        site = self.data.site
        self.place.setText(site["name"] + " · Messung")
        source = ", ".join(path.name for path in site["files"])
        self.place.setToolTip(f"{source}\nswisstopo · {site['latitude']:.5f}° N, {site['longitude']:.5f}° O")

    def run_task(self, message, task, done):
        if self.worker is not None:
            return
        self.stop()
        self.centralWidget().setEnabled(False)
        self.statusBar().show()
        self.statusBar().showMessage(message)
        self.progress.show()
        self.done = done
        self.worker = Worker(task, self.log)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def finished(self):
        job = self.worker
        self.worker = None
        self.centralWidget().setEnabled(True)
        self.progress.hide()
        self.statusBar().clearMessage()
        self.statusBar().hide()
        job.deleteLater()
        if job.error:
            QMessageBox.warning(self, "Auswertung nicht möglich", job.error)
            if self.data is not None:
                self.set_dates()
            return
        self.done(job.result)

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.statusBar().showMessage("Bitte Berechnung vor dem Schliessen abwarten.")
        else:
            self.stop()
            event.accept()

    def import_data(self, options):
        def read():
            site = load_site(options, self.log)
            return select_period(site, options["start"], options["days"], "5min")
        self.run_task("Messung prüfen und auswerten …", read, self.loaded)

    def loaded(self, data):
        self.show_data(data, new=True)

    def set_dates(self):
        options = self.data.site
        day = self.data.times[0].date()
        self.date.blockSignals(True)
        self.date.setDateRange(QDate(options["first"]), QDate(options["last"]))
        self.date.setDate(QDate(day))
        self.date.setEnabled(self.day_count != 0)
        self.date.blockSignals(False)
        self.days.blockSignals(True)
        self.days.setCurrentIndex(PERIODS.index(self.day_count))
        self.days.blockSignals(False)

    def show_data(self, data, new=False):
        self.data = data
        self.clock = data.clock
        self.day_count = data.site["days"] if new else PERIODS[self.days.currentIndex()]
        self.set_dates()
        if new:
            self.page = "Übersicht"
            self.now.setChecked(True)
            self.res.blockSignals(True)
            self.res.setCurrentIndex(2)
            self.res.blockSignals(False)
            self.set_angles(180, 45)
            self.camera = (26, -78, 0)
            self.others.blockSignals(True)
            self.others.setChecked(False)
            self.others.blockSignals(False)
            self.chart = None
        self.show_analysis()
        self.show_coverage()
        self.set_slider()
        self.open_page(self.page)

    def show_coverage(self):
        data = self.data
        text = "Datenabdeckung im Messzeitraum   –"
        if data.coverage is not None:
            text = f"Datenabdeckung im Messzeitraum   {data.coverage:.1f} %"
        warnings = ["Check weak response", "Check constant signal", "No valid data"]
        problem = data.channels["status"].isin(warnings)
        problem |= data.channels["fault_samples"].gt(0)
        if problem.any():
            text += "      Sensor prüfen   " + ", ".join(data.channels.index[problem])
        self.info.setText(text)
        self.info.setToolTip(f"{data.received} von {data.expected} Zeitstempeln im Messzeitraum")

    def period_changed(self):
        self.stop()
        self.debounce.start(300)

    def resolution(self):
        return ["10s", "1min", "5min"][self.res.currentIndex()]

    def change_period(self):
        if self.worker is not None:
            self.debounce.start(300)
            return
        days = PERIODS[self.days.currentIndex()]
        date = self.date.date().toPyDate()
        resolution = self.resolution()
        dataset = self.data.site, self.data.result, self.data.light, self.data.solar
        self.run_task("Zeitraum berechnen …",
                      lambda: select_period(dataset, date, days, resolution), self.show_data)

    def resolution_changed(self):
        self.stop()
        self.clock.set_resolution(self.resolution())
        self.data.set_bins()
        self.set_slider()
        self.open_page(self.page)

    def set_slider(self):
        self.slider.blockSignals(True)
        self.slider.setRange(0, self.clock.last)
        self.slider.setValue(self.clock.position)
        self.slider.blockSignals(False)
        self.x = time_x(self.data.times)
        self.angles_key = None
        self.angles = None

    def open_page(self, page):
        self.stop()
        self.page = page
        self.home.setChecked(page == "Übersicht")
        self.more.setText(("Erweitert" if page == "Übersicht" else page) + "    ")
        for widget in (self.now, self.sum):
            widget.setVisible(page in ("Übersicht", "Polarprofil"))
        self.others.setVisible(page == "Übersicht")
        for widget in self.angle_fields:
            widget.setVisible(page == "Übersicht")

        use_channel = page in ("Tagesprofil", "Dunkelsignal")
        self.channel_title.setVisible(use_channel)
        self.channel_box.setVisible(use_channel)
        if use_channel:
            name = self.data.channel(self.az.value(), self.tilt.value())
            if name is None:
                direction = round(self.az.value() / 45) % 8
                ring = 1 if self.tilt.value() < 68 else 9
                name = f"ch{ring + direction:02d}"
            self.channel_box.blockSignals(True)
            self.channel_box.setCurrentIndex(int(name[2:]))
            self.channel_box.blockSignals(False)
            self.set_channel_angles(self.channel_box.currentIndex())

        use_direction = page.startswith("Neigung")
        self.direction_title.setVisible(use_direction)
        self.direction_box.setVisible(use_direction)
        if use_direction:
            index = round(self.az.value() / 45) % 8
            self.direction_box.blockSignals(True)
            self.direction_box.setCurrentIndex(index)
            self.direction_box.blockSignals(False)
            self.set_angles(45 * index, self.tilt.value())
        self.slider.setEnabled(page != "Datenqualität")
        self.play.setEnabled(page != "Datenqualität" and self.clock.last > 0)
        self.build()

    def set_angles(self, az, tilt):
        for box, value in [(self.az, az), (self.tilt, tilt)]:
            box.blockSignals(True)
            box.setValue(int(value))
            box.blockSignals(False)

    def set_channel_angles(self, index):
        self.set_angles(self.data.angles[index], self.data.tilts[index])

    def select_channel(self, index):
        self.set_channel_angles(index)
        self.build()

    def select_direction(self, index):
        self.set_angles(index * 45, self.tilt.value())
        self.build()

    def angle_changed(self):
        self.set_angles(round(self.az.value()/5)*5 % 360, round(self.tilt.value()/5)*5)
        self.build()

    def build(self):
        self.stop()
        az = self.az.value()
        tilt = self.tilt.value()
        if self.page == "Neigung · 3D" and self.angles_key != az and len(self.clock.raw) > 1:
            self.run_task("Neigungsprofile berechnen …",
                          lambda: analyze_tilt(self.data.period, self.clock.models,
                                               az, self.clock.resolution), self.show_tilt)
            return
        if isinstance(getattr(self, "chart", None), Overview):
            camera = self.chart.dome
            self.camera = camera.elev, camera.azim, camera.roll
        self.figure.clear()
        self.figure.set_layout_engine("none")
        if self.page == "Übersicht":
            self.chart = Overview(self.figure, self.data, az, tilt,
                                  self.sum.isChecked(), self.others.isChecked())
            self.chart.dome.view_init(*self.camera)
        else:
            self.chart = Advanced(self.figure, self.data, self.page, az, tilt,
                                  self.sum.isChecked(), getattr(self, "angles", None))
        self.refresh(self.slider.value())

    def show_tilt(self, angles):
        self.angles = angles
        self.angles_key = angles["azimuth"]
        self.build()

    def refresh(self, index):
        frame = self.clock.frame(index)
        self.chart.update(frame)
        self.stamp.setText(frame["time"].strftime("%d.%m.%Y   %H:%M:%S %Z"))
        self.canvas.draw_idle()

    def stop(self):
        self.timer.stop()
        self.play.setText("Start")
        if self.data:
            self.clock.pause()

    def toggle_play(self):
        if self.timer.isActive():
            self.stop()
        else:
            self.clock.play()
            self.slider.setValue(self.clock.position)
            self.play.setText("Pause")
            self.timer.start(450)

    def advance(self):
        self.slider.setValue(self.clock.tick())
        if not self.clock.playing:
            self.stop()

    def pressed(self, event):
        self.press = (event.x, event.y)

    def released(self, event):
        if event.button != 1 or self.press is None or self.worker is not None:
            return
        if np.hypot(event.x-self.press[0], event.y-self.press[1]) > 5:
            return
        chart = self.chart
        channel = None
        if self.page == "Übersicht":
            if event.inaxes != chart.trace:
                angles = chart.pick_angle(event)
                if angles is not None:
                    self.stop()
                    self.set_angles(*angles)
                    self.build()
                return
        elif self.page == "Polarprofil":
            index = chart.pick_sensor(event)
            if index is not None:
                self.set_channel_angles(index)
                self.open_page("Übersicht")
            return
        elif event.inaxes is None or event.inaxes not in chart.axes:
            return
        self.stop()
        index = int(np.abs(self.x - event.xdata).argmin())
        if self.page == "Übersicht":
            channel = chart.pick_trace(event, index)
        elif self.page == "Heatmap":
            cell = np.searchsorted(chart.heat_edges, event.xdata, side="right") - 1
            index = int(np.clip(cell, 0, self.clock.last))
            channel = self.data.channels.index[int(np.clip(round(event.ydata), 0, 16))]
        self.slider.setValue(index)
        if channel:
            row = self.data.channels.loc[channel]
            self.set_angles(0 if pd.isna(row.azimuth_deg) else row.azimuth_deg, row.tilt_deg)
            self.build()
