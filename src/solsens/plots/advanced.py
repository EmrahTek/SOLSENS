"""All views use the same timeline."""
import numpy as np
import pandas as pd
import matplotlib.dates as dates
from matplotlib.colors import Normalize
from matplotlib.ticker import NullLocator

from solsens.plots.charts import BLUE, INK, RED, DAY_LABEL, format_time, time_x, reference_line
from solsens.analysis import COMPASS, channel_label
from solsens.plots.polar import PolarProfile
from solsens.plots.surfaces import ring_plot, tilt_plots
from solsens.plots.charts import CMAP
from solsens.plots.summary import direction
from solsens.processing.time_analysis import ZONE, dark_signal
from solsens.processing.irradiance import NTC

AXIS_LABELS = {
    "acc_x_mg": "Geräteachse X (acc_x_mg)",
    "acc_y_mg": "Geräteachse Y (acc_y_mg)",
    "acc_z_mg": "Geräteachse Z (acc_z_mg)",
}
MOVEMENT_NOTE = (
    "Der Sensor erfasst die Beschleunigung in drei Richtungen. "
    "Änderungen können auf Bewegung oder Kippen hinweisen. "
    "1’000 mg entsprechen der Erdbeschleunigung."
)

PAGES = {
    "Zeitanalyse": ["Heatmap", "Tagesprofil", "8 Richtungen"],
    "Richtungen": ["Polarprofil", "45°-Ring · 3D", "90°-Ring · 3D"],
    "Neigung": ["Neigung · 2D", "Neigung · 3D"],
    "Datenqualität": ["Datenqualität"],
    "System": ["Temperatur und Akku", "Bewegung", "Dunkelsignal"]
}
PALETTE = [INK, BLUE, "#a56827", "#706388"]


class Advanced:
    def __init__(self, fig, data, page, azimuth, tilt, cumulative, angles=None):
        self.fig = fig
        self.data = data
        self.view = data.view
        self.page = page
        self.az = azimuth
        self.tilt = tilt
        self.x = time_x(data.times)
        self.cursors = []
        self.axes = []
        self.surfaces = []
        self.fig.set_layout_engine("constrained")
        if page == "Heatmap":
            self.heatmap()
        elif page == "Tagesprofil":
            self.daily()
        elif page == "8 Richtungen":
            self.eight()
        elif page == "Polarprofil":
            self.polar = PolarProfile(fig, data, cumulative)
        elif "Ring" in page:
            self.surfaces = ring_plot(fig, data, int(page[:2]))
        elif page == "Neigung · 3D":
            self.surfaces = tilt_plots(fig, data, angles)
        elif page == "Neigung · 2D":
            self.inclination()
        elif page == "Datenqualität":
            self.quality()
        else:
            self.system()
        if self.cursors and page != "Heatmap":
            caption = DAY_LABEL
            if page in ("Tagesprofil", "8 Richtungen", "Neigung · 2D"):
                caption += "    ·    Gepunktet = 20 W/m²"
            if page == "Bewegung":
                caption += "\n" + MOVEMENT_NOTE
                fig.supxlabel(caption, fontsize=8, linespacing=1.55)
            elif page == "Dunkelsignal":
                fig.supxlabel(caption + "    ·    Dunkelsignal bei Sonnenhöhe < −18°", fontsize=8.5)
            else:
                fig.supxlabel(caption, fontsize=9)

    def cursor(self, ax):
        self.axes.append(ax)
        self.cursors.append(ax.axvline(self.x[0], color=RED, lw=1.25, zorder=6))

    def lines(self, ax, values, title, unit, small=False, legend=True):
        format_time(ax, self.data, small=small)
        for i, key in enumerate(values.columns):
            label = str(key)
            if not values[key].notna().any():
                label += " (fehlt)"
            ax.plot(self.x, values[key], label=label, lw=1.3, color=PALETTE[i % 4])
        if unit == "W/m²":
            reference_line(ax)
        ax.set_title(title, loc="left", fontsize=10, color=INK, pad=6)
        ax.set_ylabel(unit, fontsize=9)
        position = "upper left" if unit == "kWh/m²" else "upper right"
        if small:
            ax.legend(fontsize=8, ncol=3, loc="lower right", bbox_to_anchor=(1, 1), borderaxespad=0,
                      frameon=False)
        elif legend:
            ax.legend(fontsize=8, ncol=min(4, len(values.columns)), loc=position)
        if not values.notna().any().any():
            ax.text(.5, .5, "Keine gültigen Messwerte", transform=ax.transAxes, ha="center")
        self.cursor(ax)

    def heatmap(self):
        ax = self.fig.subplots()
        values = self.data.measured
        format_time(ax, self.data, shade=False)
        ax.grid(False)
        ax.yaxis.set_minor_locator(NullLocator())
        # Keep partial time bins at their actual width.
        starts = np.r_[0, self.data.clock.ends[:-1] + 1]
        raw = self.data.clock.raw
        edges = np.append(time_x(raw[starts]), time_x(raw[-1:] + pd.Timedelta(seconds=10)))
        self.heat_edges = edges
        highest = max(100, values.max().max())
        scale = Normalize(0, min(1200, 100 * np.ceil(highest / 100)))
        image = ax.pcolormesh(edges, np.arange(18)-.5, values.to_numpy().T,
                              shading="flat", cmap=CMAP, norm=scale, rasterized=True)
        ax.set_yticks(range(17), [channel_label(i) for i in range(17)])
        ax.set_ylim(16.5, -.5)
        for border in [.5, 8.5]:
            ax.axhline(border, lw=2, color="white")
        ax.set_title("Bestrahlungsstärke der 17 Messflächen", pad=10, fontsize=11)
        ax.set_xlabel("Ortszeit Zürich    ·    Grau = kein Messwert    ·    Klick wählt Kanal und Zeit",
                      fontsize=9)
        bar = self.fig.colorbar(image, ax=ax, label="W/m²", extend="both", pad=.025, shrink=.92)
        bar.ax.axhline(20, color="white", lw=1)
        bar.ax.tick_params(labelsize=8)
        self.cursor(ax)

    def group(self, direction, energy=False, short=False):
        """Select the horizontal sensor and the two ring sensors in this direction."""
        table = self.data.measured
        if energy:
            table = self.view["cumulative_wh_m2"] / 1000
        numbers = [0, direction + 1, direction + 9]
        group = table.iloc[:, numbers].copy()
        group.columns = [channel_label(i) for i in numbers]
        if short:
            group.columns = ["0°", "45°", "90°"]
        return group

    def daily(self):
        if self.tilt == 0:
            self.lines(self.fig.subplots(), self.data.measured[["ch00"]],
                       "Zenit 0° · ch00 hat keine feste Himmelsrichtung", "W/m²")
            return
        index = self.az // 45
        top, bottom = self.fig.subplots(2, 1)
        self.lines(top, self.group(index), f"Neigungen in Richtung {COMPASS[index]} ({self.az}°)", "W/m²")
        first = 1 if self.tilt == 45 else 9
        numbers = [first + (index + offset) % 8 for offset in (-1, 0, 1)]
        group = self.data.measured.iloc[:, numbers].copy()
        group.columns = [channel_label(i) for i in numbers]
        self.lines(bottom, group, f"Gewählter Kanal und Nachbarn am {self.tilt}°-Ring", "W/m²")

    def eight(self):
        axes = self.fig.subplots(4, 2, sharey=True)
        for i, ax in enumerate(axes.flat):
            self.lines(ax, self.group(i, short=True), f"{COMPASS[i]}   {i*45}°", "W/m²", True)

    def inclination(self):
        direction = self.az // 45
        name = f"{COMPASS[direction]} ({self.az}°)"
        top, bottom = self.fig.subplots(2, 1)
        self.lines(top, self.group(direction), f"Gemessene Bestrahlungsstärke · {name}", "W/m²")
        self.lines(bottom, self.group(direction, energy=True),
                   f"Bestrahlung seit Beginn der Auswahl · {name}", "kWh/m²")

    def movement(self):
        start, accel, change = self.fig.subplots(3, 1)
        # Show the first five minutes even when a later date is selected.
        source = self.data.result["data"]
        first = source.index[0]
        stamps = pd.date_range(first, periods=31, freq="10s")
        raw = source.reindex(index=stamps, columns=list(AXIS_LABELS))
        for j, name in enumerate(raw):
            start.plot(time_x(stamps), raw[name], ".-", color=PALETTE[j], label=AXIS_LABELS[name], lw=1.2)
        start.set_title(f"Messbeginn am {first.tz_convert(ZONE):%d.%m.%Y} · erste 5 Minuten (10 s)",
                        loc="left", fontsize=10)
        start.set_xticks(time_x(stamps[::3]))
        start.xaxis.set_major_formatter(dates.DateFormatter("%H:%M:%S", tz=ZONE))
        start.tick_params(labelsize=8)
        start.grid(alpha=.2)
        start.set_ylabel("Beschleunigung [mg]", fontsize=9)
        if raw.isna().all().all():
            start.text(.5, .5, "Beschleunigung nicht erfasst", transform=start.transAxes, ha="center")
        imu = self.view["imu"]
        readings = imu[list(AXIS_LABELS)].rename(columns=AXIS_LABELS)
        self.lines(accel, readings, "Beschleunigung im gewählten Zeitraum",
                   "Beschleunigung [mg]", legend=False)
        for ax in (start, accel):
            ax.legend(loc="lower right", bbox_to_anchor=(1, 1), frameon=False, borderaxespad=0,
                      ncol=3, fontsize=7.6, columnspacing=1.2)
        self.lines(change, imu[["peak_change_mg"]], "Grösste Beschleunigungsänderung je Zeitfenster",
                   "Änderung [mg]", legend=False)

    def dark(self):
        readings = dark_signal(self.data.period, self.data.clock.resolution)
        name = self.data.channel(self.az, self.tilt)
        label = f"{direction(self.az, self.tilt)} · {self.tilt}°"
        ax = self.fig.subplots()
        selected = readings[[name]].rename(columns={name: label})
        self.lines(ax, selected, "Dunkelsignal", "Bestrahlungsstärke-Äquivalent [W/m²]")
        ax.axhline(0, lw=.7, color="#656565", zorder=1)

    def system(self):
        if self.page == "Temperatur und Akku":
            axes = self.fig.subplots(3, 1)
            temp = self.view["temperature"][list(NTC.values())]
            self.lines(axes[0], temp, "Zellentemperatur der vier NTC-Messstellen", "°C")
            battery = self.view["battery"]
            self.lines(axes[1], battery["voltage_v"].to_frame("Akku"), "Akkuspannung", "V")
            state = battery["charging"].astype("Float64").astype(float)
            self.lines(axes[2], state.to_frame("Ladevorgang"), "Ladestatus", "")
            axes[2].lines[0].set_drawstyle("steps-post")
            axes[2].yaxis.set_minor_locator(NullLocator())
            axes[2].set_yticks([0, 1], ["Aus", "Lädt"])
        elif self.page == "Bewegung":
            self.movement()
        else:
            self.dark()

    def pick_sensor(self, event):
        return self.polar.pick_sensor(event)

    def update(self, frame):
        i = frame["index"]
        for marker in self.cursors:
            marker.set_xdata([self.x[i], self.x[i]])
        for plot in self.surfaces:
            plot.update(i)
        if self.page == "Polarprofil":
            self.polar.update(frame)

    def quality(self):
        ax = self.fig.subplots()
        ax.axis("off")
        pv = self.data.period["irradiance"]
        rows = []
        for index, (name, row) in enumerate(self.data.channels.iterrows()):
            col = pv[name]
            state = {"No warning":"OK", "Check weak response":"Schwaches Signal",
                     "Check constant signal":"Konstant", "No valid data":"Keine Daten",
                     "Insufficient bright samples":"Zu wenig Licht"}[row.status]
            if row.fault_samples:
                state += " · gesperrt"
            name_de = "Zenit" if index == 0 else COMPASS[(index - 1) % 8]
            rows.append([name, name_de, f"{row.tilt_deg}°", f"{col.count():d}",
                         f"{100*col.notna().mean():.1f} %", (col < 20).sum(),
                         (col > 1200).sum(), state])
        headers = ["Kanal", "Richtung", "Neigung", "Gültig", "Anteil", "<20", ">1200", "Prüfung · Import"]
        table = ax.table(cellText=rows, colLabels=headers, cellLoc="center",
                         colWidths=[.09,.1,.1,.09,.1,.08,.09,.25], bbox=[.02,.02,.96,.82])
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        for (i, j), cell in table.get_celld().items():
            cell.set_edgecolor("#dbe4e5")
            if i == 0 or i % 2 == 0:
                cell.set_facecolor("#f2f3f5")
        s = self.data.result["summary"]
        notes = (f"Import · {s['missing_cycles']} fehlende Zyklen · {s['duplicate_rows']} Duplikate"
                 f" · {s['conflicting_times']} Konflikte · {s['invalid_times']} Zeitfehler"
                 f" · {self.data.result['columns'].invalid.sum()} ungültige Felder")
        reference = "Kanalfaktoren vor der Temperaturkorrektur angewendet"
        ax.text(.02, .99, "Kalibrierung · " + reference[:90], fontsize=9)
        ax.text(.02, .94, notes, fontsize=10, weight="bold")
        info = (f"Auswahl   {self.data.received} von {self.data.expected} Zyklen innerhalb der Aufzeichnung. "
                f" Kanalanteile bezogen auf alle {len(pv)} Zeitpunkte der Auswahl. Grenzen in W/m².")
        ax.text(.02, .87, info, fontsize=9)
