"""Separate direction profiles from physical sensor positions."""
import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from solsens.plots.charts import BLUE, INK, value_text
from solsens.analysis import COMPASS
from solsens.plots.plot_colors import POWER
from solsens.plots.charts import CMAP


def prepare_axis(ax):
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_thetagrids(range(0, 360, 45), COMPASS)
    ax.tick_params(labelsize=9)
    ax.set_rlabel_position(64)
    ax.grid(alpha=.45)


class PolarProfile:
    def __init__(self, fig, data, cumulative):
        fig.set_layout_engine("none")
        self.data = data
        self.cumulative = cumulative
        self.readings = data.measured_sum if cumulative else data.measured
        self.profile = fig.add_axes([.04, .20, .41, .62], projection="polar")
        self.sensors = fig.add_axes([.55, .20, .41, .62], projection="polar")
        self.unit = "kWh/m²" if cumulative else "W/m²"
        self.norm = POWER
        if cumulative:
            self.norm = Normalize(0, max(.01, self.readings.max().max()))
        quantity = "Bestrahlung" if cumulative else "Bestrahlungsstärke"
        fig.text(.245, .934, f"{quantity} nach Richtung  [{self.unit}]", ha="center", weight="bold")
        fig.text(.755, .934, "Messkanäle nach Neigung", ha="center", weight="bold")
        self.zenith = fig.text(.245, .085, "", ha="center", fontsize=9)
        self.note = fig.text(.245, .04, "", ha="center", fontsize=9)
        prepare_axis(self.sensors)
        self.sensors.set_ylim(0, 109)
        self.sensors.set_yticks([45, 90], ["45°", "90°"])
        self.xy = np.column_stack([np.deg2rad(data.angles), data.tilts])
        self.dots = self.sensors.scatter(self.xy[:, 0], self.xy[:, 1], s=140,
                                         edgecolors=INK, lw=.9, zorder=4)
        for i, point in enumerate(self.xy):
            self.sensors.annotate(f"ch{i:02d}", point, xytext=(0, 10), textcoords="offset points",
                                  ha="center", fontsize=8)
        bar = fig.add_axes([.61, .103, .29, .018])
        fig.colorbar(ScalarMappable(norm=self.norm, cmap=CMAP), cax=bar, orientation="horizontal")
        bar.tick_params(labelsize=8)
        fig.text(.755, .04, f"{self.unit}    ·    Grau = fehlt    ·    Klick öffnet die Übersicht",
                 fontsize=9, ha="center")

    def update(self, frame):
        ax = self.profile
        ax.clear()
        prepare_axis(ax)
        analysis = frame["cumulative" if self.cumulative else "instant"]
        readings = self.readings.iloc[frame["index"]].to_numpy()
        self.dots.set_facecolors(CMAP(self.norm(readings)))
        self.zenith.set_text("Zenit ch00   " + value_text(readings[0], self.cumulative))
        for tilt, first, color in [(45, 1, BLUE), (90, 9, "#975c2c")]:
            if analysis is not None:
                ring = analysis["grid"].loc[tilt]
                theta = np.deg2rad(np.append(ring.index.to_numpy(), 360))
                ax.plot(theta, np.append(ring.to_numpy(), ring.iloc[0]), color=color, lw=1.5)
            ax.scatter(self.xy[first:first+8, 0], readings[first:first+8],
                       color=color, label=f"{tilt}°", s=50, edgecolors="white", zorder=4)
        low = ax.get_ylim()[0]
        ax.set_ylim(bottom=min(0, low))
        ax.legend(loc="upper left", bbox_to_anchor=(-.2, 1.08), frameon=False, fontsize=9)
        self.note.set_text("Kreise = Messung    ·    Linien = Schätzung" if analysis is not None
                           else "Keine Schätzung für diesen Zeitpunkt")

    def pick_sensor(self, event):
        pixels = self.sensors.transData.transform(self.xy)
        distance = np.hypot(pixels[:, 0] - event.x, pixels[:, 1] - event.y)
        if distance.min() < 14:
            return int(distance.argmin())
        return None
