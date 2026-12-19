import matplotlib.pyplot as plt
import numpy as np

from solsens.plots.plots_time import time_axis

from solsens.plots.plot_colors import COLORS


def caption(result):
    sensors = result["sensors"]
    parts = []
    for tilt, value in sensors["total"].items():
        text = f"{tilt}° · keine Daten"
        if np.isfinite(value):
            text = f"{tilt}° · {value:.3f} kWh/m²"
            gain = result["gain_pct"].loc[tilt]
            if tilt != 0 and np.isfinite(gain):
                text += f" ({gain:+.1f} %)"
        parts.append(text)
    return "     |     ".join(parts)


def plot_tilt(result):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    for ax, key, unit in zip(axes, ["power", "energy"], ["W/m²", "kWh/m²"]):
        data = result["sensors"][key]
        x = time_axis(ax, data.index)
        for tilt in data:
            ax.plot(x, data[tilt], color=COLORS[tilt], label=f"{tilt}°")
        ax.set_ylabel(unit)
        ax.set_xlabel("Ortszeit · Europe/Zurich")
        ax.legend()
        ax.grid(alpha=0.25)
    axes[0].set_title("Bestrahlungsstärke")
    axes[1].set_title("Kumulative Bestrahlung")
    fig.suptitle(f"Messwerte · Azimut {result['azimuth']:g}°\n" + caption(result))
    return fig, axes


def tilt_profile(result):
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    total = result["model"]["total"]
    ax.plot(total.index, total, label="Modell")
    if total.max() > 0:
        best = total[total == total.max()]
        ax.scatter(best.index, best, marker="*", s=140, label="Maximum")
    ax.set(xlabel="Neigung [°]", ylabel="kWh/m²", xlim=(0, 90),
           title=f"Kumulative Bestrahlung · Azimut {result['azimuth']:g}°")
    ax.legend()
    ax.grid(alpha=0.25)
    return fig, ax
