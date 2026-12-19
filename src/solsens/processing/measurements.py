import pandas as pd

from solsens.processing import data_quality as quality

from solsens.processing.csv_import import CHANNELS, ZEROS


def channel_map():
    """Define the nominal geometry of the PV sensors."""

    directions = [
        "N", "NE", "E", "SE",
        "S", "SW", "W", "NW"
    ]

    angles = list(range(0, 360, 45))

    table = pd.DataFrame(index=CHANNELS)

    table.index.name = "channel"

    table["direction"] = (
        ["Zenith"] + directions * 2
    )

    table["azimuth_deg"] = (
        [None] + angles * 2
    )

    table["tilt_deg"] = (
        [0] + [45] * 8 + [90] * 8
    )

    table["zero_channel"] = ZEROS

    return table


def measurement_period(summary):
    """Calculate the measurement duration and local time."""

    start = summary["start_utc"]
    end = summary["end_utc"]

    duration = end - start

    parts = duration.components

    return {
        "start_local": start.tz_convert("Europe/Zurich"),

        "end_local": end.tz_convert("Europe/Zurich"),

        "duration": duration,

        "days": parts.days,

        "hours": parts.hours,

        "minutes": parts.minutes,

        "seconds": parts.seconds,
    }

def fault_mask(pv, fault_periods):
    """Mark documented sensor faults."""

    mask = pd.DataFrame(
        False,
        index=pv.index,
        columns=CHANNELS
    )

    for channel, start, end in fault_periods:

        start = pd.to_datetime(start, utc=True)
        end = pd.to_datetime(end, utc=True)

        if channel not in CHANNELS or not start < end:
            raise ValueError(
                "Invalid fault period or channel."
            )

        affected = (
            (pv.index >= start)
            & (pv.index < end)
        )

        mask.loc[affected, channel] = True

    return mask


def check_sensors(pv):
    """Check PV sensors under bright conditions."""

    # Select sufficiently bright measurement cycles
    bright = (pv >= 1600).sum(axis=1) >= 9

    sample = pv.loc[bright]

    # Count valid measurements
    count = sample.count()

    # Count very weak sensor responses
    weak = (sample.abs() <= 20).sum()

    weak_pct = 100 * weak / count.where(count > 0)

    # Define the initial sensor status
    status = pd.Series(
        "No warning",
        index=CHANNELS
    )

    status[weak_pct >= 90] = "Check weak response"

    status[sample.nunique() == 1] = "Check constant signal"

    status[count < 60] = "Insufficient bright samples"

    status[pv.count() == 0] = "No valid data"

    return pd.DataFrame({

        "bright_samples": count,

        "weak_pct": weak_pct,

        "status": status,
    })


def process_measurement(raw, fault_periods=()):
    """Process one complete SOLSENS measurement."""

    # Check column types and invalid values
    typed, columns = quality.check_columns(raw)

    # Check measurement cycles
    data, summary, gaps, rejected = quality.check_cycles(
        raw,
        typed
    )

    # Select the PV measurement channels
    pv = data[CHANNELS]

    # Apply documented hardware faults
    faults = fault_mask(pv, fault_periods)

    usable = pv.mask(faults)

    # Combine sensor geometry and sensor diagnostics
    sensors = channel_map().join(
        check_sensors(pv)
    )

    sensors["fault_samples"] = faults.sum()

    sensors["coverage_pct"] = (
        100 * usable.count()
        / summary["expected_cycles"]
    )

    # Return all results for further analysis
    return {

        "data": data,

        "local_time": data.index.tz_convert(
            "Europe/Zurich"
        ),

        "period": measurement_period(summary),

        "summary": summary,

        "columns": columns,

        "gaps": gaps,

        "rejected": rejected,

        "channels": sensors,

        "fault_mask": faults,

        "pv": usable,

        "statistics": quality.channel_statistics(usable),

        "adc_range": quality.adc_range(data),
    }
