"""Mapillary API v4. The token goes into a header, so it never appears in URLs or logs."""
import math
import os

import pandas as pd
import requests
from dotenv import dotenv_values

from ..config import CACHE, ROOT
from ..geo import crawl
from ..net import CellTooHeavy, get, load_json, save_json
from . import finish

URL = "https://graph.mapillary.com"
LIMIT = 5000
FIELDS = ("id,captured_at,computed_geometry,geometry,compass_angle,computed_compass_angle,is_pano,camera_type,"
          "camera_parameters,width,height,creator,sequence")


def _headers():
    token = os.environ.get("MAPILLARY_TOKEN") or dotenv_values(ROOT / ".env").get("MAPILLARY_TOKEN")
    if not token:
        raise RuntimeError("No Mapillary token. Put it into .env as MAPILLARY_TOKEN=...")
    return {"Authorization": f"OAuth {token.strip()}"}


def _query(bbox, fields, limit):
    params = {"bbox": ",".join(f"{v:.6f}" for v in bbox), "fields": fields, "limit": limit}
    return get(f"{URL}/images", params, _headers(), timeout=90, tries=3).json()["data"]


def _dense_cell(bbox):
    """Very dense spots, cells of about 16 m.

    The server looks at 15,000 images near the cell. If it finds fewer than `limit` inside, it returns an error instead of
    what it found. So the largest limit that works is (within 1%) the number of images it can find there.
    """
    lo, hi, best = 0, LIMIT, []
    while hi - lo > max(1, 0.01 * lo):          # 1% is close enough and saves many slow requests
        mid = (lo + hi) // 2
        try:
            best = _query(bbox, FIELDS, mid)
            lo = max(mid, len(best))
        except requests.HTTPError as e:
            if "scan limit" not in str(e):
                raise
            hi = mid
    return best


def _cell(bbox):
    path = CACHE / "meta" / "mapillary" / ("_".join(f"{v:.6f}" for v in bbox) + ".json.gz")
    if path.exists():
        return load_json(path)
    try:
        data = _query(bbox, FIELDS, LIMIT)
    except requests.HTTPError as e:
        if "scan limit" in str(e) and bbox[2] - bbox[0] < 0.0003:
            data = _dense_cell(bbox)
        elif any(x in str(e) for x in ["scan limit", "HTTP 5", "HTTP 400", "timeout"]):
            raise CellTooHeavy(str(e)) from None
        else:
            raise
    save_json(path, data)
    return data


def hfov(im):
    """Horizontal field of view in degrees from camera_parameters (focal / longer side), or None."""
    cam, par, w, h = im.get("camera_type"), im.get("camera_parameters"), im.get("width"), im.get("height")
    if im.get("is_pano") or cam in ("spherical", "equirectangular"):
        return 360.0
    if not par or not w or not h or not par[0] or par[0] <= 0:
        return None
    half = 0.5 * w / max(w, h) / par[0]
    return math.degrees(2 * (half if cam == "fisheye" else math.atan(half)))


def search(bbox):
    rows = []
    for im in crawl(bbox, _cell, LIMIT, start=3):
        geom = im.get("computed_geometry") or im.get("geometry")
        if not geom:
            continue
        head = im.get("computed_compass_angle")
        head = im.get("compass_angle") if head is None else head
        who = im.get("creator") or {}
        rows.append({"source": "Mapillary", "id": str(im["id"]), "lon": geom["coordinates"][0],
                     "lat": geom["coordinates"][1], "captured_at": pd.to_datetime(im.get("captured_at"), unit="ms", utc=True),
                     "heading": head, "is_pano": bool(im.get("is_pano")), "camera_type": im.get("camera_type"),
                     "hfov": hfov(im), "width": im.get("width"), "height": im.get("height"),
                     "author": who.get("username"), "author_id": who.get("id"), "license": "CC-BY-SA-4.0",
                     "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
                     "page_url": f"https://www.mapillary.com/app/?pKey={im['id']}", "sequence": im.get("sequence")})
    return finish(rows)


def download(row):
    """Image bytes. Thumbnail links expire, so the link is requested right before the download."""
    field = "thumb_original_url" if row.is_pano else "thumb_2048_url"
    r = get(f"{URL}/{row.id}", {"fields": f"{field},thumb_2048_url"}, _headers()).json()
    return get(r.get(field) or r["thumb_2048_url"], timeout=120).content
