"""Use a UTC axis with local Swiss time labels."""
import numpy as np
import pandas as pd
import matplotlib.dates as dates
from matplotlib import colormaps
from matplotlib.ticker import AutoMinorLocator, FixedLocator, MaxNLocator
from solsens.processing.time_analysis import ZONE

# Reserve grey for missing values.
CMAP = colormaps["inferno"].with_extremes(bad="#d1d5da", under="#08060e", over="#fffbc2")

INK = "#1e2329"
BLUE = "#356495"
RED = "#a93623"
GREY = "#9399a1"
DAY = "#faf4d8"
DAY_LABEL = "Ortszeit Zürich    ·    Hellgelb = astronomischer Tag (Sonnenhöhe ≥ 0°)"


def time_x(times):
    return dates.date2num(times.to_pydatetime())


def format_time(ax, data, shade=True, small=False):
    """Use hourly ticks for a day and dates for longer periods."""
    x = time_x(data.times)
    start = data.clock.raw[0].floor("min")
    end = data.clock.raw[-1]
    if start == end:
        end += pd.Timedelta(seconds=10)
    ax.set_xlim(dates.date2num(start), dates.date2num(end))
    hours = (end - start).total_seconds() / 3600
    if hours < 4:
        locator = dates.AutoDateLocator(tz=ZONE, minticks=3, maxticks=6 if small else 10)
        fmt = "%H:%M:%S" if hours < .15 else "%H:%M"
    else:
        # UTC preserves both local 02:00 ticks when summer time ends.
        ticks = pd.date_range(start.ceil("h"), end, freq="h").tz_convert(ZONE)
        if hours <= 25:
            step = 4 if small else 1
            fmt = "%H:%M"
        elif hours <= 76:
            step = 12 if small else 6
            fmt = "%d.%m.\n%H:%M"
        else:
            step = 24 if small else 12
            fmt = "%d.%m.\n%H:%M"
        if step == 24:
            fmt = "%d.%m."
        ticks = ticks[ticks.hour % step == 0]
        locator = FixedLocator(time_x(ticks))
    if data.times[0].utcoffset() != data.times[-1].utcoffset():
        fmt += "\n%Z"
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(dates.DateFormatter(fmt, tz=ZONE))
    ax.tick_params(labelsize=8, colors=INK)
    if hasattr(ax, "zaxis"):
        return x
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4 if small else 8, min_n_ticks=3))
    ax.yaxis.set_minor_locator(AutoMinorLocator(2))
    ax.grid(axis="y", alpha=.24)
    ax.grid(axis="x", alpha=.10)
    ax.spines[["top", "right"]].set_visible(False)
    if shade:
        height = data.period["sun"]["elevation"]
        ax.fill_between(time_x(height.index), 0, 1, where=height.ge(0).to_numpy(),
                        transform=ax.get_xaxis_transform(), color=DAY, zorder=-2, linewidth=0)
    return x


def reference_line(ax):
    """Mark the threshold without discarding low readings."""
    low, high = ax.get_ylim()
    if low < 20 < high:
        ax.axhline(20, color="#707070", lw=.75, ls=":", zorder=1)
        return True
    return False


def value_text(value, cumulative):
    if not np.isfinite(value):
        return "–"
    if cumulative:
        return f"{value:.3f} kWh/m²"
    if abs(value) < 1:
        return f"{value:.3f} W/m²"
    return f"{value:.1f} W/m²"
