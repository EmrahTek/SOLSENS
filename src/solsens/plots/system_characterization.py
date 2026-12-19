import matplotlib.pyplot as plt

from solsens.processing.irradiance import NTC
from solsens.processing.time_analysis import dark_signal
from solsens.plots.plots_time import lines


def characterize(period):
    """Statistics from raw samples, independent of the plot resolution."""
    voltage = period["voltage_v"]
    change = period["change_mg"]
    return {
        "battery_v": voltage.describe(),
        "charging_counts": period["charging"].value_counts(dropna=False),
        "temperature_c": period["temperature"][list(NTC.values())].describe().T,
        "imu_mg": period["axes"].describe().T,
        "largest_changes_mg": change.dropna().nlargest(10),
        "dark_adc": period["dark_stats"],
        "channels": period["channels"]
    }


def plot_system(view):
    fig, axes = plt.subplots(5, 1, figsize=(12, 12), layout="constrained")
    battery = view["battery"]
    lines(axes[0], battery[["voltage_v"]], "Akkuspannung", "V")
    charging = battery[["charging"]].astype("Float64").astype(float)
    lines(axes[1], charging, "Ladestatus", "")
    axes[1].lines[0].set_drawstyle("steps-post")
    axes[1].set_yticks([0, 1], ["Lädt nicht", "Lädt"])
    temp = view["temperature"][list(NTC.values())]
    lines(axes[2], temp, "Temperatur · NTC", "°C")
    imu = view["imu"]
    lines(axes[3], imu.iloc[:, :3], "Beschleunigung", "mg")
    lines(axes[4], imu[["peak_change_mg"]], "Grösste Änderung je Intervall", "mg")
    axes[4].set_xlabel("Ortszeit · Europe/Zurich")
    return fig, axes


def plot_dark(period):
    dark = dark_signal(period, "10s")
    dark.index = period["irradiance"].index
    fig, ax = plt.subplots(figsize=(11, 4), layout="constrained")
    lines(ax, dark, "Dunkelsignal", "Bestrahlungsstärke-Äquivalent [W/m²]")
    ax.axhline(0, lw=.7, color="#656565")
    return fig, ax
