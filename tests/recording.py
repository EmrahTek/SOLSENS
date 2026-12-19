"""Generate input for automated tests. No customer recordings are needed."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd


def write_recording(path, days=7):
    times = pd.date_range("2026-11-30 23:00", periods=8640 * days, freq="10s", tz="UTC")
    hour = (np.arange(len(times)) % 8640) / 360
    daylight = np.maximum(0, np.sin((hour - 8) * np.pi / 9))
    daylight[(hour < 8) | (hour >= 17)] = 0
    data = pd.DataFrame({"time_utc": times.strftime("%Y-%m-%dT%H:%M:%SZ")})
    for i in range(17):
        angle = (i - 1) % 8 * 45
        if i == 0:
            peak = 4800
        else:
            peak = 6300 - 3500 * np.cos(np.deg2rad(angle))
            if i >= 9:
                peak *= .88
        counts = np.rint(peak * daylight).astype(int)
        counts[daylight == 0] = i % 3 - 1
        data[f"ch{i:02d}"] = counts
        data[f"z{i:02d}"] = -4
    for sensor, name in [(0, "zenit"), (5, "s45"), (9, "n90"), (13, "s90")]:
        data[f"t_{name}_cC"] = 1500 + data[f"ch{sensor:02d}"] // 8
    data["acc_x_mg"] = 0
    data["acc_y_mg"] = 1
    data["acc_z_mg"] = 1000
    data.loc[0, "acc_x_mg"] = 200
    data["v_akku_mv"] = 3300
    data["lade_stat"] = 1
    data.to_csv(path, index=False)


if __name__ == "__main__":
    write_recording(Path(sys.argv[1]), days=1)
