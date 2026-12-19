import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

from solsens.plots.plot_colors import COLORS, POWER, CMAP, colorbar
from solsens.processing.time_analysis import ZONE, neighbors


def time_axis(ax, times, ticks=5):
    """Use exact timestamps and show Swiss local time."""
    x = mdates.date2num(times.to_pydatetime())
    positions = np.linspace(0, len(x) - 1, min(ticks, len(x)), dtype=int)
    ax.set_xticks(x[positions])
    ax.xaxis.set_major_formatter(
        mdates.DateFormatter("%d.%m.\n%H:%M:%S", tz=ZONE)
    )
    if len(x) > 1:
        ax.set_xlim(x[0], x[-1])
    ax.tick_params(axis="x", labelsize=8)
    return x


def lines(ax, data, title, unit):
    ax.clear()
    x = time_axis(ax, data.index)
    for name in data:
        color = COLORS.get(name)
        label = f"{name}°" if color else str(name)
        ax.plot(x, data[name], label=label, lw=1.2, color=color)
    ax.set_title(title)
    ax.set_ylabel(unit)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8, ncol=3)


def plot_time(view, direction="S", tilt=45):
    fig, axes = plt.subplots(3, 1, figsize=(12, 9), layout="constrained")
    pv = view["irradiance"]
    x = time_axis(axes[0], pv.index)
    y = np.arange(len(pv.columns))
    image = axes[0].pcolormesh(x, y, pv.to_numpy().T, shading="nearest", cmap=CMAP, norm=POWER)
    axes[0].set_yticks(y, pv.columns, fontsize=7)
    axes[0].set_title("Bestrahlungsstärke der 17 Kanäle")
    colorbar(fig, axes[0], image, "W/m²")

    group = neighbors(view["profiles"], direction, tilt)
    lines(axes[1], group, f"Nachbarkanäle · {tilt}°", "W/m²")
    sun = view["sun"][["elevation", "azimuth"]].copy()
    sun.loc[sun["azimuth"].diff().abs() > 180, "azimuth"] = np.nan
    sun.columns = ["Sonnenhöhe", "Sonnenazimut"]
    lines(axes[2], sun, "Sonnenstand", "°")
    axes[2].set_xlabel("Ortszeit · Europe/Zurich")
    return fig, axes


def small_multiples(view):
    fig, axes = plt.subplots(4, 2, figsize=(13, 10), sharey=True,
                             layout="constrained")
    for ax, name in zip(axes.flat, view["profiles"]):
        profile = view["profiles"][name]
        lines(ax, profile, name, "W/m²")
    return fig, axes


def move_cursor(markers, time):
    x = mdates.date2num(time.to_pydatetime())
    for marker in markers:
        marker.set_xdata([x, x])
