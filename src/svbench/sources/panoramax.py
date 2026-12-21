"""Panoramax federation, STAC API. No token is needed. Each picture has its own licence."""
import time

import requests

from ..config import CACHE
from ..geo import crawl
from ..net import CellTooHeavy, get, load_json, save_json
from . import finish

URL = "https://api.panoramax.xyz/api"
LIMIT = 1000      # a bbox search has no next page, and much larger limits time out


def _slim(f):
    p, a = f["properties"], f["assets"]
    lic = next((x["href"] for x in f["links"] if x["rel"] == "license"), None)
    via = next((x.get("instance_name") for x in f["links"] if x["rel"] == "via"), None)
    cam = p.get("pers:interior_orientation") or {}
    return {"id": f["id"], "xy": f["geometry"]["coordinates"], "dt": p.get("datetime"), "az": p.get("view:azimuth"),
            "fov": cam.get("field_of_view"), "dims": cam.get("sensor_array_dimensions"),
            "author": p.get("geovisio:producer"), "author_id": (f.get("providers") or [{}])[0].get("id"),
            "license": p.get("license"), "license_url": lic, "instance": via, "seq": f.get("collection"),
            "hd": a["hd"]["href"], "sd": a["sd"]["href"]}


def _alive():
    try:
        return get(URL, timeout=40, tries=1).ok
    except requests.HTTPError:
        return False


def _cell(bbox):
    path = CACHE / "meta" / "panoramax" / ("_".join(f"{v:.6f}" for v in bbox) + ".json.gz")
    if path.exists():
        return load_json(path)
    params = {"bbox": ",".join(f"{v:.6f}" for v in bbox), "limit": LIMIT}
    for _ in range(10):
        try:
            r = get(f"{URL}/search", params, timeout=45, tries=1, pause=0.5)
            break
        except requests.HTTPError as e:
            if "HTTP 4" in str(e):
                raise
            if _alive():
                raise CellTooHeavy(str(e)) from None
            time.sleep(60)          # the whole service is down: wait, do not add load
    else:
        raise RuntimeError("Panoramax did not come back within about 10 minutes")
    data = [_slim(f) for f in r.json()["features"]]
    save_json(path, data)
    return data


def search(bbox):
    rows = []
    for im in crawl(bbox, _cell, LIMIT, start=6, workers=1):
        w, h = (im["dims"] or [None, None])[:2]
        pano = im["fov"] == 360
        rows.append({"source": "Panoramax", "id": im["id"], "lon": im["xy"][0], "lat": im["xy"][1],
                     "captured_at": im["dt"], "heading": im["az"], "is_pano": pano,
                     "camera_type": "equirectangular" if pano else "flat", "hfov": im["fov"], "width": w, "height": h,
                     "author": im["author"], "author_id": im["author_id"], "license": im["license"],
                     "license_url": im["license_url"], "page_url": f"https://api.panoramax.xyz/?pic={im['id']}",
                     "image_url": im["hd"] if pano else im["sd"], "sequence": im["seq"]})
    return finish(rows)


def download(row):
    return get(row.image_url, timeout=120).content
