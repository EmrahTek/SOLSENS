"""SOLSENS command-line entry point. Importing this module starts no analysis."""

import argparse
import math
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from solsens.processing import export
from solsens.processing.csv_import import CHANNELS, load_measurements
from solsens.processing.measurements import process_measurement
from solsens.modelling.direction_analysis import analyze_map
from solsens.processing.irradiance import calculate_irradiance
from solsens.logger import setup_logger, log_quality
from solsens.modelling.model import MODEL, MIN_ELEVATION, cumulative_map, fit_period
from solsens.plots.plots_direction import draw_direction
from solsens.plots.plots_time import plot_time
from solsens.modelling.roof_comparison import compare_roof
from solsens.processing.solar_position import calculate_solar
from solsens.processing.time_analysis import prepare_period, time_view
from solsens.modelling.validation import validate


def arguments():
    parser = argparse.ArgumentParser(description="SOLSENS measurement analysis")
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--lat", type=float, required=True)
    parser.add_argument("--lon", type=float, required=True)
    parser.add_argument("--date", type=date.fromisoformat, help="Swiss date YYYY-MM-DD")
    parser.add_argument("--days", type=int, choices=[1, 3, 7], default=1)
    parser.add_argument("--resolution", choices=["10s", "1min", "5min"], default="5min")
    parser.add_argument("--exclude", nargs="+", choices=CHANNELS, default=[])
    parser.add_argument("--calibration-ref", help="Reference to documented calibration")
    parser.add_argument("--roof", nargs=2, type=float, metavar=("AZIMUTH", "TILT"))
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--stride", type=int, default=30, help="Validation spacing in raw samples")
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    if not -90 <= args.lat <= 90 or not -180 <= args.lon <= 180:
        parser.error("Check the WGS84 coordinates.")
    if args.days != 1 and not args.date:
        parser.error("--days requires --date.")
    if args.stride < 1:
        parser.error("--stride must be positive.")
    if args.calibration_ref:
        args.calibration_ref = args.calibration_ref.strip()
    if args.roof:
        azimuth, tilt = args.roof
        if not math.isfinite(azimuth) or not 0 <= tilt <= 90:
            parser.error("Choose a finite azimuth and a tilt between 0 and 90 degrees.")
    if args.roof and not args.calibration_ref:
        parser.error("--roof requires --calibration-ref (AS-10).")
    return args


def load_period(args, log):
    raw = load_measurements(*args.files)
    first = pd.Timestamp.min.tz_localize("UTC")
    last = pd.Timestamp.max.tz_localize("UTC")
    faults = []
    for channel in args.exclude:
        faults.append((channel, first, last))
    result = process_measurement(raw, faults)
    log_quality(log, result)
    light = calculate_irradiance(result)
    location = {"latitude": args.lat, "longitude": args.lon}
    solar = calculate_solar(result, location)
    period = prepare_period(result, light, solar, date=args.date, days=args.days)
    if not period["irradiance"].notna().any().any():
        raise ValueError("No valid irradiance in this period. Check the date and sensors.")
    return result, period


def direction_report(period, args, folder, log):
    log.info("Fitting %s on the original 10 s measurements", MODEL)
    models = fit_period(period)
    if args.roof:
        roof, analysis = compare_roof(models, *args.roof)
        export.save_csv(roof, folder / "roof.csv")
        hours = roof.loc[0, "valid_hours"]
    else:
        energy, hours = cumulative_map(models)
        analysis = analyze_map(energy / 1000, "kWh/m²")

    if analysis is None:
        log.warning("No valid positive cumulative map.")
        return None
    export.export_map(analysis, folder)
    log.info("Valid model integration %.4f h", hours)
    export.save_csv(pd.DataFrame([{"valid_hours": hours, "model": MODEL,
                                  "step_deg": 5}]), folder / "integration.csv")
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(13, 6), subplot_kw={"projection": "polar"}, layout="constrained"
    )
    image = draw_direction(left, right, analysis)
    fig.colorbar(image, ax=right, label="kWh/m²", shrink=0.75)
    times = period["irradiance"].index.tz_convert("Europe/Zurich")
    fig.suptitle(f"{times[0]:%d.%m.%Y} – {times[-1]:%d.%m.%Y} · Kumulative Bestrahlung · {MODEL} · {hours:.2f} h gültig\n"
                 "Momentaufnahme des Messzeitraums · keine Jahresprognose")
    export.save_figure(fig, folder / "orientation.png")
    return fig


def run(args, log):
    log.info("Reading %d input file(s)", len(args.files))
    result, period = load_period(args, log)
    view = time_view(period, args.resolution)
    folder = export.new_folder(args.output)
    log.info("Output: %s", folder)
    export.export_quality(result, folder)
    export.export_measurements(view, folder)

    times = period["irradiance"].index.tz_convert("Europe/Zurich")
    metadata = {
        "first_scheduled": times[0], "last_scheduled": times[-1],
        "input_files": " | ".join(path.name for path in args.files),
        "latitude": args.lat, "longitude": args.lon,
        "resolution": args.resolution, "model": MODEL, "min_sun_deg": MIN_ELEVATION,
        "excluded_channels": ",".join(args.exclude),
        "calibration_ref": args.calibration_ref,
        "validation_stride": args.stride if args.validate else None,
    }
    export.save_csv(pd.DataFrame([metadata]), folder / "run.csv")
    fig, axes = plot_time(view)
    title = f"SOLSENS · {times[0]:%d.%m.%Y} – {times[-1]:%d.%m.%Y} · {args.resolution}"
    if not args.calibration_ref:
        title += " · Kalibrierung nicht dokumentiert"
    fig.suptitle(title)
    axes[0].collections[0].set_rasterized(True)
    export.save_figure(fig, folder / "time.png")
    figures = [fig]

    if args.calibration_ref:
        directions = direction_report(period, args, folder, log)
        if directions is not None:
            figures.append(directions)
    else:
        log.warning("AS-10: no calibration reference. Direction ranking disabled.")

    export.save_pdf(figures, folder / "report.pdf")
    for figure in figures:
        plt.close(figure)

    if args.validate:
        log.info("Starting spatial cross-validation with stride %d", args.stride)
        scores, samples = validate(period, args.stride)
        export.save_csv(scores, folder / "validation.csv")
        samples = samples.rename(columns={"measured": "measured_w_m2",
                                         "hybrid": "hybrid_w_m2", "fourier": "fourier_w_m2"})
        export.save_csv(samples, folder / "predictions.csv")
        if samples.empty:
            log.warning("No paired validation samples.")
        log.info("Paired validation samples: %d", len(samples))
    log.info("Analysis complete")
    return folder


def main():
    args = arguments()
    log = setup_logger(args.output / "logs")
    try:
        run(args, log)
    except Exception:
        log.exception("Analysis failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
