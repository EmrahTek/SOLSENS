import pandas as pd


def load_locations(path):
    """Load the official swisstopo location data."""

    names = {
        "PLZ4": "postal_code",
        "Zusatzziffer": "suffix",
        "ZIP_ID": "zip_id",
        "Ortschaftsname": "locality",
        "Gemeindename": "municipality",
        "BFS-Nr": "bfs_id",
        "Kantonskürzel": "canton",
        "E": "longitude",
        "N": "latitude",
    }

    places = pd.read_csv(
        path,
        sep=";",
        encoding="utf-8-sig",
        dtype="string",
        usecols=list(names)
    )

    # Translate the column names
    places = places.rename(columns=names)

    # Convert coordinates to numeric values
    for name in ["longitude", "latitude"]:

        places[name] = pd.to_numeric(
            places[name],
            errors="coerce"
        )

    # Check the WGS84 coordinate limits
    valid = (
        places["longitude"].between(-180, 180)
        & places["latitude"].between(-90, 90)
    )

    if not valid.fillna(False).all():
        raise ValueError(
            "Bitte die WGS84-Koordinaten prüfen."
        )

    return places.sort_values([
        "postal_code",
        "locality",
        "municipality"
    ])


def search_locations(places, query):
    """Search by postal code, locality or municipality."""

    text = (
        places["postal_code"]
        + " "
        + places["locality"]
    )

    text = (
        text
        + " "
        + places["municipality"]
        + " "
        + places["canton"].fillna("")
    )

    matches = text.str.contains(
        str(query).strip(),
        case=False,
        regex=False,
        na=False
    )

    return places.loc[matches].reset_index(drop=True)
