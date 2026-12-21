"""Study windows, area splitting, street sampling, coverage."""
import math
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import box

from .config import CACHE, CFG
from .net import CellTooHeavy


def window(city):
    """(bbox in degrees, bounds in UTM metres) of the square window of a city."""
    c, half = CFG["cities"][city], CFG["window_m"] / 2
    x, y = Transformer.from_crs(4326, c["utm"], always_xy=True).transform(c["lon"], c["lat"])
    utm = (x - half, y - half, x + half, y + half)
    west, south, east, north = Transformer.from_crs(c["utm"], 4326, always_xy=True).transform_bounds(*utm)
    return (west, south, east, north), utm


def split_bbox(bbox, n=2):
    """Split a bbox into n x n cells that tile it exactly."""
    w, s, e, t = bbox
    xs, ys = np.linspace(w, e, n + 1), np.linspace(s, t, n + 1)
    return [(float(xs[i]), float(ys[j]), float(xs[i + 1]), float(ys[j + 1])) for j in range(n) for i in range(n)]


def crawl(bbox, fetch, limit, start=3, max_depth=5, workers=4):
    """Collect all items of an area. A full or failed cell is split into 4."""
    def one(cell, depth=0):
        try:
            data = fetch(cell)
            if len(data) < limit:
                return data
        except CellTooHeavy:
            data = None
        if depth >= max_depth:
            raise RuntimeError(f"cell is still full or failing at depth {depth}: {cell}")
        return [x for sub in split_bbox(cell) for x in one(sub, depth + 1)]

    with ThreadPoolExecutor(workers) as ex:
        return [x for part in ex.map(one, split_bbox(bbox, start)) for x in part]


def to_utm(df, city):
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=4326).to_crs(CFG["cities"][city]["utm"])


def available(city, source):
    """False if the metadata of this window could not be collected completely. Such numbers are reported as not measured."""
    return (CACHE / "tables" / f"images_{city}_{source}.parquet").exists()


def images(city, source):
    """All images of one source inside the window, in UTM metres (cached)."""
    path = CACHE / "tables" / f"images_{city}_{source}.parquet"
    if not path.exists():
        from .sources import mapillary, panoramax
        bbox, (x0, y0, x1, y1) = window(city)
        g = to_utm({"Mapillary": mapillary, "Panoramax": panoramax}[source].search(bbox), city)
        g = g[g.geometry.x.between(x0, x1) & g.geometry.y.between(y0, y1)].reset_index(drop=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        g.to_parquet(path)
    return gpd.read_parquet(path)


def streets(city):
    """Undirected OSM street segments of the window, with kind = road or footpath (cached)."""
    path = CACHE / "tables" / f"streets_{city}.parquet"
    if not path.exists():
        import osmnx as ox
        ox.settings.cache_folder = str(CACHE / "osmnx")
        bbox, utm = window(city)
        g = ox.graph_from_bbox(bbox, network_type="all_public", retain_all=True, truncate_by_edge=True)
        g = ox.convert.to_undirected(g)                      # a two-way street is counted once
        e = ox.graph_to_gdfs(g, nodes=False).to_crs(CFG["cities"][city]["utm"]).reset_index()
        e["highway"] = [h[0] if isinstance(h, list) else h for h in e["highway"]]
        e["kind"] = np.where(e.highway.isin(CFG["coverage"]["footpath_types"]), "footpath", "road")
        e = gpd.clip(e[["highway", "kind", "geometry"]], box(*utm)).explode(index_parts=False)
        e = e[e.geom_type == "LineString"].reset_index(drop=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        e.to_parquet(path)
    return gpd.read_parquet(path)


def water(city):
    """OSM water areas for maps (cached)."""
    path = CACHE / "tables" / f"water_{city}.parquet"
    if not path.exists():
        import osmnx as ox
        ox.settings.cache_folder = str(CACHE / "osmnx")
        bbox, utm = window(city)
        try:
            w = ox.features_from_bbox(bbox, {"natural": "water", "waterway": ["riverbank", "dock"]})
            w = w[w.geom_type.isin(["Polygon", "MultiPolygon"])][["geometry"]].to_crs(CFG["cities"][city]["utm"])
            w = gpd.clip(w.reset_index(drop=True), box(*utm))
        except ox._errors.InsufficientResponseError:
            w = gpd.GeoDataFrame(geometry=[], crs=CFG["cities"][city]["utm"])
        w.to_parquet(path)
    return gpd.read_parquet(path)


def sample_points(lines, step=10):
    """Midpoints of ~step-long pieces along each line, with the length each point stands for."""
    rows = []
    for geom, kind in zip(lines.geometry, lines.kind):
        n = max(1, round(geom.length / step))
        d = geom.length / n
        for i in range(n):
            p = geom.interpolate((i + 0.5) * d)
            a, b = geom.interpolate(max(0, (i + 0.5) * d - 2)), geom.interpolate(min(geom.length, (i + 0.5) * d + 2))
            rows.append((p.x, p.y, kind, d, math.degrees(math.atan2(b.x - a.x, b.y - a.y)) % 360))
    return pd.DataFrame(rows, columns=["x", "y", "kind", "len_m", "bearing"])


def xy(g):
    return np.c_[g.geometry.x, g.geometry.y] if len(g) else np.empty((0, 2))


def covered(points, imgs, radius):
    """True for each point that has an image within radius metres."""
    if not len(imgs):
        return np.zeros(len(points), bool)
    return np.isfinite(cKDTree(xy(imgs)).query(points[["x", "y"]].to_numpy(), distance_upper_bound=radius)[0])


def first_seen(points, imgs, radius):
    """Date of the oldest image within radius metres of each point, NaT if there is none. Images with a broken date are not used."""
    out = np.full(len(points), np.datetime64("NaT"), "datetime64[ns]")
    ok = imgs[imgs.date_ok]
    if len(ok):
        t = ok.captured_at.dt.tz_convert("UTC").dt.tz_localize(None).to_numpy("datetime64[ns]")
        near = cKDTree(xy(ok)).query_ball_point(points[["x", "y"]].to_numpy(), radius)
        for i, j in enumerate(near):
            if j:
                out[i] = t[j].min()
    return out


def thin(points_xy, spacing, order):
    """Greedy thinning: walk through points in the given order, keep those at least spacing apart."""
    keep, tree_pts = [], np.empty((0, 2))
    for i in order:
        p = points_xy[i]
        if not len(tree_pts) or np.min(np.hypot(*(tree_pts - p).T)) >= spacing:
            keep.append(i)
            tree_pts = np.vstack([tree_pts, p])
    return keep


def recent(imgs):
    cut = pd.Timestamp(CFG["dates"]["reference"], tz="UTC") - pd.DateOffset(years=CFG["dates"]["recent_years"])
    return imgs[imgs.date_ok & (imgs.captured_at >= cut)]
