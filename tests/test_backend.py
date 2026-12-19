"""Backend tests for validation, roof comparisons and file handling."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from solsens.processing.export import save_csv
from solsens.logger import setup_logger
from solsens.modelling.model import SENSORS, fit_model
from solsens.modelling.roof_comparison import compare_roof
from solsens.modelling.validation import validate


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.times = pd.date_range("2026-06-01 10:00", periods=4, freq="10s", tz="UTC")
        self.pv = pd.DataFrame(400.0, index=self.times, columns=SENSORS.index)
        self.sun = pd.DataFrame({"azimuth": 150.0, "elevation": 55.0,
                                 "apparent_zenith": 35.0}, index=self.times)
        self.period = {"irradiance": self.pv, "sun": self.sun}

    def test_no_target_leakage_in_fit(self):
        _, original = validate(self.period)
        self.pv["ch04"] = 600.0
        _, changed = validate(self.period)
        for name in ("hybrid", "fourier"):
            a = original.loc[original.channel == "ch04", name]
            b = changed.loc[changed.channel == "ch04", name]
            self.assertEqual(len(a), 4)
            np.testing.assert_allclose(a, b)

    def test_no_night_scores(self):
        self.sun["elevation"] = -15
        scores, samples = validate(self.period)
        self.assertTrue(samples.empty)
        self.assertEqual(scores["n"].sum(), 0)

    def test_missing_channel(self):
        self.pv["ch03"] = np.nan
        scores, samples = validate(self.period)
        self.assertNotIn("ch03", samples["channel"].values)
        self.assertNotIn("ch00", samples["channel"].values)
        self.assertEqual(len(samples), 60)
        self.assertEqual(scores.loc[scores.channel == "ch03", "n"].sum(), 0)

    def test_roof_gap_and_intermediate_angles(self):
        model = fit_model(self.pv.iloc[0], model_name="fourier")
        models = dict.fromkeys(self.times, model)
        models[self.times[2]] = None
        summary, _ = compare_roof(models, 167.5, 33.7)
        self.assertAlmostEqual(summary.loc[0, "valid_hours"], 10 / 3600)
        self.assertAlmostEqual(summary.loc[0, "roof_kwh_m2"], 0.4 * 10 / 3600)
        with self.assertRaises(ValueError):
            compare_roof(models, 180, 91)

    def test_csv_protection_and_logger(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            save_csv(self.pv, path)
            with self.assertRaises(FileExistsError):
                save_csv(self.pv, path)
            setup_logger(folder)
            log = setup_logger(folder)
            self.assertEqual(len(log.handlers), 2)
            for handler in log.handlers[:]:
                handler.close()
                log.removeHandler(handler)


if __name__ == "__main__":
    unittest.main()
