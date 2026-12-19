import numpy as np
import pandas as pd

from solsens.processing.measurements import channel_map
from solsens.modelling.model import reconstruct


# ------------------------------------------
# Analysis settings
# ------------------------------------------

LIMIT_PCT = 2.0

DIRECTIONS = [
    "N", "NE", "E", "SE",
    "S", "SW", "W", "NW"
]


# ------------------------------------------
# Compass direction
# ------------------------------------------

def compass_direction(azimuth):
    """Convert an azimuth angle to a compass direction."""

    # Horizontal surfaces have no azimuth
    if pd.isna(azimuth):
        return "Horizontal"

    index = int(
        ((azimuth + 22.5) % 360) // 45
    )

    return DIRECTIONS[index]


# ------------------------------------------
# Equivalent orientation area
# ------------------------------------------

def equivalent_area(loss):
    """Find connected orientations close to the maximum."""

    # Select orientations below the loss limit
    allowed = loss.to_numpy() < LIMIT_PCT

    # Start at all maximum positions
    area = np.isclose(
        loss.to_numpy(),
        0,
        atol=1e-10
    )

    while True:

        # Neighbouring azimuth angles
        left = np.roll(area, 1, axis=1)

        right = np.roll(area, -1, axis=1)

        wider = area | left | right

        # Neighbouring tilt angles
        wider[1:] |= area[:-1]

        wider[:-1] |= area[1:]

        # Keep only permitted orientations
        wider &= allowed

        # Stop when the area no longer changes
        if np.array_equal(wider, area):
            break

        area = wider

    return pd.DataFrame(
        area,
        index=loss.index,
        columns=loss.columns
    )


# ------------------------------------------
# Direction analysis
# ------------------------------------------

def analyze_map(grid, unit):
    """Analyze an irradiance or irradiation map."""

    # Sort tilt and azimuth angles
    grid = grid.sort_index()

    grid = grid.sort_index(axis=1)

    # Determine the maximum value
    peak = grid.max().max()

    # Check whether a useful maximum exists
    if not np.isfinite(peak) or peak <= 0:
        return None

    # Calculate relative losses in percent
    loss = 100 * (peak - grid) / peak

    # Find equivalent orientations
    area = equivalent_area(loss)

    # Select all maximum positions
    peaks = grid.where(
        loss.abs() < 1e-10
    )

    peaks = peaks.stack().reset_index()

    peaks.columns = [
        "tilt",
        "azimuth",
        "value"
    ]

    # A horizontal surface has no azimuth
    peaks.loc[
        peaks["tilt"] == 0,
        "azimuth"
    ] = np.nan

    # Remove repeated horizontal positions
    peaks = peaks.drop_duplicates()

    # Determine compass directions
    peaks["direction"] = peaks["azimuth"].map(
        compass_direction
    )

    return {
        "grid": grid,
        "unit": unit,
        "maximum": peak,
        "peaks": peaks,
        "loss_pct": loss,
        "equivalent": area
    }


# ------------------------------------------
# Polar diagram preparation
# ------------------------------------------

def polar_grid(grid):
    """Close the azimuth circle for polar plots."""

    # Keep the original data unchanged
    closed = grid.copy()

    # The values at 0 and 360 degrees are equal
    closed[360] = grid[0]

    # Matplotlib uses radians
    closed.columns = np.deg2rad(
        closed.columns.to_numpy(dtype=float)
    )

    return closed


# ------------------------------------------
# Measurement and model comparison
# ------------------------------------------

def compare_sensors(model, measured):
    """Compare measured and modeled sensor values."""

    # Load the sensor geometry
    table = channel_map()

    # Arrange measurements in channel order
    table["measured"] = measured.reindex(
        table.index
    )

    # Read sensor angles
    azimuth = table["azimuth_deg"].fillna(0).to_numpy()

    tilt = table["tilt_deg"].to_numpy()

    # Calculate model values at sensor positions
    table["modeled"] = reconstruct(
        model,
        azimuth,
        tilt
    )

    # Calculate the model deviation
    table["difference"] = (
        table["modeled"]
        - table["measured"]
    )

    return table
