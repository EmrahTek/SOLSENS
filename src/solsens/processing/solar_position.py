import pandas as pd

from pvlib.solarposition import (
    get_solarposition,
    sun_rise_set_transit_spa
)

from pvlib.irradiance import aoi


def classify_light(elevation):
    """Classify the lighting phase using solar elevation."""

    return pd.cut(

        elevation,

        bins=[
            -float("inf"),
            -18,
            -12,
            -6,
            0,
            float("inf")
        ],

        labels=[
            "Astronomical night",
            "Astronomical twilight",
            "Nautical twilight",
            "Civil twilight",
            "Daylight"
        ],

        right=False
    )

def incidence_angles(sun, channels):
    """Calculate the solar incidence angle for each PV cell."""

    angles = pd.DataFrame(index=sun.index)

    for channel, sensor in channels.iterrows():

        # Horizontal PV cell
        if sensor["tilt_deg"] == 0:

            angles[channel] = sun["zenith"]

        else:

            angles[channel] = aoi(

                surface_tilt=sensor["tilt_deg"],

                surface_azimuth=sensor["azimuth_deg"],

                solar_zenith=sun["zenith"],

                solar_azimuth=sun["azimuth"]
            )

    # Show incidence angles during geometric daylight
    return angles.where(
        sun["daylight"],
        axis=0
    )

def calculate_solar(result, location):
    """Calculate solar position and daily solar events."""

    # Use the original UTC measurement timestamps
    times = result["pv"].index

    if times.empty or times.tz is None:

        raise ValueError(
            "Solar analysis needs time-zone-aware measurements."
        )

    # Read the selected location
    lat = float(location["latitude"])
    lon = float(location["longitude"])

    # Calculate solar position
    sun = get_solarposition(
        times,
        lat,
        lon,
        method="nrel_numpy"
    )

    # Classify day, twilight and night
    sun["phase"] = classify_light(
        sun["elevation"]
    )

    sun["daylight"] = sun["elevation"] >= 0

    sun["night"] = sun["elevation"] < -18

    # Determine the local calendar days
    local = times.tz_convert("Europe/Zurich")

    days = local.normalize().unique()

    # Calculate sunrise, sunset and solar noon
    daily = sun_rise_set_transit_spa(
        days,
        lat,
        lon
    )

    # Calculate the theoretical daylight duration
    daily["day_length"] = (
        daily["sunset"] - daily["sunrise"]
    )

    daily.index = days.date

    return {

        "position": sun,

        "daily": daily,

        "aoi": incidence_angles(
            sun,
            result["channels"]
        ),
    }
