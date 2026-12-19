"""Draw each 3D surface up to the time cursor."""
import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize

from solsens.plots.charts import BLUE, INK, RED, format_time
from solsens.analysis import COMPASS
from solsens.plots.plot_colors import POWER
from solsens.plots.charts import CMAP


def limits(values):
    low = values.min().min()
    high = values.max().max()
    if not np.isfinite(high):
        return 0, 1
    span = max(high - min(low, 0), .01)
    return min(low, 0) - .02 * span, max(high, 0) + .06 * span


class HistorySurface:
    """Plot sensor or model values by time and angle."""

    def __init__(self, ax, data, values, unit, ring=False):
        self.ax = ax
        self.x = format_time(ax, data, shade=False, small=True)
        self.angles = values.columns.to_numpy()
        self.z = values.to_numpy(dtype=float)
        self.surface = None
        self.profile = None
        self.measured = []
        self.labels = []
        self.norm = POWER if unit == "W/m²" else Normalize(0, max(.001, values.max().max()))
        ax.computed_zorder = False
        ax.set_zlim(*limits(values))
        ax.set_xlabel("Ortszeit Zürich", labelpad=15, fontsize=9)
        ax.set_zlabel(unit, fontsize=9, labelpad=2)
        ax.set_ylim(self.angles[0], self.angles[-1])
        ax.view_init(elev=32, azim=-60)
        if ring:
            ax.set_yticks(self.angles, COMPASS + ["N"])
            ax.set_ylabel("Richtung", fontsize=9)
            ax.set_box_aspect((2, 1.4, 1), zoom=1.00)
        else:
            ax.set_ylabel("Neigung", fontsize=9)
            ax.set_yticks([0, 45, 90], ["0°", "45°", "90°"])
            ax.set_box_aspect((2, 1, 1), zoom=.93)
        self.edge, = ax.plot([], [], [], color=RED, lw=1.6, marker="o", ms=3, zorder=7)
        self.message = ax.text2D(.45, .6, "", ha="center", transform=ax.transAxes,
                                 bbox=dict(facecolor="white", edgecolor="none"), fontsize=9)

        # Reduce only the rendering density and leave gaps open.
        self.stride = max(1, int(np.ceil(len(values) / 240)))
        self.missing = np.cumsum(~np.isfinite(self.z), axis=0)

    def add_measurements(self, readings):
        low, high = self.ax.get_zlim()
        measured_min, measured_max = limits(readings)
        self.ax.set_zlim(min(low, measured_min), max(high, measured_max))
        for angle, color in zip(readings.columns, [INK, BLUE, "#a56827"]):
            line, = self.ax.plot([], [], [], lw=1.6, color=color, label=f"{angle}°", zorder=4)
            self.measured.append((line, angle, readings[angle].to_numpy()))

    def update(self, index):
        if self.surface is not None:
            self.surface.remove()
            self.surface = None
        rows = np.arange(0, index, self.stride)
        rows = np.append(rows, index)
        height = self.z[rows].copy()
        if self.stride > 1:
            gaps = np.diff(self.missing[rows], axis=0) > 0
            height[1:] = np.where(gaps, np.nan, height[1:])
        self.message.set_text("")
        if not np.isfinite(height).any():
            self.message.set_text("Bis hier keine gültigen Werte")
        elif len(rows) >= 2:
            times, angles = np.meshgrid(self.x[rows], self.angles)
            self.surface = self.ax.plot_surface(
                times, angles, height.T, cmap=CMAP, norm=self.norm, linewidth=0,
                antialiased=False, rstride=1, cstride=1, zorder=1)
        # Always show the full profile for the selected time bin.
        current = self.z[index]
        self.edge.set_data_3d(np.full(len(current), self.x[index]), self.angles, current)
        for line, angle, readings in self.measured:
            x = self.x[:index+1]
            line.set_data_3d(x, np.full(len(x), angle), readings[:index+1])
        if self.profile is not None:
            self.profile.set_ydata(current[:8])
            for text, value in zip(self.labels, current[:8]):
                if not np.isfinite(value):
                    text.set_text("–")
                elif abs(value) < 1:
                    text.set_text(f"{value:.3f}")
                else:
                    text.set_text(f"{value:.1f}")

    def add_profile(self, ax, first):
        """Show the eight current readings next to the ring surface."""
        ax.set_ylim(self.ax.get_zlim())
        ax.set_xlim(-.45, 7.45)
        names = [f"{name}\nch{first + i:02d}" for i, name in enumerate(COMPASS)]
        ax.set_xticks(range(8), names)
        ax.set_title("Messwerte am Zeitcursor [W/m²]", fontsize=10, pad=14)
        ax.tick_params(labelsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=.25)
        self.profile, = ax.plot(range(8), np.full(8, np.nan), "o-", color=BLUE, lw=1.4)
        for i in range(8):
            text = ax.text(i, -.21, "", transform=ax.get_xaxis_transform(), fontsize=8, ha="center")
            self.labels.append(text)


def ring_plot(fig, data, tilt):
    first = 1 if tilt == 45 else 9
    ring = data.measured.iloc[:, first:first+8].copy()
    ring.columns = range(0, 360, 45)
    ring[360] = ring[0]
    fig.set_layout_engine("none")
    fig.text(.5, .945, f"Bestrahlungsstärke am {tilt}°-Ring", weight="bold", ha="center")
    ax = fig.add_axes([.01, .095, .56, .82], projection="3d")
    plot = HistorySurface(ax, data, ring, "W/m²", ring=True)
    plot.add_profile(fig.add_axes([.625, .33, .348, .43]), first)
    fig.text(.5, .033, "Fläche bis zum Zeitcursor    ·    Lücke = Messwert fehlt    ·    Werte in W/m²",
             fontsize=9, ha="center")
    bar = fig.add_axes([.655, .135, .29, .022])
    fig.colorbar(ScalarMappable(norm=POWER, cmap=CMAP), cax=bar, orientation="horizontal",
                 extend="both", ticks=range(0, 1201, 200))
    bar.tick_params(labelsize=8)
    return [plot]


def tilt_plots(fig, data, angles):
    fig.set_layout_engine("none")
    if angles is None:
        fig.text(.5, .5, "Mindestens zwei Messzeitpunkte erforderlich", ha="center")
        return []
    plots = []
    for i, key in enumerate(["power", "energy"]):
        unit = ["W/m²", "kWh/m²"][i]
        title = ["Bestrahlungsstärke", "Kumulative Bestrahlung"][i]
        left = .5 * i
        fig.text(left + .25, .935, title, ha="center", weight="bold")
        ax = fig.add_axes([left+.015, .19, .464, .72], projection="3d")
        plot = HistorySurface(ax, data, angles["model"][key], unit)
        plot.add_measurements(angles["sensors"][key])
        plots.append(plot)
        bar = fig.add_axes([left+.095, .155, .31, .019])
        fig.colorbar(ScalarMappable(norm=plot.norm, cmap=CMAP), cax=bar, orientation="horizontal")
        bar.tick_params(labelsize=8)
        bar.set_xlabel(unit, fontsize=8)
    fig.legend(handles=plots[0].ax.lines[1:], ncol=3, frameon=False,
               loc="upper center", bbox_to_anchor=(.5, .90), fontsize=9)
    fig.text(.5, .027, "Fläche = Schätzung    ·    Linien = Messungen bei gültigem Modell    ·    Rot = Zeitcursor",
             ha="center", fontsize=9)
    return plots
