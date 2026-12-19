"""Compare irradiation for a fixed roof and the sampled orientation grid."""

import numpy as np
import pandas as pd

from solsens.processing.data_quality import STEP
from solsens.modelling.direction_analysis import LIMIT_PCT, analyze_map
from solsens.modelling.model import cumulative_map, surface_series


def compare_roof(models, azimuth, tilt, step=5):
    """Evaluate the exact roof angles over the same intervals as the grid."""
    if not np.isfinite([azimuth, tilt]).all() or not 0 <= tilt <= 90:
        raise ValueError("Use finite angles and a tilt between 0 and 90 degrees.")
    if not models:
        raise ValueError("No model timestamps.")

    ordered = dict(sorted(models.items()))
    azimuth = azimuth % 360
    energy, hours = cumulative_map(ordered, step=step)
    analysis = analyze_map(energy / 1000, "kWh/m²")
    if analysis is None:
        raise ValueError("No positive irradiation over valid intervals.")

    # Integrate the exact roof orientation, without rounding to grid angles.
    power = surface_series(ordered, azimuth, tilt)["surface"]
    consecutive = power.index.to_series().diff().eq(STEP)
    mean = (power + power.shift()) / 2
    increments = mean.where(consecutive) * STEP.total_seconds() / 3_600_000
    roof = increments.sum(min_count=1)
    if not np.isfinite(roof):
        raise ValueError("No valid roof intervals.")

    # An off-grid roof can exceed the best sampled grid point.
    grid_max = analysis["maximum"]
    best = max(grid_max, roof)
    loss = 100 * (best - roof) / best
    summary = pd.DataFrame([{
        "roof_azimuth_deg": azimuth if tilt else np.nan,
        "roof_tilt_deg": tilt,
        "roof_kwh_m2": roof,
        "grid_step_deg": step,
        "grid_max_kwh_m2": grid_max,
        "best_tested_kwh_m2": best,
        "loss_pct": loss,
        "below_loss_limit": loss < LIMIT_PCT,
        "valid_hours": hours,
    }])
    return summary, analysis
