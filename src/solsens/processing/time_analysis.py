import pandas as pd

from solsens.processing.data_quality import STEP


# Local time zone
ZONE = "Europe/Zurich"


# Clockwise order of the sensor directions
DIRECTIONS = [
    "N", "NE", "E", "SE",
    "S", "SW", "W", "NW"
]


def time_window(summary, date=None, days=1):
    """Create the required measurement time grid."""

    first = summary["start_utc"]
    last = summary["end_utc"]

    # Complete measurement
    if date is None:

        times = pd.date_range(
            first,
            last,
            freq=STEP
        )

        return times, first, last

    # Check the selected measurement period
    if days not in (1, 3, 7):

        raise ValueError(
            "Choose 1, 3 or 7 days."
        )

    # Start at local midnight
    local = pd.Timestamp(
        pd.Timestamp(date).date(),
        tz=ZONE
    )

    start = local.tz_convert("UTC")

    end = (
        local + pd.DateOffset(days=days)
    ).tz_convert("UTC")

    # Keep the original sampling phase
    offset = (first - start) % STEP

    times = pd.date_range(
        start + offset,
        end,
        freq=STEP,
        inclusive="left"
    )

    return times, start, end

def integrate(pv, times, start, end):
    """Calculate irradiation using the trapezoidal rule."""

    # Insert missing measurement timestamps
    points = pv.reindex(times)

    # Split measurement intervals at midnight
    for edge in (start, end):

        if edge in points.index:
            continue

        if edge in pv.index:

            points.loc[edge] = pv.loc[edge]

            continue

        left = edge - (edge - times[0]) % STEP

        right = left + STEP

        # Interpolate only between adjacent samples
        if left in pv.index and right in pv.index:

            fraction = (edge - left) / STEP

            points.loc[edge] = (
                pv.loc[left]
                + fraction * (pv.loc[right] - pv.loc[left])
            )

    points = points.sort_index()

    # Calculate the actual time intervals in seconds
    seconds = (
        points.index.to_series()
        .diff()
        .dt.total_seconds()
    )

    # Calculate the mean of two consecutive values
    mean = (
        points + points.shift()
    ) / 2

    # Exclude intervals larger than the sampling interval
    seconds = seconds.where(
        seconds <= STEP.total_seconds()
    )

    # Irradiation per interval [Wh/m²]
    wh = mean.mul(seconds, axis=0) / 3600

    # Calculate the valid integration duration
    valid_s = wh.notna().mul(
        seconds,
        axis=0
    ).sum()

    # Create a summary for all channels
    total = pd.DataFrame(index=pv.columns)

    total["wh_m2"] = wh.sum(min_count=1)

    total["valid_h"] = valid_s / 3600

    total["missing_h"] = (
        (end - start).total_seconds() - valid_s
    ) / 3600

    # Cumulative irradiation
    cumulative = (
        wh.fillna(0)
        .cumsum()
        .where(points.notna())
    )

    return cumulative.reindex(times), total

def direction_profiles(pv, channels):
    """Prepare the three tilt angles for each direction."""

    profiles = {}

    for direction in DIRECTIONS:

        # Select the sensors of one direction
        group = channels[
            channels["direction"] == direction
        ]

        # Sort by tilt angle
        group = group.sort_values("tilt_deg")

        # Add the horizontal reference cell
        profile = pv[
            ["ch00"] + list(group.index)
        ].copy()

        # Use tilt angles as column names
        profile.columns = [0, 45, 90]

        profiles[direction] = profile

    return profiles

def neighbors(profiles, direction, tilt=45):
    """Compare one direction with its two neighbors."""

    if tilt not in (45, 90):

        raise ValueError(
            "Choose 45 or 90 degrees."
        )

    # Find the selected direction
    i = DIRECTIONS.index(direction)

    # Select the previous and next direction
    names = [
        DIRECTIONS[i - 1],
        direction,
        DIRECTIONS[(i + 1) % 8]
    ]

    comparison = pd.DataFrame()

    for name in names:

        comparison[name] = profiles[name][tilt]

    return comparison

def prepare_period(result, light, solar, date=None, days=1):
    """Prepare the measurement period for time analysis."""

    # Create the selected measurement period
    times, start, end = time_window(
        result["summary"],
        date,
        days
    )

    # Select the required measurement data
    data = result["data"].reindex(times)

    sun = solar["position"].reindex(times)

    pv = light["corrected"]

    # Calculate cumulative irradiation
    cumulative, totals = integrate(
        pv,
        times,
        start,
        end
    )

    # Select astronomical nighttime measurements
    adc = result["pv"].reindex(times)

    dark = adc.loc[
        sun["night"].eq(True)
    ]

    # Battery measurements
    battery = data.reindex(
        columns=["v_akku_mv", "lade_stat"]
    )

    voltage = battery["v_akku_mv"] / 1000

    charging = battery["lade_stat"].map({
        0: True,
        1: False
    })

    # Acceleration measurements
    axes = data.reindex(
        columns=[
            "acc_x_mg",
            "acc_y_mg",
            "acc_z_mg"
        ]
    )

    # Acceleration vector change
    change = (
        axes.diff()
        .pow(2)
        .sum(axis=1, min_count=3)
        .pow(0.5)
    )

    return {

        "irradiance": pv.reindex(times),

        "temperature": light["temperature"].reindex(times),

        "channels": result["channels"],

        "voltage_v": voltage,

        "charging": charging,

        "axes": axes,

        "change_mg": change,

        "dark_adc": dark,

        "dark_stats": dark.describe().T,

        "sun": sun,

        "aoi": solar["aoi"].reindex(times),

        "cumulative_wh_m2": cumulative,

        "totals": totals,
    }

def dark_signal(period, resolution):
    """Filter signed measurements at 10 s before averaging each display bin."""
    measured = period["irradiance"]
    night = period["sun"]["elevation"].lt(-18)
    dark = measured.where(night, axis=0)
    return dark.groupby(measured.index.floor(resolution)).mean()


def time_view(period, resolution="10s"):
    """Prepare synchronized data for the selected resolution."""

    if resolution not in ("10s", "1min", "5min"):

        raise ValueError(
            "Choose 10s, 1min or 5min."
        )

    pv = period["irradiance"]

    times = pv.index

    # Create time groups
    bins = times.floor(resolution)

    # Use the last scheduled timestamp of each group
    labels = (
        times.to_series()
        .groupby(bins)
        .transform("last")
    )

    # Mean irradiance
    power = pv.groupby(labels).mean()

    stamps = power.index

    # Battery analysis
    battery = pd.DataFrame(index=stamps)

    battery["voltage_v"] = (
        period["voltage_v"]
        .groupby(labels)
        .mean()
    )

    battery["charging"] = (
        period["charging"]
        .reindex(stamps)
    )

    # IMU analysis
    imu = period["axes"].groupby(labels).mean()

    imu["peak_change_mg"] = (
        period["change_mg"]
        .groupby(labels)
        .max()
    )

    return {

        "time": stamps.tz_convert(ZONE),

        "irradiance": power,

        "counts": pv.groupby(labels).count(),

        "profiles": direction_profiles(
            power,
            period["channels"]
        ),

        "temperature": (
            period["temperature"]
            .groupby(labels)
            .mean()
        ),

        "battery": battery,

        "imu": imu,

        "sun": period["sun"].reindex(stamps),

        "aoi": period["aoi"].reindex(stamps),

        "cumulative_wh_m2": (
            period["cumulative_wh_m2"]
            .reindex(stamps)
        ),
    }
