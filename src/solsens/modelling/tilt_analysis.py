import numpy as np
import pandas as pd

from solsens.processing.data_quality import STEP
from solsens.modelling.model import reconstruct
from solsens.processing.time_analysis import integrate


# ------------------------------------------
# Irradiance and irradiation summary
# ------------------------------------------

def summarize(data, labels):
    """Integrate raw samples before resampling."""

    times = data.index

    energy, totals = integrate(
        data,
        times,
        times[0],
        times[-1]
    )

    # Identify valid integration intervals
    valid = data.notna()

    pairs = valid & valid.shift(
        fill_value=False
    )

    # Convert Wh/m² to kWh/m²
    energy = energy.where(
        pairs.cummax()
    ) / 1000

    return {
        "power": data.groupby(labels).mean(),
        "energy": energy.groupby(labels).last(),
        "total": totals["wh_m2"] / 1000,
        "hours": totals["valid_h"],
        "count": data.groupby(labels).count()
    }


# ------------------------------------------
# Tilt analysis
# ------------------------------------------

def analyze_tilt(
    period,
    models,
    azimuth=135,
    resolution="5min"
):
    """Compare different tilts at a fixed azimuth."""

    # Check the selected resolution
    if resolution not in ("10s", "1min", "5min"):

        raise ValueError(
            "Choose 10s, 1min or 5min."
        )

    pv = period["irradiance"]

    times = pv.index

    # Check the measurement index
    if len(times) < 2 or times.tz is None:

        raise ValueError(
            "Use at least two timezone-aware samples."
        )

    if not (times[1:] - times[:-1] == STEP).all():

        raise ValueError(
            "Use prepare_period() with a regular 10 s index."
        )

    # Prepare time groups
    bins = times.tz_convert("UTC").floor(
        resolution
    )

    labels = times.to_series().groupby(
        bins
    ).transform("last")

    # Prepare surface angles
    azimuth = float(azimuth) % 360

    tilts = np.arange(0, 91, 5)


    # --------------------------------------
    # Calculate modeled irradiance
    # --------------------------------------

    rows = []

    for time in times:

        values = reconstruct(
            models[time],
            azimuth,
            tilts
        )

        rows.append(values)

    surface = pd.DataFrame(
        rows,
        index=times,
        columns=tilts
    )

    model = summarize(
        surface,
        labels
    )


    # --------------------------------------
    # Select measured sensors
    # --------------------------------------

    channels = period["channels"]

    selected = (
        channels["azimuth_deg"].eq(azimuth)
        | channels["tilt_deg"].eq(0)
    )

    group = channels.loc[selected]

    group = group.sort_values(
        "tilt_deg"
    )

    measured = pv[group.index].copy()

    measured.columns = group[
        "tilt_deg"
    ].to_numpy()


    # --------------------------------------
    # Common measurement intervals
    # --------------------------------------

    measured.loc[
        surface[0].isna()
    ] = np.nan

    active = measured.dropna(
        axis=1,
        how="all"
    )

    measured.loc[
        active.isna().any(axis=1)
    ] = np.nan

    sensors = summarize(
        measured,
        labels
    )


    # --------------------------------------
    # Relative gain
    # --------------------------------------

    reference = sensors["total"].loc[0]

    gain = sensors["total"] * np.nan

    if reference > 0:

        gain = 100 * (
            sensors["total"] / reference - 1
        )


    # --------------------------------------
    # Return analysis results
    # --------------------------------------

    return {
        "azimuth": azimuth,
        "model": model,
        "sensors": sensors,
        "gain_pct": gain,
        "resolution": resolution
    }
