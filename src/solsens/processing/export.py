"""Export selected data without changing the input files."""

from datetime import datetime
from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages


def new_folder(root):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder = Path(root) / ("SOLSENS_" + stamp)
    folder.mkdir(parents=True, exist_ok=False)
    return folder


def save_csv(table, path):
    """Semicolon-separated UTF-8 for spreadsheets. Leave NaN cells empty."""
    table.to_csv(path, sep=";", index=False, encoding="utf-8-sig", mode="x")


def save_figure(fig, path):
    """Save any existing Matplotlib figure as PNG."""
    with Path(path).open("xb") as file:
        fig.savefig(file, format="png", dpi=180, bbox_inches="tight")


def save_pdf(figures, path):
    with Path(path).open("xb") as file:
        with PdfPages(file) as pdf:
            for fig in figures:
                pdf.savefig(fig, bbox_inches="tight")


def export_measurements(view, folder):
    """Export interval means and their valid raw sample counts."""
    power = view["irradiance"].add_suffix("_W_m2")
    counts = view["counts"].add_suffix("_n")
    table = pd.concat([power, counts], axis=1)
    table.insert(0, "time_utc", table.index.tz_convert("UTC"))
    table.insert(1, "time_zurich", view["time"])
    save_csv(table, folder / "irradiance.csv")


def export_quality(result, folder):
    """Quality files describe all inputs, not just the selected day."""
    save_csv(pd.DataFrame([result["summary"]]), folder / "input_quality.csv")
    save_csv(result["channels"].reset_index(), folder / "input_channels.csv")
    columns = result["columns"].rename_axis("field").reset_index()
    save_csv(columns, folder / "input_fields.csv")
    gaps = result["gaps"].rename("missing_cycles").rename_axis("after_utc")
    save_csv(gaps.reset_index(), folder / "input_gaps.csv")


def export_map(analysis, folder):
    grid = analysis["grid"].rename_axis(index="tilt_deg", columns="azimuth_deg")
    table = grid.stack().rename("kwh_m2").reset_index()
    save_csv(table, folder / "orientation.csv")
    peaks = analysis["peaks"].rename(columns={
        "value": "kwh_m2", "tilt": "tilt_deg", "azimuth": "azimuth_deg"
    })
    save_csv(peaks, folder / "grid_peaks.csv")
