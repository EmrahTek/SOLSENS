import csv
import pandas as pd

# Measurement channels
CHANNELS = [f"ch{i:02d}" for i in range(17)]
ZEROS = [f"z{i:02d}" for i in range(17)]

def read_file(path):
    """Read one Solsens measurement file."""

    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        header = next(reader, [])

        # Check the CSV header
        if not header or "" in header or len(set(header)) != len(header):
            raise ValueError(f"Ungültige Kopfzeile in {path}")

        # Check the required measurement columns
        required = ["time_utc"] + CHANNELS + ZEROS
        missing = sorted(set(required) - set(header))

        if missing:
            raise ValueError(f"Fehlende Spalten in {path} – {missing}")

        # Read the measurement rows
        rows = []

        for row in reader:
            if len(row) != len(header):
                raise ValueError(f"Falsche Anzahl Felder in {path}, Zeile {reader.line_num}")
            rows.append(row)

    if not rows:
        raise ValueError(f"Keine Messungen in {path}")

    # Create a DataFrame without changing the original values
    data = pd.DataFrame(rows, columns=header, dtype="string")

    # The first measurement starts in CSV row 2
    data.index = range(2, len(data) + 2)

    return data

def load_measurements(*paths):
    """Load one or more measurement files."""
    if not paths:
        raise ValueError("Bitte mindestens eine CSV-Datei wählen.")

    frames = [read_file(path) for path in paths]

    return pd.concat(frames, keys=list(paths), names=["file", "row"])
