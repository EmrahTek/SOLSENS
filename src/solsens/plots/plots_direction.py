import numpy as np
import matplotlib.pyplot as plt

from solsens.modelling.direction_analysis import polar_grid
from solsens.modelling.direction_analysis import DIRECTIONS
from solsens.modelling.direction_analysis import LIMIT_PCT
from solsens.modelling.direction_analysis import analyze_map
from solsens.modelling.direction_analysis import compare_sensors

from solsens.modelling.model import calculate_map
from solsens.modelling.model import cumulative_map

from solsens.plots.plot_colors import COLORS
from solsens.plots.plot_colors import CMAP
from solsens.plots.plot_colors import POWER


# ------------------------------------------
# Plot settings
# ------------------------------------------

COLOR_45 = COLORS[45]
COLOR_90 = COLORS[90]

COLOR_MAX = "#A53518"

COLOR_MAP = CMAP

ANGLE_STEP = 5

CONTOUR_LEVELS = 32


# ------------------------------------------
# Prepare polar axes
# ------------------------------------------

def prepare_axis(ax):
    """Prepare a polar axis for compass directions."""

    ax.clear()

    # North at the top
    ax.set_theta_zero_location("N")

    # Clockwise azimuth
    ax.set_theta_direction(-1)

    # Compass directions
    ax.set_thetagrids(
        range(0, 360, 45),
        DIRECTIONS
    )

    # Grid appearance
    ax.grid(
        True,
        alpha=0.4
    )


# ------------------------------------------
# Polar direction profile
# ------------------------------------------

def draw_polar(ax, analysis, sensors=None):
    """Draw the direction profiles at 45 and 90 degrees."""

    prepare_axis(ax)

    # Check available data
    if analysis is None:

        ax.set_title("Keine gültigen Daten")

        return

    # Prepare circular data
    grid = polar_grid(
        analysis["grid"]
    )

    theta = grid.columns

    unit = analysis["unit"]

    # Sensor ring settings
    rings = [
        (45, COLOR_45),
        (90, COLOR_90)
    ]

    for tilt, color in rings:

        # Check available tilt angles
        if tilt not in grid.index:
            continue

        # Draw the model profile
        ax.plot(
            theta,
            grid.loc[tilt],
            color=color,
            linewidth=2,
            label=f"{tilt}°"
        )

        # Draw measured sensor values
        if sensors is not None:

            ring = sensors[
                sensors["tilt_deg"] == tilt
            ]

            angles = np.deg2rad(
                ring["azimuth_deg"]
            )

            ax.scatter(
                angles,
                ring["measured"],
                color=color,
                edgecolors="white",
                linewidths=1,
                s=45,
                zorder=3
            )

    # Radial axis settings
    ax.set_ylim(bottom=0)

    ax.set_rlabel_position(55)

    # Legend
    ax.legend(
        loc="upper left",
        bbox_to_anchor=(-0.25, 1.08),
        frameon=False
    )

    # Plot title
    ax.set_title(
        f"Richtungsprofil · {unit}",
        pad=25,
        fontweight="bold"
    )


# ------------------------------------------
# Maximum position
# ------------------------------------------

def draw_maximum(ax, analysis):
    """Mark the maximum orientation."""

    peaks = analysis["peaks"]

    # Convert azimuth to radians
    angles = np.deg2rad(
        peaks["azimuth"].fillna(0)
    )

    # Mark maximum positions
    ax.scatter(
        angles,
        peaks["tilt"],
        marker="*",
        s=160,
        color=COLOR_MAX,
        edgecolors="white",
        linewidths=1,
        zorder=5
    )


# ------------------------------------------
# Equivalent orientation area
# ------------------------------------------

def draw_equivalent_area(ax, analysis):
    """Draw the boundary of the equivalent area."""

    area = polar_grid(
        analysis["equivalent"]
    )

    # Convert boolean values to numbers
    values = area.to_numpy(dtype=float)

    # A boundary requires both zero and one
    if values.min() == values.max():
        return

    # Draw the equivalent area boundary
    ax.contour(
        area.columns,
        area.index,
        values,
        levels=[0.5],
        colors="white",
        linewidths=1.7
    )


# ------------------------------------------
# Circular orientation map
# ------------------------------------------

def draw_circle(ax, analysis, scale=None):
    """Draw the circular irradiance or irradiation map."""

    prepare_axis(ax)

    # Check available data
    if analysis is None:

        ax.set_title("Keine gültigen Daten")

        return None

    # Prepare circular data
    grid = polar_grid(
        analysis["grid"]
    )

    theta = grid.columns

    tilt = grid.index

    values = grid.to_numpy()

    # Disable the grid before drawing
    ax.grid(False)

    # Automatic color scale
    if scale is None:

        image = ax.contourf(
            theta,
            tilt,
            values,
            levels=CONTOUR_LEVELS,
            cmap=COLOR_MAP
        )

    # Fixed color scale
    else:

        minimum, maximum = scale

        if minimum >= maximum:

            raise ValueError(
                "The maximum must exceed the minimum."
            )

        levels = np.linspace(
            minimum,
            maximum,
            CONTOUR_LEVELS + 1
        )

        image = ax.contourf(
            theta,
            tilt,
            values,
            levels=levels,
            cmap=COLOR_MAP,
            extend="both"
        )

    # Draw equivalent orientations
    draw_equivalent_area(
        ax,
        analysis
    )

    # Draw maximum positions
    draw_maximum(
        ax,
        analysis
    )

    # Tilt axis
    ax.set_ylim(0, 90)

    ax.set_yticks(
        [30, 60, 90],
        ["30°", "60°", "90°"],
        color="white"
    )

    # Grid appearance
    ax.grid(
        True,
        color="white",
        alpha=0.35
    )

    # Plot title
    ax.set_title(
        "Ausrichtung und Neigung",
        pad=25,
        fontweight="bold"
    )

    return image


# ------------------------------------------
# Maximum information
# ------------------------------------------

def maximum_text(analysis):
    """Create a text summary of the maximum."""

    if analysis is None:
        return "Keine gültigen Daten"

    peaks = analysis["peaks"]

    maximum = analysis["maximum"]

    unit = analysis["unit"]

    # More than one maximum
    if len(peaks) > 1:

        return (
            f"Maximum: {maximum:.3f} {unit}"
            f"   |   {len(peaks)} optimale Ausrichtungen"
        )

    # Read the maximum position
    peak = peaks.iloc[0]

    azimuth = peak["azimuth"]

    tilt = peak["tilt"]

    direction = peak["direction"]

    # Horizontal surface
    if tilt == 0:

        return (
            f"Maximum: {maximum:.3f} {unit}"
            "   |   Horizontal"
            "   |   Neigung: 0°"
        )

    # Tilted surface
    return (
        f"Maximum: {maximum:.3f} {unit}"
        f"   |   Azimut: {azimuth:.0f}° ({direction})"
        f"   |   Neigung: {tilt:.0f}°"
    )


# ------------------------------------------
# Combined direction plots
# ------------------------------------------

def draw_direction(
    left,
    right,
    analysis,
    sensors=None,
    scale=None
):
    """Draw the polar profile and circular map."""

    # Left diagram
    draw_polar(
        left,
        analysis,
        sensors
    )

    # Right diagram
    image = draw_circle(
        right,
        analysis,
        scale
    )

    return image


# ------------------------------------------
# Complete Matplotlib figure
# ------------------------------------------

def create_figure(
    analysis,
    sensors=None,
    title="Richtungsanalyse",
    scale=None
):
    """Create a complete direction analysis figure."""

    # Create two polar axes
    fig, (left, right) = plt.subplots(
        1,
        2,
        figsize=(13, 6),
        subplot_kw={
            "projection": "polar"
        },
        layout="constrained"
    )

    # Draw both diagrams
    image = draw_direction(
        left,
        right,
        analysis,
        sensors,
        scale
    )

    # Add color scale
    if image is not None:

        fig.colorbar(
            image,
            ax=right,
            label=analysis["unit"],
            shrink=0.8,
            pad=0.12
        )

    # Prepare maximum information
    info = maximum_text(analysis)

    # Figure title
    fig.suptitle(
        f"{title}\n{info}",
        fontsize=13,
        fontweight="bold"
    )

    return fig


# ------------------------------------------
# Instantaneous direction analysis
# ------------------------------------------

def plot_instant(
    models,
    period,
    time,
    scale=None
):
    """Create the direction plots for one measurement."""

    # Check the selected time
    if time not in models:

        raise ValueError(
            "The selected time is not available."
        )

    # Select the fitted model
    model = models[time]

    # Calculate the orientation map
    grid = calculate_map(
        model,
        step=ANGLE_STEP
    )

    # Analyze the orientation map
    analysis = analyze_map(
        grid,
        "W/m²"
    )

    # Compare measured and modeled values
    sensors = None

    if analysis is not None:

        measured = period["irradiance"].loc[time]

        sensors = compare_sensors(
            model,
            measured
        )

    # Prepare the title
    date_text = time.strftime(
        "%d.%m.%Y   %H:%M:%S %Z"
    )

    title = (
        "Momentane Bestrahlungsstärke"
        f"   |   {date_text}"
    )

    # Create the figure
    fig = create_figure(
        analysis,
        sensors,
        title,
        scale
    )

    return fig, analysis


# ------------------------------------------
# Cumulative direction analysis
# ------------------------------------------

def plot_cumulative(models, scale=None):
    """Create the cumulative direction plots."""

    # Calculate cumulative irradiation
    energy, hours = cumulative_map(
        models,
        step=ANGLE_STEP
    )

    # Convert Wh/m² to kWh/m²
    energy = energy / 1000

    # Analyze the cumulative map
    analysis = analyze_map(
        energy,
        "kWh/m²"
    )

    # Prepare valid integration duration
    total_seconds = round(hours * 3600)

    duration_hours = total_seconds // 3600

    minutes = (total_seconds % 3600) // 60

    seconds = total_seconds % 60

    duration = (
        f"{duration_hours} h "
        f"{minutes} min "
        f"{seconds} s"
    )

    # Prepare the title
    title = (
        "Kumulative Bestrahlung"
        f"   |   Integrationsdauer: {duration}"
    )

    # Create the figure
    fig = create_figure(
        analysis,
        sensors=None,
        title=title,
        scale=scale
    )

    return fig, analysis, hours
