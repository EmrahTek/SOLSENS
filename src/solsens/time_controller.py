"""Shared SOLSENS timeline. All calculations use the original 10 s data."""

import numpy as np
import pandas as pd

from solsens.processing.data_quality import STEP

from solsens.modelling.direction_analysis import analyze_map

from solsens.modelling.model import angle_grid
from solsens.modelling.model import fit_period
from solsens.modelling.model import reconstruct

from solsens.processing.time_analysis import prepare_period
from solsens.processing.time_analysis import time_view


# ------------------------------------------
# Time controller
# ------------------------------------------

class TimeController:

    def __init__(
        self,
        period,
        models=None,
        resolution="10s"
    ):
        """Prepare the measurement timeline."""

        self.period = period

        self.raw = period["irradiance"].index

        # Check the measurement data
        if (
            self.raw.empty
            or self.raw.tz is None
            or "counts" in period
        ):

            raise ValueError(
                "Use a non-empty UTC period from prepare_period()."
            )

        # Check the original sampling interval
        if not (
            self.raw[1:] - self.raw[:-1] == STEP
        ).all():

            raise ValueError(
                "Keep missing samples as NaN on the 10 s grid."
            )

        # Calculate models only when necessary
        if models is None:

            models = fit_period(period)

        self.models = models

        # Arrange models in chronological order
        self._rows = [
            models[t] for t in self.raw
        ]

        # Prepare the orientation grid
        self.az, self.tilt = angle_grid(5)

        # Convert the sampling interval to hours
        self.interval_h = (
            STEP.total_seconds() / 3600
        )

        # Save cumulative maps every five minutes
        self.block = int(
            pd.Timedelta("5min") / STEP
        )

        self.cache = {
            0: (
                np.zeros(self.az.shape),
                0
            )
        }

        # Initial controller settings
        self.times = None

        self.position = 0

        self.playing = False

        self.set_resolution(resolution)


    # --------------------------------------
    # Select measurement period
    # --------------------------------------

    @classmethod
    def from_data(
        cls,
        result,
        light,
        solar,
        date,
        days=1,
        resolution="10s"
    ):
        """Select 1, 3 or 7 Swiss calendar days."""

        if date is None or days not in (1, 3, 7):

            raise ValueError(
                "Select a date and 1, 3 or 7 days."
            )

        period = prepare_period(
            result,
            light,
            solar,
            date=date,
            days=days
        )

        return cls(
            period,
            resolution=resolution
        )


    # --------------------------------------
    # Change time resolution
    # --------------------------------------

    def set_resolution(self, resolution):
        """Keep the selected sample in the new time bin."""

        # Remember the current measurement time
        old_time = self.raw[0]

        if self.times is not None:

            old_time = self.times[
                self.position
            ]

        # Prepare the selected time resolution
        self.view = time_view(
            self.period,
            resolution
        )

        self.times = self.view["time"]

        # Find corresponding raw measurement positions
        self.ends = self.raw.get_indexer(
            self.times
        )

        self.resolution = resolution

        # Maximum slider position
        self.last = len(self.times) - 1

        # Keep the current measurement interval
        self.position = int(
            self.times.searchsorted(old_time)
        )

        self.pause()


    # --------------------------------------
    # Slider position
    # --------------------------------------

    def seek(self, index):
        """Select a slider position."""

        if (
            not isinstance(index, (int, np.integer))
            or not 0 <= index <= self.last
        ):

            raise IndexError(
                "Slider position outside the selected period."
            )

        self.position = int(index)

        # Stop playback at the end
        if self.position == self.last:

            self.pause()


    # --------------------------------------
    # Start playback
    # --------------------------------------

    def play(self):
        """Start automatic playback."""

        # Restart when the last position is reached
        if self.position == self.last:

            self.seek(0)

        self.playing = self.last > 0


    # --------------------------------------
    # Pause playback
    # --------------------------------------

    def pause(self):
        """Pause automatic playback."""

        self.playing = False


    # --------------------------------------
    # Next time step
    # --------------------------------------

    def tick(self):
        """Advance one display interval per timer event."""

        if self.playing:

            self.seek(
                self.position + 1
            )

        return self.position


    # --------------------------------------
    # Calculate orientation grid
    # --------------------------------------

    def _grid(self, i):
        """Calculate the orientation map of one sample."""

        if self._rows[i] is None:

            return None

        return reconstruct(
            self._rows[i],
            self.az,
            self.tilt
        )


    # --------------------------------------
    # Cumulative irradiation
    # --------------------------------------

    def _energy(self, end):
        """Return Wh/m² and the number of valid intervals."""

        # Find the nearest available checkpoint
        start = min(
            end // self.block * self.block,
            max(self.cache)
        )

        # Load saved cumulative values
        saved, count = self.cache[start]

        total = saved.copy()

        previous = self._grid(start)

        # Integrate consecutive measurements
        for i in range(start + 1, end + 1):

            current = self._grid(i)

            # Integrate only valid sample pairs
            if previous is not None and current is not None:

                total += (
                    previous + current
                ) * 0.5 * self.interval_h

                count += 1

            previous = current

            # Save intermediate results
            if i % self.block == 0:

                self.cache[i] = (
                    total.copy(),
                    count
                )

        return total, count


    # --------------------------------------
    # Prepare cumulative checkpoints
    # --------------------------------------

    def warm_up(self):
        """Build checkpoints once during data loading."""

        self._energy(
            len(self.raw) - 1
        )


    # --------------------------------------
    # Analyze orientation grid
    # --------------------------------------

    def _analyze(self, values, unit):
        """Convert the orientation grid to a DataFrame."""

        grid = pd.DataFrame(
            values,
            index=self.tilt[:, 0],
            columns=self.az[0]
        )

        return analyze_map(
            grid,
            unit
        )


    # --------------------------------------
    # Prepare synchronized plot data
    # --------------------------------------

    def frame(self, index=None):
        """Return synchronized plot data."""

        # Update the slider position
        if index is not None:

            self.seek(index)

        # Find the raw measurement interval
        end = self.ends[
            self.position
        ]

        start = 0

        if self.position > 0:

            start = self.ends[
                self.position - 1
            ] + 1


        # ----------------------------------
        # Instantaneous irradiance
        # ----------------------------------

        total = np.zeros(
            self.az.shape
        )

        valid = []

        for i in range(start, end + 1):

            grid = self._grid(i)

            if grid is not None:

                total += grid

                valid.append(i)

        instant = None

        sensors = None

        # Calculate the mean orientation map
        if valid:

            mean_grid = total / len(valid)

            instant = self._analyze(
                mean_grid,
                "W/m²"
            )

            # Prepare measured sensor values
            sensors = self.period[
                "channels"
            ].copy()

            measurements = self.period[
                "irradiance"
            ].iloc[valid]

            sensors["measured"] = (
                measurements.mean()
            )


        # ----------------------------------
        # Cumulative irradiation
        # ----------------------------------

        energy, count = self._energy(end)

        cumulative = None

        if count > 0:

            cumulative = self._analyze(
                energy / 1000,
                "kWh/m²"
            )


        # ----------------------------------
        # Return synchronized results
        # ----------------------------------

        return {
            "index": self.position,

            "time": self.times[self.position],

            "utc": self.raw[end].tz_convert("UTC"),

            "instant": instant,

            "cumulative": cumulative,

            "sensors": sensors,

            "valid_samples": len(valid),

            "samples": end - start + 1,

            "valid_hours": count * self.interval_h
        }
