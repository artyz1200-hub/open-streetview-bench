"""Image sources. Each one returns the same table, see COLUMNS."""
import numpy as np
import pandas as pd

from ..config import CFG

COLUMNS = ["source", "id", "lon", "lat", "captured_at", "heading", "is_pano", "camera_type", "hfov", "hfov_known",
           "width", "height", "author", "author_id", "license", "license_url", "page_url", "image_url", "sequence"]


def finish(rows):
    """Common clean-up: types, duplicates, and a flag for impossible dates."""
    df = pd.DataFrame(rows, columns=COLUMNS).drop_duplicates("id").reset_index(drop=True)
    df["captured_at"] = pd.to_datetime(df["captured_at"], utc=True, errors="coerce", format="mixed")
    for c in ["lon", "lat", "heading", "hfov", "width", "height"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    df["is_pano"] = df["is_pano"].astype(bool)
    df["hfov_known"] = df["hfov"].notna()
    ref = pd.Timestamp(CFG["dates"]["reference"], tz="UTC") + pd.Timedelta(days=1)
    first = pd.Timestamp(year=CFG["dates"]["min_year"], month=1, day=1, tz="UTC")
    df["date_ok"] = df["captured_at"].between(first, ref).to_numpy()
    df["season"] = np.where(df["date_ok"], season(df["captured_at"].dt.month), "unknown")
    return df


def season(month):
    names = np.array(["winter", "winter", "spring", "spring", "spring", "summer", "summer", "summer",
                      "autumn", "autumn", "autumn", "winter"])
    m = pd.Series(month).fillna(1).astype(int).to_numpy()
    return names[m - 1]
