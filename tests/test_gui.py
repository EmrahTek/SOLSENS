"""Exercise the Qt window, timeline and Matplotlib interactions."""
import os
import time
import unittest
from tempfile import TemporaryDirectory
from copy import deepcopy
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import numpy as np
from matplotlib.backend_bases import MouseEvent
from mpl_toolkits.mplot3d import proj3d

from PyQt6.QtWidgets import QApplication
from recording import write_recording
from solsens.plots.advanced import AXIS_LABELS, MOVEMENT_NOTE
from solsens.gui.window import Window, controls
from solsens.analysis import load_site, select_period
from solsens.plots.overview import xyz, CMAP


def click(window, point):
    for event in ["button_press_event", "button_release_event"]:
        mouse = MouseEvent(event, window.canvas, *point, button=1)
        window.canvas.callbacks.process(event, mouse)
    window.canvas.draw()


class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        controls.set_style(cls.app)
        cls.window = Window()
        cls.window.show()
        cls.app.processEvents()
        form = cls.window.inputs
        options = {}
        form.start = options.update
        temporary = TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        sample = Path(temporary.name) / "week.csv"
        write_recording(sample)
        cls.original = sample.read_bytes()
        form.set_files([sample])
        form.search.setText("7302")
        form.import_data()
        site = load_site(options, cls.window.log)
        data = select_period(site, options["start"], 7, "5min")
        options["days"] = 7
        cls.window.loaded(data)
        cls.after_import = sample.read_bytes()
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        for handler in cls.window.log.handlers[:]:
            handler.close()
            cls.window.log.removeHandler(handler)

    def setUp(self):
        w = self.window
        w.set_angles(180, 45)
        w.now.setChecked(True)
        w.open_page("Übersicht")
        w.res.setCurrentIndex(2)
        w.slider.setValue(145)
        w.canvas.draw()

    def test_free_angles(self):
        """Pick intermediate angles before and after rotating the camera."""
        w = self.window
        before = deepcopy(w.data.comparison)
        for az, tilt, camera in [
            (165, 60, (26, -78, 0)), (210, 75, (26, -78, 0)),
            (95, 25, (26, -78, 0)), (315, 60, (40, 130, 12)),
            (20, 65, (48, 70, -18))
        ]:
            ax = w.chart.dome
            ax.view_init(*camera)
            w.canvas.draw()
            x, y, _ = proj3d.proj_transform(*xyz(az, tilt), ax.get_proj())
            click(w, ax.transData.transform([x, y]))
            self.assertEqual((w.az.value(), w.tilt.value()), (az, tilt))
            self.assertIsNone(w.chart.channel)
            self.assertEqual(w.chart.dome.roll, camera[2])
            self.assertAlmostEqual(w.chart.curve.iloc[145], w.clock.frame()["instant"]["grid"].loc[tilt, az])
            actual = w.chart.artists[-1].get_offsets()[0]
            np.testing.assert_allclose(actual, [np.deg2rad(az), tilt])
            self.assertEqual(before, w.data.comparison)
        # A click outside the dome must not change the selection.
        ax = w.chart.dome
        click(w, ax.transAxes.transform([.02, .02]))
        self.assertEqual((w.az.value(), w.tilt.value()), (20, 65))
        w.chart.dome.view_init(26, -78)

    def test_map_and_inputs(self):
        w = self.window
        click(w, w.chart.map.transData.transform([np.deg2rad(165), 60]))
        self.assertEqual((w.az.value(), w.tilt.value()), (165, 60))
        w.az.setValue(210)
        w.tilt.setValue(75)
        w.canvas.draw()
        self.assertEqual((w.chart.az, w.chart.tilt), (210, 75))
        np.testing.assert_allclose(w.chart.artists[-1].get_offsets()[0], [np.deg2rad(210), 75])
        w.sum.click()
        w.slider.setValue(w.clock.last)
        self.assertAlmostEqual(w.chart.curve.iloc[-1], w.data.final["grid"].loc[75, 210])
        self.assertEqual(w.chart.unit, "kWh/m²")

    def test_integration_gap(self):
        """Never integrate across a gap."""
        data = self.window.data
        values = data.period["irradiance"]["ch05"].copy()
        values[:] = np.nan
        values.iloc[:5] = [-2, 4, np.nan, 100, 300]
        _, total = data.summarize(values)
        # Two intervals at 1 and 200 W/m², retaining the negative reading.
        self.assertAlmostEqual(total.iloc[-1], (1 + 200) * 10 / 3600000)
        self.assertEqual(values.iloc[0], -2)

    def test_scale_and_measurements(self):
        w = self.window
        self.assertEqual(CMAP.name, "inferno")
        norm = w.chart.norm
        original = w.data.measured
        self.assertTrue((original < 0).any().any())
        np.testing.assert_allclose(w.chart.readings, np.maximum(0, original), equal_nan=True)
        self.assertTrue(w.chart.readings.isna().equals(original.isna()))
        positive = original.gt(0) & original.lt(20)
        self.assertTrue(positive.any().any())
        self.assertTrue(w.chart.readings.where(positive).equals(original.where(positive)))
        w.slider.setValue(12)
        self.assertIs(norm, w.chart.norm)
        self.assertEqual(norm.vmin, 0)
        self.assertEqual(w.chart.trace.get_ylim()[0], 0)
        self.assertTrue(np.all(np.array(CMAP(norm(.02))[:3]) < .05))
        best = w.data.comparison["measured"]
        self.assertEqual(best["channel"], "ch05")
        self.assertAlmostEqual(best["peak_w_m2"], w.data.light["corrected"]["ch05"].max())

    def test_week(self):
        d = self.window.data
        self.assertEqual(self.original, self.after_import)
        self.assertEqual(d.site["name"], "Landquart")
        self.assertEqual(d.received, 60480)
        self.assertEqual(d.coverage, 100)
        self.assertEqual(len(d.times), 2016)
        self.assertEqual(d.channels.loc["ch03", "fault_samples"], 0)
        estimated = d.comparison["estimated"]
        self.assertAlmostEqual(estimated["kwh_m2"], d.final["maximum"])
        surface = d.model_series(estimated["azimuth"], estimated["tilt"])
        self.assertAlmostEqual(estimated["peak_w_m2"], surface.max())
        self.assertEqual(d.recorded[0].strftime("%d.%m.%Y %H:%M:%S"), "01.12.2026 00:00:00")
        self.assertEqual(d.recorded[-1].strftime("%d.%m.%Y %H:%M:%S"), "07.12.2026 23:59:50")

    def test_night(self):
        w = self.window
        w.slider.setValue(12)
        self.assertIsNone(w.clock.frame()["instant"])
        self.assertIn("Sektor", w.chart.caption.get_text())
        self.assertTrue(np.isfinite(w.chart.lines["ch05"].iloc[12]))
        self.assertTrue(np.isnan(w.chart.curve.iloc[12]))
        self.assertEqual(w.data.coverage, 100)

    def test_angles_and_time(self):
        w = self.window
        click(w, w.chart.map.transData.transform([np.deg2rad(135), 45]))
        self.assertEqual(w.chart.channel, "ch04")
        dome = w.chart.dome
        x, y, _ = proj3d.proj_transform(*w.chart.points, dome.get_proj())
        click(w, dome.transData.transform([x[5], y[5]]))
        self.assertEqual(w.chart.channel, "ch05")
        i = 151
        point = w.chart.trace.transData.transform([w.x[i], w.chart.curve.iloc[i]])
        click(w, point)
        self.assertEqual(w.clock.position, i)

    def test_resolutions(self):
        w = self.window
        before = deepcopy(w.data.comparison)
        for resolution in [0, 1, 2]:
            w.res.setCurrentIndex(resolution)
            for button, key in [(w.now, "instant"), (w.sum, "cumulative")]:
                button.click()
                frame = w.clock.frame()
                grid = frame[key]["grid"]
                self.assertAlmostEqual(w.chart.curve.iloc[frame["index"]], grid.loc[45, 180])
                self.assertEqual(before, w.data.comparison)

    def test_channels(self):
        w = self.window
        w.open_page("Heatmap")
        w.canvas.draw()
        t = w.chart.heat_edges[123] + 1 / 86400
        click(w, w.chart.axes[0].transData.transform([t, 3]))
        self.assertEqual(w.clock.position, 123)
        w.open_page("Tagesprofil")
        self.assertEqual(w.channel_box.currentIndex(), 3)
        w.open_page("Dunkelsignal")
        w.channel_box.setCurrentIndex(12)
        self.assertEqual(w.chart.axes[0].lines[0].get_label(), "Südost · 90°")
        self.assertEqual(w.chart.axes[0].get_ylabel(), "Bestrahlungsstärke-Äquivalent [W/m²]")
        self.assertEqual(w.chart.axes[0].get_title(loc="left"), "Dunkelsignal")
        self.assertTrue(np.isnan(w.chart.axes[0].lines[0].get_ydata()[145]))
        w.open_page("Neigung · 2D")
        self.assertEqual(len(w.chart.axes[0].get_legend_handles_labels()[0]), 3)

    def test_movement_at_minimum_size(self):
        w = self.window
        w.resize(w.minimumSize())
        self.app.processEvents()
        w.open_page("Bewegung")
        w.canvas.draw()
        first, second, last = w.figure.axes
        for ax in (first, second):
            self.assertEqual(ax.get_ylabel(), "Beschleunigung [mg]")
            self.assertEqual(ax.get_legend_handles_labels()[1], list(AXIS_LABELS.values()))
            box = ax.get_legend().get_window_extent()
            self.assertGreaterEqual(box.x0, 0)
            self.assertLessEqual(box.x1, w.figure.bbox.x1)
            self.assertGreaterEqual(box.y0, ax.bbox.y1 - 1)
        self.assertEqual(last.get_ylabel(), "Änderung [mg]")
        self.assertIsNone(last.get_legend())
        self.assertEqual(last.get_title(loc="left"), "Grösste Beschleunigungsänderung je Zeitfenster")
        note = next(t for t in w.figure.texts if MOVEMENT_NOTE in t.get_text())
        self.assertGreaterEqual(note.get_window_extent().x0, 0)
        self.assertGreaterEqual(note.get_window_extent().y0, 0)
        self.assertLessEqual(note.get_window_extent().x1, w.figure.bbox.x1)
        w.resize(1260, 875)
        self.app.processEvents()

    def test_summary_text(self):
        w = self.window
        lines = [t.get_text() for t in w.figure.texts if t.get_position()[0] <= .27]
        text = " ".join(lines).replace("\n", " ")
        self.assertEqual(text.count("Spitzenwert dieser Ausrichtung"), 2)
        for label in ("Beste gemessene Ausrichtung", "Beste geschätzte Ausrichtung",
                      "Vergleich über gemeinsame gültige Zeitintervalle", "6 Tage", "23 h", "59 min"):
            self.assertIn(label, text)
        self.assertNotIn("Ausgewählte Fläche", text)
        self.assertNotRegex(text, r"ch[0-9]{2}")

    def test_remaining_views(self):
        w = self.window
        for page in ("8 Richtungen", "Temperatur und Akku", "Datenqualität", "Polarprofil"):
            w.open_page(page)
            w.canvas.draw()
            self.assertTrue(w.figure.axes)
        w.slider.setValue(160)
        self.assertEqual(w.clock.position, 160)

    def test_tilt_playback(self):
        w = self.window
        w.open_page("Neigung · 3D")
        deadline = time.monotonic() + 120
        while w.worker is not None and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertIsNone(w.worker)
        self.assertEqual(len(w.chart.surfaces), 2)
        w.slider.setValue(160)
        w.canvas.draw()
        for plot in w.chart.surfaces:
            self.assertEqual(plot.edge.get_data_3d()[0][0], w.x[160])

    def test_ring_playback(self):
        w = self.window
        for page in ("45°-Ring · 3D", "90°-Ring · 3D"):
            w.open_page(page)
            plot = w.chart.surfaces[0]
            for position in [150, 170, 130]:
                old = plot.surface
                w.slider.setValue(position)
                self.assertIsNot(plot.surface, old)
                np.testing.assert_allclose(plot.profile.get_ydata(), plot.z[position, :8])
                self.assertEqual(plot.edge.get_data_3d()[0][0], w.x[position])


if __name__ == "__main__":
    unittest.main(verbosity=2)
