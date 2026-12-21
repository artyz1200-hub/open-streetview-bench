"""Little planets: a full 360 photo wrapped into a ball, with the segmentation mask on one half."""
import io

import numpy as np
from PIL import Image

from .config import CACHE
from .metrics import CODES
from .projection import sample_bilinear, view_grid

DIR = CACHE / "planets"
VIEW = 768
DIRECTIONS = [(0, 0), (90, 0), (180, 0), (270, 0), (0, 90), (0, -90)]     # yaw and pitch, 100 degrees wide each


def panorama(row, tag):
    """The full 360 photo of one side of a pair, 4096 x 2048 (cached)."""
    path = DIR / f"{row.pair_id}_{tag}.jpg"
    if not path.exists():
        from .sources import mapillary, panoramax
        import pandas as pd
        im = pd.Series({k: getattr(row, f"{tag}_{k}") for k in ["id", "is_pano"]} | {"image_url": row.pnx_image_url})
        data = {"mly": mapillary, "pnx": panoramax}[tag].download(im)
        DIR.mkdir(parents=True, exist_ok=True)
        Image.open(io.BytesIO(data)).convert("RGB").resize((4096, 2048), Image.LANCZOS).save(path, quality=93)
    return Image.open(path)


def rotation_view(yaw, pitch, size=VIEW, hfov=100):
    """Longitude and latitude seen by a square view that is turned by yaw and pitch (degrees)."""
    lon, lat = view_grid((size, size), hfov, 0)
    v = np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)], -1)
    p = np.radians(pitch)
    y, z = v[..., 1] * np.cos(p) + v[..., 2] * np.sin(p), -v[..., 1] * np.sin(p) + v[..., 2] * np.cos(p)
    return np.arctan2(v[..., 0], z) + np.radians(yaw), np.arcsin(np.clip(y, -1, 1))


def pano_mask(name, pano, seg, lut):
    """Group mask of a whole panorama: segment level, upward and downward views, keep the most central view per pixel."""
    path = DIR / f"{name}_mask.png"
    if path.exists():
        return np.asarray(Image.open(path))
    arr, H, W = np.asarray(pano), 1024, 2048
    lon, lat = np.meshgrid((np.arange(W) + 0.5) / W * 2 * np.pi - np.pi, np.pi / 2 - (np.arange(H) + 0.5) / H * np.pi)
    d = np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)], -1)
    out, best = np.full((H, W), CODES["other"], np.uint8), np.full((H, W), -1.0)
    f = 0.5 * VIEW / np.tan(np.radians(50))
    for yaw, pitch in DIRECTIONS:
        view = sample_bilinear(arr, *rotation_view(yaw, pitch)).round().astype(np.uint8)
        codes = lut[seg.predict(Image.fromarray(view))]
        a, p = np.radians(yaw), np.radians(pitch)
        x, z0 = d[..., 0] * np.cos(a) - d[..., 2] * np.sin(a), d[..., 0] * np.sin(a) + d[..., 2] * np.cos(a)
        y, z = d[..., 1] * np.cos(p) - z0 * np.sin(p), d[..., 1] * np.sin(p) + z0 * np.cos(p)
        with np.errstate(divide="ignore", invalid="ignore"):
            u, v = f * x / z + VIEW / 2, VIEW / 2 - f * y / z
        ok = (z > 0) & (u >= 0) & (u < VIEW) & (v >= 0) & (v < VIEW) & (z > best)
        out[ok], best[ok] = codes[v[ok].astype(int), u[ok].astype(int)], z[ok]
    Image.fromarray(out).save(path)
    return out


def planet(arr, size, turn=0, zoom=0.42, nearest=False):
    """Stereographic view from above: the ground is in the middle, the sky is outside."""
    t = (np.arange(size) + 0.5) / size * 2 - 1
    x, y = np.meshgrid(t, t)
    r = np.hypot(x, y) / zoom
    lat = 2 * np.arctan(r) - np.pi / 2
    lon = (np.arctan2(x, -y) + np.radians(turn) + np.pi) % (2 * np.pi) - np.pi
    if nearest:
        h, w = arr.shape[:2]
        return arr[np.clip(((0.5 - lat / np.pi) * h).astype(int), 0, h - 1), ((lon / (2 * np.pi) + 0.5) * w).astype(int) % w]
    return sample_bilinear(arr, lon, lat).round().astype(np.uint8)
