"""Same place, two sources: find image pairs that look the same way."""
import io

import numpy as np
import pandas as pd
from PIL import Image
from scipy.spatial import cKDTree

from . import geo
from .config import CACHE, CFG
from .projection import angle_diff, equirect_to_view

P = CFG["pairs"]


def places(city, points, imgs):
    """Street points covered by both sources, thinned to 50 m. Used only to choose the cities."""
    r = CFG["coverage"]["radius_m"]
    both = points[np.logical_and.reduce([geo.covered(points, g, r) for g in imgs.values()])]
    order = np.random.default_rng(CFG["seed"]).permutation(len(both))
    return both.iloc[geo.thin(both[["x", "y"]].to_numpy(), P["min_spacing_m"], order)]


def select_cities(counts):
    """Rule from config.yaml. counts = {city: number of places}."""
    s = CFG["city_selection"]
    ok = sorted((c for c in counts if counts[c] >= s["min_places"])  # a missing value (nan) never passes
                , key=lambda c: (-counts[c], c))
    first = []
    for c in ok:
        if CFG["cities"][c]["country"] not in {CFG["cities"][x]["country"] for x in first}:
            first.append(c)
    return (first + [c for c in ok if c not in first])[:s["max_cities"]]


def usable(g):
    """Images that can be part of a pair: real date, known heading, no portrait photos."""
    portrait = ~g.is_pano & (g.width < g.height)
    return g[g.date_ok & g.heading.notna() & ~portrait].reset_index(drop=True)


def candidates(points, a, b):
    """Best valid image pair for each street point. a = Mapillary, b = Panoramax."""
    near = cKDTree(geo.xy(a)).sparse_distance_matrix(cKDTree(geo.xy(b)), P["max_pair_distance_m"], output_type="coo_matrix")
    c = pd.DataFrame({"a": near.row, "b": near.col, "distance_m": near.data})
    pa, pb = a.is_pano.to_numpy()[c.a], b.is_pano.to_numpy()[c.b]
    ha, hb = a.heading.to_numpy()[c.a], b.heading.to_numpy()[c.b]
    c["pair_type"] = np.select([pa & pb, pa | pb], ["360+360", "360+flat"], "flat+flat")
    c["heading_diff"] = np.where(pa | pb, 0.0, angle_diff(ha, hb))
    c = c[c.heading_diff <= P["max_heading_diff_deg"]].copy()
    ta, tb = a.captured_at.to_numpy()[c.a], b.captured_at.to_numpy()[c.b]
    c["date_gap_days"] = np.abs((ta - tb) / np.timedelta64(1, "D"))
    c["same_season"] = a.season.to_numpy()[c.a] == b.season.to_numpy()[c.b]
    mid = (geo.xy(a)[c.a] + geo.xy(b)[c.b]) / 2
    dist, c["point"] = cKDTree(points[["x", "y"]].to_numpy()).query(mid)
    c = c[dist <= CFG["coverage"]["radius_m"]]
    c = c.sort_values(["same_season", "date_gap_days", "distance_m", "a", "b"], ascending=[False, True, True, True, True])
    return c.drop_duplicates("point")


def choose(points, cand, n):
    """Random places, at least 50 m apart, roads and footpaths in turn."""
    cand = cand.merge(points, left_on="point", right_index=True)
    cand = cand.sample(frac=1, random_state=CFG["seed"]).reset_index(drop=True)
    left = {k: list(cand.index[cand.kind == k]) for k in ["road", "footpath"]}
    xy, picked, used = cand[["x", "y"]].to_numpy(), [], set()
    turn = ["road", "footpath"]
    while len(picked) < n and any(left.values()):
        k = turn[0]
        turn = turn[::-1]
        while left[k]:
            i = left[k].pop(0)
            ids = {("a", cand.a[i]), ("b", cand.b[i])}
            if ids & used or (picked and np.hypot(*(xy[picked] - xy[i]).T).min() < P["min_spacing_m"]):
                continue
            picked.append(i)
            used |= ids
            break
    return cand.loc[picked]


def find(city):
    """Pair table for one city, one row per place."""
    points = geo.sample_points(geo.streets(city), CFG["coverage"]["step_m"])
    a, b = (usable(geo.images(city, s)) for s in ["Mapillary", "Panoramax"])
    if not len(a) or not len(b):
        return pd.DataFrame()
    c = choose(points, candidates(points, a, b), P["per_city"])
    rows = []
    for i, r in enumerate(c.itertuples()):
        m, p = a.loc[r.a], b.loc[r.b]
        flat = [x for x in (m, p) if not x.is_pano]
        row = {"pair_id": f"{city}_{i + 1:02d}", "city": city, "kind": r.kind, "x": r.x, "y": r.y, "pair_type": r.pair_type,
               "distance_m": r.distance_m, "heading_diff": r.heading_diff, "date_gap_days": r.date_gap_days,
               "same_season": r.same_season, "azimuth": flat[0].heading if flat else r.bearing}
        for tag, im in [("mly", m), ("pnx", p)]:
            row |= {f"{tag}_{k}": im[k] for k in ["id", "lon", "lat", "heading", "is_pano", "camera_type", "hfov",
                                                  "season", "author", "license", "license_url", "page_url", "image_url"]}
            row[f"{tag}_date"] = im.captured_at.strftime("%Y-%m-%d")
        rows.append(row)
    return pd.DataFrame(rows)


def view_path(pair_id, tag):
    return CACHE / "views" / f"{pair_id}_{tag}.jpg"


def make_view(row, tag):
    """Download one side of a pair and save the photo used for all measurements (long side 1024 px)."""
    out = view_path(row.pair_id, tag)
    if out.exists():
        return
    from .sources import mapillary, panoramax
    im = pd.Series({k: getattr(row, f"{tag}_{k}") for k in ["id", "is_pano", "image_url", "heading"]})
    data = {"mly": mapillary, "pnx": panoramax}[tag].download(im)
    img = Image.open(io.BytesIO(data)).convert("RGB")
    if im.is_pano:
        if abs(img.width / img.height - 2) > 0.02:
            raise ValueError(f"{row.pair_id} {tag}: not a full 360 image, {img.size}")
        img = equirect_to_view(img, im.heading, row.azimuth, P["view_hfov_deg"], tuple(P["view_size"]))
    else:
        k = P["view_size"][0] / max(img.size)
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out.with_suffix(".tmp.jpg"), quality=93)
    out.with_suffix(".tmp.jpg").replace(out)
