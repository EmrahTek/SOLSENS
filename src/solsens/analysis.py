"""Prepare the data shared by the overview and the detailed plots."""
import numpy as np
import pandas as pd
from pvlib.solarposition import get_solarposition

from solsens.processing.csv_import import load_measurements
from solsens.processing.measurements import process_measurement
from solsens.processing.irradiance import calculate_irradiance
from solsens.processing.solar_position import calculate_solar
from solsens.processing.time_analysis import prepare_period, ZONE
from solsens.time_controller import TimeController
from solsens.modelling.model import reconstruct, ANGLE_STEP
from solsens.logger import log_quality
from solsens.modelling.comparison import compare_orientations

COMPASS = ["N", "NO", "O", "SO", "S", "SW", "W", "NW"]


def load_site(options, log):
    raw = load_measurements(*options["files"])
    result = process_measurement(raw)
    if result["data"].empty:
        raise ValueError("Keine gültigen Zeitstempel.")
    status = result["channels"]["status"]
    bad = status.isin(["Check weak response", "Check constant signal"])
    if options["mask"] and bad.any():
        info = result["summary"]
        end = info["end_utc"] + pd.Timedelta(seconds=1)
        faults = [(name, info["start_utc"], end) for name in status.index[bad]]
        result = process_measurement(raw, faults)
    log_quality(log, result)

    light = calculate_irradiance(result)
    solar = calculate_solar(result, options)
    # Include recordings that start shortly before midnight.
    dates = pd.Series(result["local_time"].date)
    options["first"] = dates.min()
    options["last"] = dates.max()
    options["start"] = dates.min()
    options["days"] = 0 if dates.max() - dates.min() < pd.Timedelta(days=7) else 7
    return options, result, light, solar


def select_period(site, start, days, resolution):
    options, result, light, solar = site
    if days == 0:
        period = prepare_period(result, light, solar)
    else:
        period = prepare_period(result, light, solar, start, days)
    times = period["irradiance"].index
    # Calculate daylight shading across gaps without filling in sensor readings.
    sun = get_solarposition(times, options["latitude"], options["longitude"])
    for key in ("elevation", "apparent_zenith", "azimuth", "zenith"):
        period["sun"][key] = sun[key]
    controller = DisplayClock(period, resolution=resolution)
    controller.warm_up()
    return GraphData(controller, site)


class DisplayClock(TimeController):
    """Keep the largest grid value for the fixed colour scale."""

    scan = False
    peak = None

    def warm_up(self):
        self.peak = None
        self.scan = True
        super().warm_up()
        self.scan = False

    def _grid(self, i):
        grid = super()._grid(i)
        if self.scan and grid is not None:
            maximum = grid.max()
            if maximum > 0 and (self.peak is None or maximum > self.peak["value"]):
                self.peak = best_position(grid)
                self.peak["time"] = self.raw[i].tz_convert(ZONE)
        return grid


def best_position(grid):
    """Count the horizontal position only once."""
    peak = grid.max()
    positions = np.isclose(grid, peak, rtol=1e-12, atol=0)
    positions[0, 1:] = False
    row, col = np.argwhere(positions)[0]
    return dict(value=peak, tilt=row * ANGLE_STEP, azimuth=col * ANGLE_STEP,
                tied=positions.sum() > 1)


def channel_label(index):
    if index == 0:
        return "ch00 | Zenit 0°"
    direction = COMPASS[(index - 1) % 8]
    tilt = 45 if index < 9 else 90
    return f"ch{index:02d} | {direction} {tilt}°"


class GraphData:
    """Keep plot data independent of Qt widgets."""

    def __init__(self, controller, site):
        self.clock = controller
        self.site, self.result, self.light, self.solar = site
        self.period = controller.period
        self.channels = self.period["channels"]
        self.angles = self.channels["azimuth_deg"].fillna(0).to_numpy()
        self.tilts = self.channels["tilt_deg"].to_numpy()
        self.valid = np.array([m is not None for m in controller.models.values()])
        summary = self.result["summary"]
        in_file = (controller.raw >= summary["start_utc"]) & (controller.raw <= summary["end_utc"])
        stamps = controller.raw[in_file]
        self.recorded = stamps[stamps.isin(self.result["data"].index)].tz_convert(ZONE)
        self.expected = len(stamps)
        self.received = len(self.recorded)
        self.coverage = 100 * self.received / self.expected if self.expected else None
        self.peaks = self.period["irradiance"].max()
        self.peak = controller.peak
        last = controller.frame(controller.last)
        self.hours = last["valid_hours"]
        self.final = last["cumulative"]
        self.comparison = compare_orientations(self.period, controller.models, self.final)

        # Stack the fitted coefficients once for fast time curves.
        models = [m for m in controller.models.values() if m is not None]
        self.fit = None
        if models:
            self.fit = {"name": models[0]["name"]}
            for key in models[0]:
                if key != "name":
                    self.fit[key] = np.array([m[key] for m in models]).T

        noon = self.period["sun"]["elevation"].where(self.valid)
        if not self.valid.any():
            noon = self.period["sun"]["elevation"]
            available = self.period["irradiance"].notna().any(axis=1)
            if available.any():
                noon = noon.where(available)
        controller.seek(int(controller.times.searchsorted(noon.idxmax())))
        self.set_bins()

    def set_bins(self):
        self.view = self.clock.view
        self.times = self.clock.times
        self.labels = self.clock.raw.floor(self.clock.resolution)
        # Instantaneous measurements include twilight and night.
        self.measured = self.view["irradiance"]
        readings = self.period["irradiance"].copy()
        if self.final is not None:
            readings.loc[~self.valid] = np.nan
        _, self.measured_sum = self.summarize(readings)

    def summarize(self, values):
        means = values.groupby(self.labels).mean()
        means.index = self.times
        # A gap on the regular grid invalidates both adjacent intervals.
        increments = (values + values.shift()) * 0.5 * self.clock.interval_h / 1000
        total = increments.fillna(0).cumsum().where(increments.notna().cummax())
        total = total.iloc[self.clock.ends].copy()
        total.index = self.times
        return means, total

    def model_series(self, azimuth, tilt):
        values = np.full(len(self.valid), np.nan)
        if self.fit is not None:
            values[self.valid] = reconstruct(self.fit, azimuth, tilt)
        return pd.Series(values, index=self.clock.raw)

    def profile(self, azimuth, tilt):
        return self.summarize(self.model_series(azimuth, tilt))

    def channel(self, azimuth, tilt):
        if tilt == 0:
            return "ch00"
        match = (self.tilts == tilt) & (self.angles == azimuth)
        if match.any():
            return self.channels.index[match][0]
        return None
