import pandas as pd

from solsens.processing.data_quality import STEP, irradiance_range


# Electrical parameters
ADC_STEP_V = 15.625e-6
SHUNT_OHM = 10.0
ISC_A = 25.2e-3

# Relative temperature coefficient [1/K]
GAMMA = 11.4e-6 / ISC_A


# Project calibration factors for ADC differences, keyed by CSV header.
CHANNEL_FACTORS = {
    "ch00": 1.0067,  # Zenit
    "ch01": 0.9990,  # N45
    "ch02": 1.0310,  # NO45
    "ch03": 0.9882,  # O45
    "ch04": 0.9843,  # SO45
    "ch05": 0.9914,  # S45
    "ch06": 0.9928,  # SW45
    "ch07": 0.9898,  # W45
    "ch08": 1.0097,  # NW45
    "ch09": 0.9791,  # N90
    "ch10": 1.0168,  # NO90
    "ch11": 1.0077,  # O90
    "ch12": 1.0198,  # SO90
    "ch13": 1.0112,  # S90
    "ch14": 0.9693,  # SW90
    "ch15": 0.9915,  # W90
    "ch16": 1.0162,  # NW90
}


# NTC sensor assignment
NTC = {
    "t_zenit_cC": "ch00",
    "t_s45_cC": "ch05",
    "t_n90_cC": "ch09",
    "t_s90_cC": "ch13",
}


def nominal_irradiance(pv):
    """Convert ADC values to nominal irradiance in W/m²."""

    # Voltage across the shunt resistor [V]
    voltage = pv * ADC_STEP_V

    # PV cell current [A]
    current = voltage / SHUNT_OHM

    # Nominal irradiance [W/m²]
    return 1000 * current / ISC_A


def fit_heating(reference, measured):
    """Determine the empirical heating coefficient."""

    # Select complete reference measurements
    valid = (
        reference.notna().all(axis=1)
        & measured.notna().all(axis=1)
    )

    # Use sufficiently bright measurement conditions
    valid &= reference.max(axis=1) >= 20

    # A temperature fit needs different irradiance values
    valid &= (
        reference.max(axis=1)
        > reference.min(axis=1)
    )

    light = reference.loc[valid]
    temp = measured.loc[valid]

    if light.empty:
        return float("nan"), 0

    # Remove the common irradiance level
    x = light.sub(
        light.mean(axis=1),
        axis=0
    )

    # Remove the common temperature level
    y = temp.sub(
        temp.mean(axis=1),
        axis=0
    )

    # Linear regression through the origin
    k = (x * y).sum().sum() / (x * x).sum().sum()

    return k, len(light)


def calculate_irradiance(result):
    """Convert ADC differences, calibrate each channel and correct its temperature."""

    data = result["data"]

    nominal = nominal_irradiance(result["pv"])
    factors = pd.Series(CHANNEL_FACTORS).loc[nominal.columns]
    calibrated = nominal.mul(factors, axis="columns")

    # Read the four NTC temperatures
    measured = data.reindex(
        columns=list(NTC)
    )

    measured = measured.rename(columns=NTC)

    # Convert centidegrees to degrees Celsius
    measured = measured / 100

    # Number of samples in ten minutes
    samples = int(600 / STEP.total_seconds())

    # Only the heating model uses a nonnegative signal.
    mean_pv = calibrated.clip(lower=0).rolling(
        "10min",
        min_periods=samples
    ).mean()

    # Select the four reference cells
    reference = mean_pv[measured.columns]

    # Determine the heating coefficient
    k, fit_count = fit_heating(
        reference,
        measured
    )

    # Prepare the temperature DataFrame
    temperature = pd.DataFrame(
        index=nominal.index,
        columns=nominal.columns,
        dtype=float
    )

    # Estimate the temperatures of the remaining cells
    if k > 0:

        base = (
            measured - k * reference
        ).mean(axis=1, skipna=False)

        temperature = (k * mean_pv).add(
            base,
            axis=0
        )

    # Use measured temperatures at the NTC positions
    temperature[measured.columns] = measured

    # Calculate the temperature correction factor
    factor = 1 + GAMMA * (temperature - 25)

    # Calculate corrected irradiance
    corrected = calibrated / factor.where(factor > 0)

    # Combined calibration and temperature effect relative to nominal irradiance.
    change_pct = (
        100 * (corrected - nominal)
        / nominal.where(nominal >= 20)
    )

    return {
        "nominal": nominal,
        "calibrated": calibrated,
        "temperature": temperature,
        "measured": measured,
        "corrected": corrected,
        "change_pct": change_pct,
        "k": k,
        "fit_count": fit_count,
        "range": irradiance_range(corrected),
    }
