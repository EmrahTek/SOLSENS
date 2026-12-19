"""Link the orientation dome, map and time series."""
import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from mpl_toolkits.mplot3d import proj3d

from solsens.plots.charts import INK, RED, BLUE, GREY, DAY_LABEL, format_time, value_text, reference_line
from solsens.plots.summary import show_summary
from solsens.analysis import COMPASS
from solsens.plots.charts import CMAP


def xyz(azimuth, tilt):
    a = np.deg2rad(azimuth)
    b = np.deg2rad(tilt)
    return np.sin(b)*np.sin(a), np.sin(b)*np.cos(a), np.cos(b)


def dome_angle(ax, x, y):
    """Intersect the viewing ray with the upper half of the unit sphere."""
    if x is None or y is None:
        return None
    # Orthographic viewing rays are parallel.
    inverse = np.linalg.inv(ax.get_proj())
    point = inverse @ [x, y, 0, 1]
    point = point[:3] / point[3]
    camera = -inverse[:3, 2]
    camera = camera / np.linalg.norm(camera)

    # Project the origin onto the ray, then move to the front intersection.
    foot = point - np.dot(point, camera) * camera
    height_squared = 1 - np.dot(foot, foot)
    if height_squared < 0:
        return None
    offset = np.sqrt(height_squared) * camera
    east, north, up = foot + offset
    if up < -1e-8:
        # The inside of the dome is visible when viewing it from below.
        east, north, up = foot - offset
    if up < -1e-8:
        return None
    tilt = np.degrees(np.arccos(np.clip(up, 0, 1)))
    azimuth = np.degrees(np.arctan2(east, north))
    beta = round(tilt / 5) * 5
    alpha = round(azimuth / 5) * 5 % 360
    return (alpha if beta else 0), beta


def nearest(points, event):
    distance = np.hypot(points[:, 0] - event.x, points[:, 1] - event.y)
    return distance.argmin(), distance.min()


class Overview:
    def __init__(self, fig, data, azimuth, tilt, cumulative, others):
        self.data = data
        self.az = azimuth
        self.tilt = tilt
        self.cumulative = cumulative
        self.channel = data.channel(azimuth, tilt)
        self.unit = "kWh/m²" if cumulative else "W/m²"
        self.points = xyz(data.angles, data.tilts)
        self.dome = fig.add_axes([.276, .355, .351, .605], projection="3d")
        self.map = fig.add_axes([.684, .450, .295, .416], projection="polar")
        self.trace = fig.add_axes([.065, .091, .91, .190])
        self.bar = fig.add_axes([.646, .457, .011, .380])

        # Clip only the plotted curve. Integration uses the signed readings.
        measured = data.measured_sum if cumulative else data.measured
        self.readings = measured.clip(lower=0)
        raw = data.model_series(azimuth, tilt)
        self.curve = data.summarize(raw)[int(cumulative)].clip(lower=0)
        show_summary(fig, data)
        fig.text(.451, .963, "Orientierungskuppel", ha="center", weight="bold")
        fig.text(.831, .963, "Richtungskarte", ha="center", weight="bold")
        fig.text(.831, .919, "Nur für den Messzeitraum · keine Jahresprognose",
                 ha="center", fontsize=8.3)
        self.caption = fig.text(.451, .358, "", ha="center", fontsize=8.5)
        fig.text(.831, .358, "Sensoren · Grau = fehlend · Rot = Auswahl",
                 ha="center", fontsize=8.5)

        self.set_scale()
        self.dome.view_init(elev=26, azim=-78)
        self.dome.set_proj_type("ortho")
        self.dome.computed_zorder = False
        self.dome.set_axis_off()
        self.dome.set(xlim=(-1, 1), ylim=(-1, 1), zlim=(-.23, .77))
        self.dome.set_box_aspect((2, 2, 1), zoom=1.41)
        self.map.set_theta_zero_location("N")
        self.map.set_theta_direction(-1)
        self.map.set_thetagrids(range(0, 360, 45), COMPASS)
        self.map.set_ylim(0, 90)
        self.map.set_yticks([30, 60, 90], ["30°", "60°", "90°"])
        self.map.set_rlabel_position(68)
        self.map.tick_params(labelsize=9, pad=1)
        for tick in self.map.get_yticklabels():
            tick.set_bbox(dict(facecolor="white", alpha=.8, edgecolor="none", pad=.3))
        self.map.grid(color="white", lw=.7, alpha=.55)
        self.guides()
        self.artists = []
        self.draw_trace(others)

    def guides(self):
        for angle, name in zip(range(0, 360, 45), COMPASS):
            x, y, _ = xyz(angle, 90)
            self.dome.text(x * 1.105, y * 1.105, .093 * y, name, ha="center", va="center",
                           color="black", fontsize=9, weight="bold", zorder=7,
                           bbox=dict(facecolor="white", edgecolor="none", pad=.6))
        # Tilt is measured from the horizontal.
        beta = np.arange(0, 91)
        self.dome.plot(*xyz(248, beta), color="white", lw=.9, ls=":", zorder=2)
        for tilt in (0, 30, 60, 90):
            x, y, z = xyz(248, tilt)
            self.dome.text(x, y, z + (.12 if tilt == 0 else 0), f"{tilt}°",
                           ha="center", va="center", fontsize=8, zorder=6,
                           bbox=dict(facecolor="white", edgecolor="none", alpha=.87, pad=.6))

    def draw_trace(self, others):
        ax = self.trace
        self.x = format_time(ax, self.data)
        self.lines = {}
        readings = self.readings
        if others:
            for channel in readings:
                if channel != self.channel:
                    ax.plot(self.x, readings[channel], color=GREY, alpha=.54, lw=.9)
                    self.lines[channel] = readings[channel]
        label = f"Verlauf · {self.az}° / {self.tilt}°"
        if self.tilt == 0:
            label = "Verlauf · horizontal"
        if self.channel:
            label += " · " + self.channel
            self.lines[self.channel] = readings[self.channel]
            if readings[self.channel].notna().any():
                ax.plot(self.x, readings[self.channel], color=INK, lw=1.25, label="Messung")
        if self.curve.notna().any():
            ax.plot(self.x, self.curve, color=BLUE, lw=1.6, ls="--", label="Schätzung")
        ax.set_ylabel(self.unit)
        ax.set_ylim(bottom=0)
        explanation = "Summen über gemeinsame Modellzeiten"
        if self.data.final is None:
            explanation = "Summen über gültige Messintervalle"
        if not self.cumulative:
            explanation = "Gepunktet = 20 W/m²" if reference_line(ax) else "Messwerte inklusive Dunkelsignal"
        ax.set_xlabel(DAY_LABEL + "    ·    " + explanation, fontsize=8.5, labelpad=3)
        if not self.cumulative:
            interval = {"10s": "10 s", "1min": "1 min Mittel", "5min": "5 min Mittel"}
            label += " · " + interval[self.data.clock.resolution]
        ax.set_title(label, loc="left", fontsize=10, color=INK)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(loc="upper left" if self.cumulative else "upper right", fontsize=8, ncol=2)
        else:
            ax.text(.5, .6, "Keine Werte für diese Ausrichtung", transform=ax.transAxes, ha="center")
        self.cursor = ax.axvline(self.x[0], color=RED, lw=1.4)
        self.dot, = ax.plot([], [], "o", color=RED, ms=5)

    def set_scale(self):
        """Keep a common scale throughout playback."""
        maximum = 1200
        if self.cumulative:
            maximum = self.data.final["maximum"] if self.data.final else 0
            maximum = max(maximum, self.readings.max().max())
            if maximum <= 0:
                maximum = 1
        else:
            maximum = max(maximum, self.data.peaks.max())
            if self.data.peak:
                maximum = max(maximum, self.data.peak["value"])
        self.norm = Normalize(0, maximum)
        bar = self.bar.figure.colorbar(ScalarMappable(norm=self.norm, cmap=CMAP), cax=self.bar)
        self.bar.set_title(self.unit, fontsize=9, pad=10)
        self.bar.tick_params(labelsize=8)
        if not self.cumulative:
            bar.ax.axhline(20, color="white", lw=1)

    def draw_surface(self, values, sectors):
        """Use measured sectors when no model is available."""
        a = np.arange(0, 361, 5)
        b = np.arange(0, 91, 5)
        angles, tilts = np.meshgrid(a, b)
        if sectors:
            # Place sector boundaries halfway between sensors.
            sector_values = np.vstack([np.repeat(values[0], 8), values[1:9], values[9:17]])
            angles, tilts = np.meshgrid(a - 2.5, np.r_[0, b[1:] - 2.5, 90])
            ring = np.digitize(tilts[:-1, :-1], [22.5, 67.5])
            direction = ((angles[:-1, :-1] + 22.5) // 45).astype(int) % 8
            faces = sector_values[ring, direction]
            mesh = self.map.pcolormesh(np.deg2rad(angles), tilts, faces, shading="flat",
                                       cmap=CMAP, norm=self.norm, zorder=0)
        else:
            closed = np.column_stack([values, values[:, 0]])
            mesh = self.map.pcolormesh(np.deg2rad(a), b, closed, shading="gouraud",
                                       cmap=CMAP, norm=self.norm, zorder=0)
            faces = (closed[:-1, :-1] + closed[1:, :-1] + closed[:-1, 1:] + closed[1:, 1:]) / 4
        surface = self.dome.plot_surface(*xyz(angles, tilts), facecolors=CMAP(self.norm(faces)),
                                         shade=False, rstride=1, cstride=1, linewidth=0,
                                         antialiased=False, zorder=1)
        self.artists.extend([surface, mesh])
        self.map.grid(color="white", lw=.7, alpha=.55)

    def update(self, frame):
        for artist in self.artists:
            artist.remove()
        self.artists.clear()
        i = frame["index"]
        self.cursor.set_xdata([self.x[i], self.x[i]])
        table = self.readings
        readings = table.iloc[i]
        estimate = self.curve.iloc[i]
        selected = readings[self.channel] if self.channel else np.nan
        self.dot.set_data([self.x[i]], [selected if np.isfinite(selected) else estimate])
        analysis = frame["cumulative" if self.cumulative else "instant"]
        sectors = analysis is None
        self.map.grid(False)
        if sectors:
            caption = "Messwerte je Sektor · keine Schätzung"
            if not readings.notna().any():
                caption = "Keine gültigen Intervalle" if self.cumulative else "Keine Messwerte"
            self.draw_surface(readings.to_numpy(), True)
        else:
            caption = "Schätzung · Klicken zum Auswählen, Ziehen zum Drehen"
            self.draw_surface(analysis["grid"].to_numpy(), False)
        self.caption.set_text(caption)
        self.draw_points(i)
        text = "Schätzung  " + value_text(estimate, self.cumulative)
        if self.channel:
            text += "     Messung  " + value_text(selected, self.cumulative)
        self.trace.set_title(text, loc="right", fontsize=9, color=INK)

    def draw_points(self, index):
        table = self.readings
        colors = CMAP(self.norm(table.iloc[index].to_numpy()))
        style = dict(s=78, c=colors, edgecolors="white", linewidths=1.2, zorder=4)
        dots = self.dome.scatter(*self.points, depthshade=False, **style)
        flat = self.map.scatter(np.deg2rad(self.data.angles), self.data.tilts,
                                clip_on=False, **style)
        self.artists.extend([dots, flat])
        # Keep the selected position visible over red areas.
        outline = dict(s=176, facecolors="none", edgecolors="white", linewidths=4, zorder=5)
        halo = self.dome.scatter(*xyz(self.az, self.tilt), **outline)
        halo_map = self.map.scatter(np.deg2rad(self.az), self.tilt, clip_on=False, **outline)
        self.artists.extend([halo, halo_map])
        ring = dict(s=176, facecolors="none", edgecolors=RED, linewidths=2.3, zorder=6)
        selected = self.dome.scatter(*xyz(self.az, self.tilt), **ring)
        chosen = self.map.scatter(np.deg2rad(self.az), self.tilt, clip_on=False, **ring)
        self.artists.extend([selected, chosen])

    def pick_angle(self, event):
        """Check the sensor markers before picking a point on the surface."""
        if event.inaxes == self.dome:
            x, y, _ = proj3d.proj_transform(*self.points, self.dome.get_proj())
            pixels = self.dome.transData.transform(np.column_stack([x, y]))
            i, distance = nearest(pixels, event)
            if distance <= self.dome.figure.dpi * 5 / 72:
                return int(self.data.angles[i]), int(self.data.tilts[i])
            return dome_angle(self.dome, event.xdata, event.ydata)
        xy = self.map.transData.transform(np.column_stack([
            np.deg2rad(self.data.angles), self.data.tilts]))
        i, distance = nearest(xy, event)
        if distance <= self.map.figure.dpi * 5 / 72:
            return int(self.data.angles[i]), int(self.data.tilts[i])
        if event.inaxes == self.map:
            a = round(np.rad2deg(event.xdata) / 5) * 5 % 360
            b = round(event.ydata / 5) * 5
            return (a if b else 0), b
        return None

    def pick_trace(self, event, index):
        """Find the closest measurement curve at the selected time."""
        best = 8
        channel = None
        for name, series in self.lines.items():
            point = self.trace.transData.transform((self.x[index], series.iloc[index]))
            distance = abs(point[1] - event.y)
            if distance < best:
                channel, best = name, distance
        return channel
