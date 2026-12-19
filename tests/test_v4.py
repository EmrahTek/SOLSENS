"""Regression tests for the V4 calculation and the customer results."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from types import SimpleNamespace

from solsens.modelling.comparison import compare_orientations
from solsens.modelling.model import SENSORS, angle_grid, fit_period, reconstruct
from solsens.processing.csv_import import load_measurements
from solsens.processing.measurements import process_measurement
from solsens.processing.irradiance import calculate_irradiance, NTC
from solsens.processing.time_analysis import dark_signal
from solsens.plots.summary import show_summary, duration_text
from solsens.processing.swisstopo import load_locations, search_locations
from solsens.gui.import_page import DATA


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.times = pd.date_range("2026-05-01", periods=76, freq="10s", tz="UTC")
        self.pv = pd.DataFrame(5000., index=self.times, columns=SENSORS.index)
        self.ntc = pd.DataFrame(2500., index=self.times, columns=list(NTC))
        self.factor = pd.Series([
            1.0067, .9990, 1.0310, .9882, .9843, .9914, .9928, .9898, 1.0097,
            .9791, 1.0168, 1.0077, 1.0198, 1.0112, .9693, .9915, 1.0162
        ], index=SENSORS.index)
        self.scale = 15.625e-6 / 10 / .0252 * 1000

    def test_reordered_csv_and_one_calibration(self):
        data = self.pv.astype(int).join(self.ntc.astype(int))
        for name in SENSORS["zero_channel"]:
            data[name] = -5
        data["time_utc"] = self.times.strftime("%Y-%m-%dT%H:%M:%SZ")
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "Messung Zürich.csv"
            data.iloc[:, ::-1].to_csv(file, index=False)
            original = file.read_bytes()
            result = process_measurement(load_measurements(file))
            result["pv"] = result["pv"].iloc[:, ::-1]
            light = calculate_irradiance(result)
            self.assertEqual(file.read_bytes(), original)
        expected = self.pv * self.scale * self.factor
        np.testing.assert_allclose(light["nominal"], self.pv * self.scale)
        np.testing.assert_allclose(light["calibrated"][self.pv.columns], expected)
        for name in NTC.values():
            np.testing.assert_allclose(light["corrected"][name], expected[name])
            np.testing.assert_allclose(light["change_pct"][name], 100 * (self.factor[name] - 1))
        self.assertTrue(np.isnan(light["corrected"]["ch02"].iloc[0]))

    def test_heating_with_calibrated_references(self):
        # The last 17 samples each place a different cell at exactly 25 °C.
        expected = self.pv * self.scale * self.factor
        for row, name in enumerate(expected, start=59):
            for field, reference in NTC.items():
                self.ntc.iloc[row, self.ntc.columns.get_loc(field)] = (
                    2500 + expected[reference].iloc[row] - expected[name].iloc[row]
                )
        light = calculate_irradiance({"data": self.ntc, "pv": self.pv})
        self.assertEqual(light["fit_count"], 17)
        self.assertAlmostEqual(light["k"], .01)
        self.assertTrue(light["temperature"]["ch01"].iloc[:59].isna().all())
        np.testing.assert_allclose(np.diag(light["temperature"].iloc[59:]), 25)
        np.testing.assert_allclose(np.diag(light["corrected"].iloc[59:]), expected.iloc[0])

    def test_signed_missing_excluded_and_invalid(self):
        self.pv.loc[self.times[:2], "ch05"] = [-2, np.nan]
        self.pv["ch03"] = np.nan
        self.ntc.loc[self.times[0], "t_s45_cC"] = 3500
        self.ntc.loc[self.times[2], "t_s45_cC"] = -300000
        light = calculate_irradiance({"data": self.ntc, "pv": self.pv})
        signed = light["corrected"]["ch05"]
        expected = -2 * self.scale * .9914 / (1 + 11.4e-6 / .0252 * 10)
        self.assertAlmostEqual(signed.iloc[0], expected)
        self.assertTrue(signed.iloc[1:3].isna().all())
        for key in ("nominal", "calibrated", "corrected"):
            self.assertTrue(light[key]["ch03"].isna().all())

    def test_dark_filter_before_binning(self):
        t = self.times[:12]
        values = pd.DataFrame({"ch05": [-.3, .1, 150, 80, 40, 10] + [np.nan]*6,
                               "ch03": np.nan}, index=t)
        height = [-20, -18.01, -18, -17, 0, 10] + [-19]*6
        period = {"irradiance": values, "sun": pd.DataFrame({"elevation": height}, index=t)}
        raw = dark_signal(period, "10s")
        avg = dark_signal(period, "1min")
        np.testing.assert_allclose(raw["ch05"].iloc[:2], [-.3, .1])
        self.assertTrue(raw["ch05"].iloc[2:].isna().all())
        self.assertAlmostEqual(avg["ch05"].iloc[0], -.1)
        self.assertTrue(np.isnan(avg["ch05"].iloc[1]))
        self.assertTrue(avg["ch03"].isna().all())
        self.assertAlmostEqual(dark_signal(period, "5min")["ch05"].iloc[0], -.1)


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.times = pd.date_range("2026-06-21 11:00", periods=9, freq="10s", tz="UTC")
        self.pv = pd.DataFrame(200., index=self.times, columns=SENSORS.index)
        self.pv["ch05"] = 600.
        self.pv["ch13"] = 380.
        self.pv.loc[self.times[4], "ch11"] = 1400.
        self.pv["ch03"] = np.nan
        sun = pd.DataFrame({"azimuth": 180., "apparent_zenith": 46., "elevation": 44.},
                           index=self.times)
        self.period = {"irradiance": self.pv, "sun": sun, "channels": SENSORS}

    def test_distinct_peak_and_energy_winners(self):
        models = fit_period(self.period)
        result = compare_orientations(self.period, models)
        measured = result["measured"]
        self.assertEqual(measured["channel"], "ch05")
        self.assertEqual(measured["peak_w_m2"], 600.)
        self.assertAlmostEqual(measured["kwh_m2"], 600 * 80 / 3600000)
        self.assertGreater(self.pv.max().max(), measured["peak_w_m2"])
        azimuth, tilt = angle_grid(5)
        maps = np.array([reconstruct(m, azimuth, tilt) for m in models.values()])
        energy = np.trapezoid(maps, dx=10, axis=0) / 3600000
        row, col = np.unravel_index(energy.argmax(), energy.shape)
        estimated = result["estimated"]
        self.assertEqual((estimated["azimuth"], estimated["tilt"]), (col * 5, row * 5))
        self.assertAlmostEqual(estimated["kwh_m2"], energy.max())
        self.assertAlmostEqual(estimated["peak_w_m2"], maps[:, row, col].max())
        self.assertGreater(maps.max(), estimated["peak_w_m2"])

    def test_intersection_excludes_both_ends_of_a_gap(self):
        # The model still fits, but one working cell has a gap during the spike.
        self.pv.loc[self.times[4], "ch06"] = np.nan
        models = fit_period(self.period)
        self.assertIsNotNone(models[self.times[4]])
        models[self.times[1]] = None
        result = compare_orientations(self.period, models)
        self.assertAlmostEqual(result["measured"]["hours"], 40 / 3600)
        self.assertAlmostEqual(result["measured"]["kwh_m2"], 600 * 40 / 3600000)
        grid = reconstruct(models[self.times[-1]], *angle_grid(5))
        self.assertAlmostEqual(result["estimated"]["kwh_m2"], grid.max() * 40 / 3600000)
        self.assertAlmostEqual(result["estimated"]["peak_w_m2"], grid.max())

    def test_unavailable_model_and_panel(self):
        result = compare_orientations(self.period, dict.fromkeys(self.times))
        self.assertIsNone(result["estimated"])
        self.assertEqual(result["measured"]["channel"], "ch05")
        self.assertAlmostEqual(result["measured"]["hours"], 80 / 3600)
        fig = Figure()
        data = SimpleNamespace(comparison=result, recorded=self.times.tz_convert("Europe/Zurich"))
        show_summary(fig, data)
        labels = [text.get_text() for text in fig.texts]
        self.assertIn("Schätzung nicht verfügbar", labels)
        self.assertIn("Kein direkter Vergleich möglich", labels)
        self.assertIn("Süd", labels)
        self.assertIn("600.0 W/m²", labels)

    def test_isolated_readings_are_not_integrals(self):
        self.pv.iloc[1::2] = np.nan
        result = compare_orientations(self.period, fit_period(self.period))
        self.assertIsNone(result["measured"])
        self.assertIsNone(result["estimated"])

    def test_horizontal_winner_has_no_azimuth_label(self):
        self.pv["ch00"] = 900.
        result = compare_orientations(self.period, dict.fromkeys(self.times))
        fig = Figure()
        show_summary(fig, SimpleNamespace(comparison=result, recorded=self.times))
        labels = [text.get_text() for text in fig.texts]
        self.assertIn("Horizontal", labels)
        self.assertIn("Neigung 0°", labels)
        self.assertNotIn("Azimut", " ".join(labels))

    def test_duration_through_clock_change(self):
        start = pd.Timestamp("2026-10-25", tz="Europe/Zurich")
        end = pd.Timestamp("2026-10-26 00:23", tz="Europe/Zurich")
        self.assertEqual(duration_text(start, end), "1 Tag   1 h   23 min")

    def test_location_resource(self):
        places = load_locations(DATA / "AMTOVZ_CSV_WGS84.csv")
        town = search_locations(places, "9450").iloc[0]
        self.assertEqual(town.locality, "Altstätten SG")
        self.assertAlmostEqual(town.latitude, 47.38, delta=.1)
        self.assertAlmostEqual(town.longitude, 9.54, delta=.1)
