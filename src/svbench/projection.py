"""Cut a normal perspective photo out of a 360 (equirectangular) image."""
import numpy as np
from PIL import Image


def view_grid(size, hfov_deg, yaw_deg):
    """Longitude and latitude (radians) seen by each output pixel. The camera is level."""
    w, h = size
    f = 0.5 * w / np.tan(np.radians(hfov_deg) / 2)
    x, y = np.meshgrid(np.arange(w) + 0.5 - w / 2, np.arange(h) + 0.5 - h / 2)
    lon = np.arctan2(x, f) + np.radians(yaw_deg)
    lat = np.arctan2(-y, np.hypot(x, f))
    return lon, lat


def sample_bilinear(pano, lon, lat):
    ph, pw = pano.shape[:2]
    u = (lon / (2 * np.pi) + 0.5) * pw - 0.5            # yaw 0 is the centre column
    v = np.clip((0.5 - lat / np.pi) * ph - 0.5, 0, ph - 1)
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    du, dv = (u - u0)[..., None], (v - v0)[..., None]
    u1, v1 = (u0 + 1) % pw, np.minimum(v0 + 1, ph - 1)
    u0 = u0 % pw
    p = pano.astype(np.float32)
    top = p[v0, u0] * (1 - du) + p[v0, u1] * du
    low = p[v1, u0] * (1 - du) + p[v1, u1] * du
    return top * (1 - dv) + low * dv


def equirect_to_view(img, heading_center, azimuth, hfov_deg=90, size=(1024, 768), oversample=2):
    """Perspective view looking at compass azimuth. heading_center is the azimuth of the image centre."""
    pano = np.asarray(img.convert("RGB"))
    big = (size[0] * oversample, size[1] * oversample)
    lon, lat = view_grid(big, hfov_deg, (azimuth - heading_center) % 360)
    out = np.clip(np.rint(sample_bilinear(pano, lon, lat)), 0, 255).astype(np.uint8)
    return Image.fromarray(out).resize(size, Image.BOX)


def angle_diff(a, b):
    """Smallest difference between two compass angles, 0..180."""
    return np.abs((np.asarray(a, float) - np.asarray(b, float) + 180) % 360 - 180)


def crop_to_hfov(arr, hfov_from, hfov_to):
    """Centre crop of a perspective image so that it shows a narrower horizontal angle."""
    k = np.tan(np.radians(hfov_to) / 2) / np.tan(np.radians(hfov_from) / 2)
    if k >= 1:
        return arr
    h, w = arr.shape[:2]
    cw, ch = max(1, round(w * k)), max(1, round(h * k))
    return arr[(h - ch) // 2:(h - ch) // 2 + ch, (w - cw) // 2:(w - cw) // 2 + cw]
