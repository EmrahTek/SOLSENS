"""Compare fixed orientations using unaggregated, consecutive readings."""

import numpy as np
import pandas as pd

from solsens.modelling.model import cumulative_map, surface_series
from solsens.processing.data_quality import STEP
from solsens.processing.time_analysis import integrate


def interval_samples(values):
    """Return both ends of valid intervals. Isolated readings cannot contribute."""
    present = values.notna()
    adjacent = values.index.to_series().diff().eq(STEP)
    pairs = present & present.shift(fill_value=False)
    pairs.loc[~adjacent] = False
    return pairs | pairs.shift(-1, fill_value=False)


def measured_winner(readings, channels):
    """Only compare sensors on intervals shared by all participating sensors."""
    valid = interval_samples(readings)
    active = valid.columns[valid.any()]
    if active.empty:
        return None, None

    available = readings[active].notna().all(axis=1)
    shared = interval_samples(readings[active[0]].where(available))
    if not shared.any():
        return None, None

    values = readings[active].copy()
    values.loc[~shared] = np.nan
    times = values.index
    _, totals = integrate(values, times, times[0], times[-1])
    energy = totals["wh_m2"] / 1000
    if energy.max() <= 0:
        return None, None

    channel = energy.idxmax()
    sensor = channels.loc[channel]
    tilt = int(sensor.tilt_deg)
    winner = {
        "channel": channel,
        "azimuth": int(sensor.azimuth_deg) if tilt else 0,
        "tilt": tilt,
        "kwh_m2": energy[channel],
        "peak_w_m2": values[channel].max(),
        "hours": totals.loc[channel, "valid_h"],
    }
    return winner, shared


def estimated_winner(models, shared, cached_map):
    """Rank the full grid first, then retrieve the peak of the winning surface."""
    selected = {}
    for time, use in shared.items():
        selected[time] = models[time] if use else None

    available = pd.Series([m is not None for m in models.values()], index=list(models))
    model_samples = interval_samples(available.where(available))
    if cached_map is not None and shared.equals(model_samples):
        grid = cached_map["grid"]
    else:
        # A missing sensor can shorten the common period even if the fit is valid.
        wh_m2, _ = cumulative_map(selected)
        grid = wh_m2 / 1000

    if not np.isfinite(grid.to_numpy()).any() or grid.max().max() <= 0:
        return None

    row, column = np.unravel_index(np.nanargmax(grid.to_numpy()), grid.shape)
    tilt = int(grid.index[row])
    azimuth = int(grid.columns[column]) if tilt else 0
    series = surface_series(selected, azimuth, tilt)["surface"]
    return {
        "azimuth": azimuth,
        "tilt": tilt,
        "kwh_m2": grid.at[tilt, azimuth],
        "peak_w_m2": series.max(),
    }


def compare_orientations(period, models, cached_map=None):
    """Calculate the panel once for a selected recording period."""
    readings = period["irradiance"]
    channels = period["channels"]
    valid_model = pd.Series([models[t] is not None for t in readings.index],
                            index=readings.index)
    common = readings.copy()
    common.loc[~valid_model] = np.nan
    measured, shared = measured_winner(common, channels)
    if measured is not None:
        estimate = estimated_winner(models, shared, cached_map)
        if estimate is not None:
            return {"measured": measured, "estimated": estimate}

    # Without a comparable estimate, keep the measured result on its own basis.
    measured, _ = measured_winner(readings, channels)
    return {"measured": measured, "estimated": None}
