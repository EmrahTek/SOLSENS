"""
SOLSENS - Irradiance reconstruction model

Available models:
    - Empirical Fourier model (K = 2)
    - Hybrid model (Isotropic POA + Fourier K = 2)

Azimuth interpolation:
    Fourier regression of second order

Tilt interpolation:
    First-order cosine-sine interpolation

Input:
    Temperature-corrected irradiance in W/m²

Output:
    Reconstructed irradiance in W/m²
    Cumulative irradiation in Wh/m²
"""

import numpy as np
import pandas as pd

from pvlib.irradiance import get_extra_radiation

from solsens.processing.measurements import channel_map
from solsens.processing.data_quality import STEP


# ============================================================
# 1. Model settings
# ============================================================

MODEL = "hybrid"           # "hybrid" or "fourier"

ALBEDO = 0.20             # Ground reflectance
MIN_SENSORS = 6           # Minimum valid sensors per ring
MIN_ELEVATION = 5         # Minimum solar elevation [deg]
IRRADIANCE_STEP = 10.0    # DNI and DHI grid step [W/m²]
MAX_DHI = 1500.0          # Maximum diffuse irradiance [W/m²]
ANGLE_STEP = 5            # Orientation grid resolution [deg]


if MODEL not in ("hybrid", "fourier"):
    raise ValueError(
        "Choose 'hybrid' or 'fourier'."
    )


# ============================================================
# 2. Sensor geometry
# ============================================================

SENSORS = channel_map()

AZ = SENSORS["azimuth_deg"].fillna(0).to_numpy()
TILT = SENSORS["tilt_deg"].to_numpy()


# ============================================================
# 3. Fourier regression
# ============================================================

def fourier_basis(azimuth):
    """Create the Fourier basis for K = 2."""

    a = np.deg2rad(azimuth)

    return np.stack(
        [
            np.ones_like(a),
            np.cos(a),
            np.sin(a),
            np.cos(2 * a),
            np.sin(2 * a)
        ],
        axis=-1
    )


def fit_ring(values, tilt):
    """Calculate the Fourier coefficients of one sensor ring."""

    # Select valid measurement values
    valid = (TILT == tilt) & np.isfinite(values)

    # Check the number of available sensors
    if valid.sum() < MIN_SENSORS:
        return None

    # Create the Fourier design matrix
    basis = fourier_basis(AZ[valid])

    # Determine the coefficients using least squares
    coeff, _, rank, _ = np.linalg.lstsq(
        basis,
        values[valid],
        rcond=None
    )

    # Five independent coefficients are required
    if rank < 5:
        return None

    return coeff


# ============================================================
# 4. Tilt interpolation
# ============================================================

def interpolate_tilt(v0, v45, v90, tilt):
    """
    Interpolate between 0, 45 and 90 degrees.

    Mathematical model:
        E(beta) = A + C*cos(beta) + S*sin(beta)
    """

    root = np.sqrt(2)

    # Determine the interpolation coefficients
    a = (v0 + v90 - root * v45) / (2 - root)
    c = v0 - a
    s = v90 - a

    # Convert the tilt angle to radians
    b = np.deg2rad(tilt)

    # Calculate the interpolated value
    return a + c * np.cos(b) + s * np.sin(b)


# ============================================================
# 5. Physical irradiance model
# ============================================================

def poa_factors(azimuth, tilt, zenith, sun_azimuth):
    """
    Calculate the isotropic plane-of-array model factors.

    Physical model:
        E = DNI * x + DHI * y
    """

    # Convert angles to radians
    b = np.deg2rad(tilt)
    z = np.deg2rad(zenith)
    delta = np.deg2rad(azimuth - sun_azimuth)

    # Projection of direct solar radiation
    projection = np.cos(b) * np.cos(z)

    projection = projection + (
        np.sin(b)
        * np.sin(z)
        * np.cos(delta)
    )

    # Sky and ground view factors
    sky = (1 + np.cos(b)) / 2
    ground = (1 - np.cos(b)) / 2

    # Direct irradiance factor
    x = (
        np.maximum(0, projection)
        + ALBEDO * ground * np.cos(z)
    )

    # Diffuse irradiance factor
    y = sky + ALBEDO * ground

    return x, y


def fit_physics(values, x, y, time):
    """Estimate DNI and DHI from the available PV sensors."""

    # Select valid measurement values
    valid = np.isfinite(values)

    # Extraterrestrial normal irradiance
    limit = get_extra_radiation(time)

    # Possible DNI values
    dni = np.arange(
        0,
        limit,
        IRRADIANCE_STEP
    )

    # Remaining irradiance for each DNI candidate
    remaining = (
        values[valid]
        - dni[:, None] * x[valid]
    )

    diffuse = y[valid]

    # Determine the best DHI for each DNI candidate
    dhi = (
        remaining @ diffuse
    ) / (
        diffuse @ diffuse
    )

    # Round DHI to the selected irradiance grid
    dhi = IRRADIANCE_STEP * np.round(
        dhi / IRRADIANCE_STEP
    )

    # Limit the physical parameter range
    dhi = np.clip(dhi, 0, MAX_DHI)

    # Calculate the remaining prediction errors
    errors = (
        remaining
        - dhi[:, None] * diffuse
    )

    # Find the smallest sum of squared errors
    best = np.argmin(
        (errors ** 2).sum(axis=1)
    )

    return dni[best], dhi[best]


# ============================================================
# 6. Model fitting
# ============================================================

def fit_model(values, sun=None, model_name=None):
    """
    Fit the selected model for one measurement timestamp.

    The empirical model uses measured irradiance.
    The hybrid model uses physical model residuals.
    """

    if model_name is None:
        model_name = MODEL
    if model_name not in ("hybrid", "fourier"):
        raise ValueError("Unknown model.")

    # Arrange all channels in the correct sensor order
    row = values.reindex(
        SENSORS.index
    ).to_numpy(dtype=float)

    # Check the horizontal reference sensor
    if not np.isfinite(row[0]):
        return None

    # Store the selected model
    model = {
        "name": model_name
    }

    # Physical model for hybrid reconstruction
    if model_name == "hybrid":

        # Check the solar position timestamp
        if sun is None or sun.name != values.name:
            raise ValueError(
                "Use the solar position at the measurement time."
            )

        # Read solar position
        z = sun["apparent_zenith"]
        az = sun["azimuth"]
        height = sun["elevation"]

        # Check solar position values
        if not np.isfinite([z, az, height]).all():
            return None

        if height < 0:
            return None

        # Calculate the physical model factors
        x, y = poa_factors(
            AZ,
            TILT,
            z,
            az
        )

        # Estimate DNI and DHI
        dni, dhi = fit_physics(
            row,
            x,
            y,
            values.name
        )

        # Store the physical model parameters
        model.update(
            zenith=z,
            sun_azimuth=az,
            dni=dni,
            dhi=dhi
        )

        # Calculate the residuals
        row = row - (dni * x + dhi * y)

    # Horizontal reference value
    model["v0"] = row[0]

    # Fourier coefficients for both sensor rings
    model["c45"] = fit_ring(row, 45)
    model["c90"] = fit_ring(row, 90)

    # Check whether both rings are available
    if model["c45"] is None or model["c90"] is None:
        return None

    return model


# ============================================================
# 7. Irradiance reconstruction
# ============================================================

def reconstruct(model, azimuth, tilt, clip=True):
    """
    Calculate irradiance for arbitrary surface orientations.

    Parameters:
        model     Fitted model parameters
        azimuth   Surface azimuth in degrees
        tilt      Surface tilt in degrees
        clip      Limit negative model predictions to zero

    Returns:
        Reconstructed irradiance in W/m²
    """

    # Create compatible angle arrays
    a, b = np.broadcast_arrays(
        np.asarray(azimuth, dtype=float),
        np.asarray(tilt, dtype=float)
    )

    # Check input angles
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError(
            "Angles must be finite."
        )

    if np.any((b < 0) | (b > 90)):
        raise ValueError(
            "Tilt must be between 0 and 90 degrees."
        )

    # Preserve missing model results
    if model is None:
        return np.full(a.shape, np.nan)

    # Periodic azimuth
    a = a % 360

    # Fourier reconstruction of both sensor rings
    basis = fourier_basis(a)

    v45 = basis @ model["c45"]
    v90 = basis @ model["c90"]

    # Interpolate between the three tilt angles
    estimate = interpolate_tilt(
        model["v0"],
        v45,
        v90,
        b
    )

    # Add the physical component for the hybrid model
    if model["name"] == "hybrid":

        x, y = poa_factors(
            a,
            b,
            model["zenith"],
            model["sun_azimuth"]
        )

        estimate = (
            estimate
            + model["dni"] * x
            + model["dhi"] * y
        )

    # Limit negative model predictions
    if clip:
        return np.maximum(0, estimate)

    return estimate


# ============================================================
# 8. Orientation grid
# ============================================================

def angle_grid(step):
    """Create an azimuth and tilt grid."""

    # Check the angular resolution
    if (
        not isinstance(step, int)
        or step <= 0
        or 90 % step != 0
    ):
        raise ValueError(
            "Use a positive integer step that divides 90."
        )

    # Azimuth from 0 to less than 360 degrees
    azimuth = np.arange(0, 360, step)

    # Tilt from 0 to 90 degrees
    tilt = np.arange(0, 91, step)

    return np.meshgrid(azimuth, tilt)


def calculate_map(model, step=ANGLE_STEP):
    """
    Calculate the complete instantaneous orientation map.

    Rows:
        Tilt angles

    Columns:
        Azimuth angles

    Values:
        Irradiance in W/m²
    """

    a, b = angle_grid(step)

    values = reconstruct(
        model,
        a,
        b
    )

    return pd.DataFrame(
        values,
        index=b[:, 0],
        columns=a[0]
    )


# ============================================================
# 9. Time-dependent model fitting
# ============================================================

def fit_period(period, min_elevation=MIN_ELEVATION):
    """Fit the model for all selected measurement timestamps."""

    # Use the original measurement resolution
    if "counts" in period:
        raise ValueError(
            "Pass prepare_period() output before resampling."
        )

    # Sort the measurement data chronologically
    pv = period["irradiance"].sort_index()

    sun = period["sun"]

    # Check for duplicate timestamps
    if pv.index.has_duplicates or sun.index.has_duplicates:
        raise ValueError(
            "Duplicate timestamps found."
        )

    # Align solar position and measurement timestamps
    sun = sun.reindex(pv.index)

    # Store the fitted model parameters
    models = {}

    for time, values in pv.iterrows():

        position = sun.loc[time]

        height = position["elevation"]

        # Check the minimum solar elevation
        if pd.isna(height) or height < min_elevation:

            models[time] = None

        else:

            models[time] = fit_model(
                values,
                position
            )

    return models


# ============================================================
# 10. Irradiance time series of a selected surface
# ============================================================

def surface_series(models, azimuth, tilt):
    """
    Calculate the irradiance time series of one fixed surface.

    Returns:
        DataFrame with UTC timestamps and irradiance in W/m²
    """

    values = []

    for model in models.values():

        value = reconstruct(
            model,
            azimuth,
            tilt
        )

        values.append(float(value))

    return pd.DataFrame(
        {"surface": values},
        index=pd.DatetimeIndex(models.keys())
    )


# ============================================================
# 11. Cumulative irradiation map
# ============================================================

def cumulative_map(models, step=ANGLE_STEP):
    """
    Calculate cumulative irradiation for all orientations.

    Integration method:
        Trapezoidal rule

    Returns:
        Cumulative irradiation map in Wh/m²
        Valid integration duration in hours
    """

    # Create the orientation grid
    a, b = angle_grid(step)

    # Initialize the cumulative irradiation
    total = np.zeros(a.shape)

    previous = None
    last_time = None

    hours = 0.0

    for time, model in models.items():

        # Interrupt integration at missing measurements
        if model is None:

            previous = None

            continue

        # Reconstruct the current orientation map
        current = reconstruct(
            model,
            a,
            b
        )

        # Integrate consecutive measurement maps
        if previous is not None and time - last_time == STEP:

            # Convert the measurement interval to hours
            dt = STEP.total_seconds() / 3600

            # Trapezoidal integration
            total += (
                previous + current
            ) * 0.5 * dt

            # Add the valid integration duration
            hours += dt

        # Store the current measurement
        previous = current
        last_time = time

    # Check whether integration was possible
    if hours == 0:
        total[:] = np.nan

    # Create the final irradiation map
    energy_map = pd.DataFrame(
        total,
        index=b[:, 0],
        columns=a[0]
    )

    return energy_map, hours
