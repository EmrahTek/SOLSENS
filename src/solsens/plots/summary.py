"""Period results in the left column of the overview."""
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from solsens.plots.charts import value_text


def direction(azimuth, tilt):
    if tilt == 0:
        return "Horizontal"
    names = ["Nord", "Nordnordost", "Nordost", "Ostnordost",
             "Ost", "Ostsüdost", "Südost", "Südsüdost",
             "Süd", "Südsüdwest", "Südwest", "Westsüdwest",
             "West", "Westnordwest", "Nordwest", "Nordnordwest"]
    return names[int((azimuth + 11.25) // 22.5) % 16]


def duration_text(start, end):
    # Timezone-aware subtraction also handles the change to summer time.
    duration = (end - start).components
    days = "Tag" if duration.days == 1 else "Tage"
    return f"{duration.days} {days}   {duration.hours} h   {duration.minutes} min"


def show_summary(fig, data):
    """Show the energy and the peak of the same fixed orientation."""
    fig.add_artist(Rectangle((.009, .347), .264, .636, transform=fig.transFigure,
                             facecolor="#f7f8f9", edgecolor="#d6d9dd", lw=.8, zorder=-1))

    def line(y, text, size=8.5, bold=False, right=False):
        fig.text(.261 if right else .021, y, text,
                 ha="right" if right else "left", va="center",
                 fontsize=size, weight="bold" if bold else "normal")

    def divider(y):
        fig.add_artist(Line2D([.02, .262], [y, y], transform=fig.transFigure,
                              lw=.7, color="#c9ced4"))

    def result(y, title, point, missing):
        divider(y + .030)
        line(y, title, 9, bold=True)
        if point is None:
            line(y - .053, missing)
            return
        azimuth = point["azimuth"]
        tilt = point["tilt"]
        line(y - .049, direction(azimuth, tilt), 10, bold=True)
        line(y - .049, value_text(point["kwh_m2"], True), 10.8, bold=True, right=True)
        angles = f"Neigung {tilt}°"
        if tilt:
            angles = f"Azimut {azimuth}° · " + angles
        line(y - .092, angles, 8.5)
        line(y - .136, "Spitzenwert dieser Ausrichtung", 7.6)
        line(y - .136, value_text(point["peak_w_m2"], False), 8, right=True)

    line(.953, "Messzeitraum", 9, bold=True)
    if data.recorded.empty:
        line(.902, "Keine Messung im Zeitraum")
        return
    start, end = data.recorded[0], data.recorded[-1]
    zone = start.tzname()
    if end.tzname() != zone:
        zone += "/" + end.tzname()
    line(.953, "Zürich · " + zone, 8, right=True)
    for y, label, text in [(.915, "Beginn", start.strftime("%d.%m.%Y  %H:%M:%S")),
                           (.881, "Ende", end.strftime("%d.%m.%Y  %H:%M:%S")),
                           (.847, "Dauer", duration_text(start, end))]:
        line(y, label)
        line(y, text, right=True)

    measured = data.comparison["measured"]
    estimated = data.comparison["estimated"]
    result(.785, "Beste gemessene Ausrichtung", measured, "Keine vergleichbaren Messwerte")
    result(.593, "Beste geschätzte Ausrichtung", estimated, "Schätzung nicht verfügbar")
    if estimated is not None:
        label = "Vergleich über gemeinsame gültige Zeitintervalle"
        line(.384, label.replace(" Zeitintervalle", "\nZeitintervalle") + f' ({measured["hours"]:.2f} h)', 8)
    else:
        if measured is not None:
            line(.400, f'Gültige Messintervalle ({measured["hours"]:.2f} h)', 8)
        line(.369, "Kein direkter Vergleich möglich", 8)
