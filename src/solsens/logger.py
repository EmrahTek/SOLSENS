"""Application logging for the desktop and command line."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logger(folder="logs"):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger("solsens")
    log.setLevel(logging.INFO)
    log.propagate = False

    # Repeated starts in a notebook must not duplicate messages.
    for handler in log.handlers[:]:
        log.removeHandler(handler)
        handler.close()

    output = RotatingFileHandler(
        folder / "solsens.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    handlers = [output]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    for handler in handlers:
        handler.setFormatter(formatter)
        log.addHandler(handler)
    return log


def log_quality(log, result):
    """Summarize the full imported file set, before the time filter."""
    info = result["summary"]
    log.info("Input cycle coverage %.2f%%", info["usable_cycle_pct"])
    for field in ("missing_cycles", "duplicate_rows", "conflicting_times",
                  "invalid_times", "off_grid_times", "backwards_steps"):
        if info[field]:
            log.warning("%s = %s", field, info[field])

    for column, count in result["columns"]["invalid"].items():
        if count:
            log.warning("%s has %d invalid values", column, count)

    for channel, row in result["channels"].iterrows():
        if row["status"] != "No warning" or row["fault_samples"]:
            log.warning("%s | %s | masked samples = %d", channel,
                        row["status"], row["fault_samples"])
