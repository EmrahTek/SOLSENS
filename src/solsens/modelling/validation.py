"""Spatial leave-one-sensor-out evaluation of the irradiance model."""

import numpy as np
import pandas as pd

from solsens.modelling.model import MIN_ELEVATION, SENSORS, fit_model, reconstruct


def metrics(measured, predicted):
    """Use estimated minus measured values. Normalize by mean irradiance."""
    error = predicted - measured
    rmse = np.sqrt((error ** 2).mean())
    reference = measured.mean()
    return {
        "n": len(error),
        "mae_w_m2": error.abs().mean(),
        "rmse_w_m2": rmse,
        "bias_w_m2": error.mean(),
        "nrmse_pct": 100 * rmse / reference if reference > 0 else np.nan,
    }


def validate(period, stride=1):
    """Test both models on identical channel/time pairs after preprocessing."""
    if not isinstance(stride, int) or stride < 1:
        raise ValueError("Stride must be a positive integer.")
    if "counts" in period:
        raise ValueError("Use the original 10 s period.")

    pv = period["irradiance"]
    sun = period["sun"].reindex(pv.index)
    # Both models need ch00. It cannot be held out.
    rings = SENSORS[SENSORS["tilt_deg"] > 0]
    rows = []

    for time, values in pv.iloc[::stride].iterrows():
        position = sun.loc[time]
        if not position["elevation"] >= MIN_ELEVATION:
            continue

        for channel, sensor in rings.iterrows():
            measured = values[channel]
            if not np.isfinite(measured):
                continue

            # Remove the test value before either fit, including the physical fit.
            training = values.copy()
            training[channel] = np.nan
            row = {"time_utc": time, "channel": channel, "measured": measured}
            for name in ("hybrid", "fourier"):
                model = fit_model(training, position, model_name=name)
                estimate = reconstruct(model, sensor["azimuth_deg"], sensor["tilt_deg"])
                row[name] = float(estimate)

            if np.isfinite(row["hybrid"]) and np.isfinite(row["fourier"]):
                rows.append(row)

    columns = ["time_utc", "channel", "measured", "hybrid", "fourier"]
    samples = pd.DataFrame(rows, columns=columns)
    scores = []
    for name in ("hybrid", "fourier"):
        for channel in ["all"] + list(rings.index):
            group = samples
            if channel != "all":
                group = samples[samples["channel"] == channel]
            result = metrics(group["measured"], group[name])
            scores.append({"model": name, "channel": channel, **result})
    return pd.DataFrame(scores), samples
