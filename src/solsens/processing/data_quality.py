import pandas as pd

from solsens.processing.csv_import import CHANNELS, ZEROS

# Nominal sampling interval
STEP = pd.Timedelta(seconds=10)

def check_columns(raw):
    """Convert CSV values and check their data types."""

    data = pd.DataFrame(index=raw.index)
    report = pd.DataFrame(index=raw.columns)

    for name in raw.columns:

        text = raw[name].str.strip()

        # Identify empty cells
        empty = text.isna() | text.eq("")

        if name == "time_utc":

            values = pd.to_datetime(
                text,
                format="%Y-%m-%dT%H:%M:%SZ",
                utc=True,
                errors="coerce"
            )

        else:

            # The firmware stores integer values
            integers = text.where(
                text.str.fullmatch(r"[+-]?[0-9]+")
            )

            values = pd.to_numeric(
                integers,
                errors="coerce"
            ).astype(float)

            # Check the possible ADC difference range
            if name in CHANNELS:
                values = values.where(
                    values.between(-65535, 65535)
                )

            elif name in ZEROS:
                values = values.where(
                    values.between(-32768, 32767)
                )

        data[name] = values

        # Store the quality results
        report.loc[name, "dtype"] = str(values.dtype)

        report.loc[name, "empty"] = empty.sum()

        report.loc[name, "invalid"] = (
            values.isna() & ~empty
        ).sum()

    return data, report.astype({
        "empty": int,
        "invalid": int
    })

def check_cycles(raw, data):
    """Check timestamps, duplicates and time coverage."""

    times = data["time_utc"].dropna()

    if times.empty:
        raise ValueError("Keine gültigen UTC-Zeitstempel.")

    # Check the original file order before sorting
    backwards = (
        times.groupby(level="file").diff()
        < pd.Timedelta(0)
    )

    # Remove invalid timestamps from the working data
    valid = data.dropna(subset=["time_utc"])

    # Find identical measurement rows
    repeated = raw.duplicated()

    unique = data.loc[
        data["time_utc"].notna() & ~repeated
    ]

    # Find different measurements with the same timestamp
    conflict = unique["time_utc"].duplicated(
        keep=False
    )

    # Determine the measurement period
    start = times.min()
    end = times.max()

    expected = (end - start) // STEP + 1

    # Sort all unique timestamps
    stamps = pd.DatetimeIndex(
        times.unique()
    ).sort_values()

    # Check the nominal 10-second grid
    grid = stamps[
        (stamps - start) % STEP == pd.Timedelta(0)
    ]

    on_grid = unique["time_utc"].isin(grid)

    # Prepare chronological measurement data
    clean = unique.loc[on_grid & ~conflict]

    clean = clean.set_index("time_utc").sort_index()

    # Keep conflicting and off-grid records for inspection
    rejected = unique.loc[~on_grid | conflict]

    # Count missing cycles after each timestamp
    next_time = grid.to_series().shift(
        -1,
        fill_value=start + expected * STEP
    )

    gaps = (next_time - grid) // STEP - 1

    gaps = gaps[gaps > 0]

    # Create the measurement quality summary
    summary = {
        "start_utc": start,
        "end_utc": end,
        "expected_cycles": expected,
        "missing_cycles": expected - len(grid),

        "duplicate_rows": len(valid) - len(unique),

        "conflicting_times": unique.loc[
            conflict, "time_utc"
        ].nunique(),

        "invalid_times": data["time_utc"].isna().sum(),

        "backwards_steps": int(backwards.sum()),

        "off_grid_times": len(stamps) - len(grid),

        "time_coverage_pct": 100 * len(grid) / expected,

        "usable_cycle_pct": 100 * len(clean) / expected,
    }

    return clean, summary, gaps, rejected


def channel_statistics(pv):
    """Calculate descriptive statistics for each PV channel."""

    stats = pv.describe().T

    stats = stats.rename(
        columns={"50%": "median"}
    )

    stats["variance"] = pv.var()

    stats["span"] = (
        stats["max"] - stats["min"]
    )

    stats["iqr"] = (
        stats["75%"] - stats["25%"]
    )

    return stats

def adc_range(data):
    """Check the ADC range and possible saturation."""

    pv = data[CHANNELS]

    zero = data[ZEROS].copy()

    # Match zero measurements to their PV channels
    zero.columns = CHANNELS

    # Estimate the original ADC input
    adc = pv + zero

    return pd.DataFrame({

        "negative_signal": (pv < 0).sum(),

        "adc_min": adc.min(),

        "adc_max": adc.max(),

        "adc_limit": (
            (adc <= -32768) | (adc >= 32767)
        ).sum(),

        "zero_limit": (
            (zero <= -32768) | (zero >= 32767)
        ).sum(),
    })

def irradiance_range(irradiance):
    """Check calibrated irradiance values in W/m²."""

    return pd.DataFrame({

        "below_20": (
            irradiance < 20
        ).sum(),

        "in_range": (
            (irradiance >= 20)
            & (irradiance <= 1200)
        ).sum(),

        "above_1200": (
            irradiance > 1200
        ).sum(),

        "missing": irradiance.isna().sum(),
    })
