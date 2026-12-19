import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

from solsens.plots.plots_time import time_axis
from solsens.plots.plots_tilt import caption
from solsens.plots.plot_colors import COLORS, POWER, CMAP, colorbar


def surface(ax, data, unit, ylabel, norm=None):
    """Draw each continuous period separately."""
    x = time_axis(ax, data.index, ticks=4)
    ax.set_xlabel("Ortszeit", labelpad=16)
    ax.set_ylabel(ylabel, labelpad=8)
    ax.computed_zorder = False
    ax.view_init(elev=26, azim=-66)
    ax.set_box_aspect((2, 1, 1), zoom=0.85)

    valid = data.notna().all(axis=1)
    groups = valid.ne(valid.shift()).cumsum()
    if norm is None:
        norm = POWER if unit == "W/m²" else Normalize(0, max(0.001, data.max().max()))
    for _, block in data[valid].groupby(groups[valid]):
        if len(block) < 2:
            continue
        positions = data.index.get_indexer(block.index)
        xx, yy = np.meshgrid(x[positions], block.columns)
        ax.plot_surface(xx, yy, block.to_numpy().T, cmap=CMAP,
                        norm=norm, linewidth=0, antialiased=False, zorder=1,
                        rcount=len(block.columns), ccount=400)

    if not valid.any() and ylabel != "Azimut":
        ax.text2D(0.2, 0.5, "Keine gültigen Daten", transform=ax.transAxes)
    return x, ScalarMappable(norm=norm, cmap=CMAP)


def tilt_3d(result, show_surface=True):
    fig = plt.figure(figsize=(14, 6), layout="constrained")
    for i, key in enumerate(["power", "energy"]):
        ax = fig.add_subplot(1, 2, i + 1, projection="3d")
        unit = ["W/m²", "kWh/m²"][i]
        data = result["model"][key]
        if show_surface:
            x, image = surface(ax, data, unit, "Neigung [°]")
            colorbar(fig, ax, image, unit)
        else:
            x = time_axis(ax, data.index, ticks=4)
            ax.set(xlabel="Ortszeit", ylabel="Neigung [°]", zlabel=unit)

        measured = result["sensors"][key]
        for tilt in measured:
            if measured[tilt].notna().any():
                ax.plot(x, np.full(len(x), tilt), measured[tilt].to_numpy(),
                        color=COLORS[tilt], label=f"{tilt}°", lw=2, zorder=3)
        if measured.notna().any().any():
            ax.legend(loc="upper left", ncol=3, fontsize=8)
        ax.set_yticks([0, 45, 90])
        ax.set_title(["Bestrahlungsstärke", "Kumulative Bestrahlung"][i])
    title = f"Neigungsanalyse · Azimut {result['azimuth']:g}° · {result['resolution']}"
    fig.suptitle(title + "\nMesswerte · " + caption(result))
    return fig


def direction_3d(view, tilt=90):
    """Show measured ring values. Keep missing sectors open."""
    if tilt not in (45, 90):
        raise ValueError("Choose 45 or 90 degrees.")
    data = view["irradiance"]
    start = 1 if tilt == 45 else 9
    ring = data[[f"ch{i:02d}" for i in range(start, start + 8)]].copy()
    ring.columns = range(0, 360, 45)
    ring[360] = ring[0]
    fig = plt.figure(figsize=(10, 6))
    ax = fig.add_subplot(projection="3d")
    norm = POWER
    for j in range(8):
        pair = ring.iloc[:, j:j + 2]
        _, image = surface(ax, pair, "W/m²", "Azimut", norm)
    if not (ring.notna() & ring.shift(axis=1).notna()).any().any():
        ax.set_title("Keine gültigen Nachbarpaare")
        return fig
    ax.set_yticks(ring.columns, ["N", "NO", "O", "SO", "S", "SW", "W", "NW", "N"])
    ax.set_title(f"Richtungsanalyse · {tilt}°-Ring")
    ax.view_init(elev=38, azim=-53)
    ax.set_box_aspect((2, 1.55, 1), zoom=0.88)
    ax.tick_params(axis="y", labelsize=8)
    colorbar(fig, ax, image, "W/m²")
    return fig


def draw_dome(ax, analysis):
    ax.clear()
    if analysis is None:
        ax.set_title("Keine gültigen Daten")
        return None
    grid = analysis["grid"].copy()
    grid[360] = grid[0]
    a, b = np.meshgrid(np.deg2rad(grid.columns), np.deg2rad(grid.index))
    x = np.sin(b) * np.sin(a)
    y = np.sin(b) * np.cos(a)
    z = np.cos(b)
    norm = POWER if analysis["unit"] == "W/m²" else Normalize(0, analysis["maximum"])
    colors = ScalarMappable(norm=norm, cmap=CMAP)
    ax.plot_surface(x, y, z, facecolors=colors.to_rgba(grid.to_numpy()),
                    shade=False, rstride=1, cstride=1)
    ax.set_box_aspect((2, 2, 1))
    ax.set(xlabel="Ost", ylabel="Nord", zlabel="Zenit")
    return colors
