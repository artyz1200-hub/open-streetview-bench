"""Collect everything the presentation shows: numbers from results/, streets, photos and masks from cache/.

Writes only to docs/presentation/{data,img,fonts} and results/coverage_by_year.csv. The page itself is written by hand.
Big textures are stored as data URIs in .js files, because a page opened from disk may not load pictures into WebGL.
"""
import base64
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import pandas as pd
from PIL import Image

from svbench import analysis, geo, planets, plots
from svbench.config import CACHE, CFG, DOCS, RESULTS, SOURCES
from svbench.metrics import CODES
from svbench.pairs import view_path
from svbench.projection import equirect_to_view

OUT = DOCS / "presentation"
BEST = "mask2former_vistas"
FIRST = 2012
OPENING = ("Paris_09", "pnx")            # the planet of the first scene
TWIST = "Amsterdam_08"                   # one author, one day, two very different numbers
CURTAIN = ["Paris_04", "Paris_06", "Paris_09"]
CANAL = "canal_01"
REPO = "https://github.com/artyz1200-hub/open-streetview-bench"
TURN_TO_TREE = 78                        # degrees to the right of the Panoramax view, chosen by eye


def write_data(name, obj):
    path = OUT / "data" / f"{name}.js"
    path.write_text(f"DECK.data({json.dumps(name)}, {json.dumps(obj, ensure_ascii=False, separators=(',', ':'))});\n", encoding="utf-8", newline="\n")
    print(f"{path.relative_to(DOCS)}  {path.stat().st_size / 1e3:.0f} KB")


def b64(arr):
    return base64.b64encode(arr.tobytes()).decode()


def jpeg_uri(img, quality):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def save_img(img, name, quality=84):
    path = OUT / "img" / name
    img.save(path, **({"quality": quality, "optimize": True, "progressive": True} if name.endswith(".jpg") else {"optimize": True}))
    print(f"{path.relative_to(DOCS)}  {path.stat().st_size / 1e3:.0f} KB")


def credit(r, tag):
    return {"source": analysis.TAGS[tag], "author": r[f"{tag}_author"], "date": r[f"{tag}_date"], "license": r[f"{tag}_license"],
            "license_url": r[f"{tag}_license_url"], "url": r[f"{tag}_page_url"], "city": r.city}


def yaw(r, tag):
    """Direction of the pair view, in degrees to the right of the centre of the 360 photo."""
    return float((r.azimuth - r[f"{tag}_heading"] + 180) % 360 - 180)


def fill_below(pano):
    """The 360 photo is black straight down, under the car. Continue the edge colours to the middle, only so that no hole is visible."""
    from scipy.ndimage import gaussian_filter1d
    a = np.asarray(pano.convert("RGB")).astype(np.float32)
    h = len(a)
    dark = a.max(2) < 14
    first = h - np.argmin(dark[::-1], axis=0) - 8                          # last good row of each column, a few pixels inside the photo
    edge = np.stack([a[first - k, np.arange(a.shape[1])] for k in range(12)]).mean(0)
    edge, mean = gaussian_filter1d(edge, 18, axis=0, mode="wrap"), edge.mean(0)
    rows = np.arange(h)[:, None]
    t = np.clip((rows - first) / (h - first), 0, 1)[..., None] ** 0.6
    return Image.fromarray(np.where((rows > first)[..., None], edge * (1 - t) + mean * t, a).round().astype(np.uint8))


def street_map(city):
    """Street pieces of about 10 m with the month when each source first had a photo nearby. Lengths in decimetres."""
    pts = geo.sample_points(geo.streets(city), CFG["coverage"]["step_m"])
    _, (x0, y0, x1, y1) = geo.window(city)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    out = {"n": len(pts), "x": b64(((pts.x - cx) * 10).round().to_numpy("<i2")), "y": b64(((pts.y - cy) * 10).round().to_numpy("<i2")),
           "a": b64((pts.bearing % 180).round().to_numpy().astype(np.uint8)), "l": b64((pts.len_m * 10).round().clip(0, 255).to_numpy(np.uint8))}
    for s in SOURCES:
        month = np.full(len(pts), 255)                        # 255 = never
        if geo.available(city, s):
            t = pd.DatetimeIndex(geo.first_seen(pts, geo.images(city, s), CFG["coverage"]["radius_m"]))
            seen = ~t.isna()
            month[seen] = np.clip((t.year[seen] - FIRST) * 12 + t.month[seen] - 1, 0, 254)
        out[s] = b64(month.astype(np.uint8))
    fresh = np.zeros(len(pts), np.uint8)                       # bit 1: Mapillary, bit 2: Panoramax has a photo from the last 3 years
    for k, s in enumerate(SOURCES):
        if geo.available(city, s):
            fresh |= geo.covered(pts, geo.recent(geo.images(city, s)), CFG["coverage"]["radius_m"]).astype(np.uint8) << k
    out["fresh"] = b64(fresh)
    rings = []
    for g in geo.water(city).geometry.simplify(1.5).explode():
        if g.geom_type == "Polygon" and not g.is_empty:
            rings.append([[int(v) for p in ring.coords for v in ((p[0] - cx) * 10, (p[1] - cy) * 10)] for ring in [g.exterior, *g.interiors]])
    return out | {"water": rings, "half": CFG["window_m"] * 5}


def smooth_mask(path, size=(4096, 2048)):
    """The mask of the 360 photo at the size of the photo, with round edges in place of pixel steps. For looking only, nothing is measured on it."""
    from PIL import ImageFilter
    a = np.asarray(Image.open(path))
    best, out = np.full(size[::-1], -1, np.int16), np.zeros(size[::-1], np.uint8)
    for c in np.unique(a):
        v = np.asarray(Image.fromarray(((a == c) * 255).astype(np.uint8)).resize(size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)), np.int16)
        out[v > best] = c
        best = np.maximum(best, v)
    return out


def anchors(mask, yaw0, half, low=-20, high=34):
    """For every class the point deepest inside its largest visible area, as degrees right and up. This is where its label goes."""
    from scipy.ndimage import distance_transform_edt
    h, w = mask.shape
    x0, x1 = (int((yaw0 + s * half + 180) / 360 * w) for s in (-1, 1))
    y0, y1 = int((90 - high) / 180 * h), int((90 - low) / 180 * h)
    part, res = mask[y0:y1:2, x0:x1:2], {}
    for g in ["sky", "building", "greenery", "ground", "vehicle", "person"]:
        d = distance_transform_edt(np.pad(part == CODES[g], 1))[1:-1, 1:-1]
        if d.max() > 5:
            y, x = np.unravel_index(d.argmax(), d.shape)
            res[g] = [round((x0 + 2 * x) / w * 360 - 180, 1), round(90 - (y0 + 2 * y) / h * 180, 1)]
    return res


def paint(img, codes, strength=0.82):
    """Mask colours over a grey photo. The camera car stays a dark photo, its pixels are not counted."""
    rgb = np.asarray(img.convert("RGB"), np.float32)
    grey = np.asarray(img.convert("L"), np.float32)[..., None]
    out = strength * plots.LUT[codes] + (1 - strength) * grey
    return Image.fromarray(np.where((codes == CODES["exclude"])[..., None], rgb * 0.35, out).astype(np.uint8))


def facts(pr):
    """Everything that the slides say in numbers, straight from results/."""
    R = {n: pd.read_csv(RESULTS / f"{n}.csv") for n in ["coverage", "metadata", "capture_days", "model_benchmark", "model_gaps", "water_shares", "water_photos", "source_vs_model_checks"]}
    cov, meta = R["coverage"].set_index(["city", "source", "period", "kind"]).covered_pct, R["metadata"].set_index(["city", "source"]).images
    cities = {c: {s: {"photos": int(meta[c, s])} | {n: {k.split()[0]: round(cov[c, s, p, k], 3) for k in ["road", "footpath", "all streets"]}
                                                  for n, p in [("any", "all"), ("fresh", "last 3 years")]} if (c, s) in meta.index else None
                  for s in SOURCES} for c in CFG["cities"]}
    b, g, ck = R["model_benchmark"], R["model_gaps"].set_index(["model_a", "model_b"]), R["source_vs_model_checks"].set_index("subset")
    _, small, big = analysis.MODELS
    sec = b.set_index("model").median_seconds
    gap, water = g.loc[(small, big)], R["water_shares"]
    canal = R["water_photos"].set_index("photo").loc[CANAL]
    row = lambda r: {"n": int(r.n_places), "d": 100 * r.source_minus_model, "low": 100 * r.ci_low, "high": 100 * r.ci_high}
    return {
        "total": {"cities": len(CFG["cities"]), "photos": int(R["capture_days"].images.sum()), "models": len(b), "pairs": len(pr), "pair_cities": int(pr.city.nunique()),
                  "labelled": int(b.n_images[0])},
        "cities": cities,
        "models": [{"key": r.model, "label": r.label, "miou": 100 * r.miou, "low": 100 * r.miou_low, "high": 100 * r.miou_high, "seconds": r.median_seconds,
                    "iou": {k: 100 * getattr(r, f"iou_{k}") for k in ["greenery", "sky", "building", "ground", "vehicle", "person"]},
                    "color": plots.MOD[r.model], "mark": plots.MARK[r.model]} for r in b.itertuples()],
        "gap": {"d": 100 * gap.miou_b_minus_a, "low": 100 * gap.ci_low, "high": 100 * gap.ci_high}, "faster": sec[big] / sec[small],
        "water": {r.model: 100 * r.water for r in water[water.photo == CANAL].itertuples()},
        "canal": {"credit": {"source": canal.source, "author": canal.author, "date": canal.date, "license": canal.license, "license_url": canal.license_url,
                             "url": canal.page_url, "city": canal.city}},
        "checks": {"all": row(ck.loc["same season"]), "without": row(ck.loc[f"same season, without {TWIST}"])},
        "pairs": {p: {"distance_m": float(pr.distance_m[p]), "credit": {analysis.TAGS[t]: credit(pr.loc[p], t) for t in analysis.TAGS}} for p in CURTAIN},
        "mask": {"codes": CODES, "colors": plots.MASK}, "repo": REPO,
    }


def numbers(pr, by_year):
    shares = pd.read_csv(RESULTS / "pair_shares.csv").set_index(["pair_id", "source", "model"]).greenery
    y = by_year[by_year.kind == "all streets"].set_index(["city", "source"]).sort_values("year")
    a, o = pr.loc[TWIST], pr.loc[OPENING[0]]
    return {
        "opening": {"yaw": yaw(o, OPENING[1]), "credit": credit(o, OPENING[1])},
        "years": {"first": FIRST, "last": int(by_year.year.max()),
                  "Paris": {s: y.loc[("Paris", s)].covered_pct.round(3).tolist() for s in SOURCES}},
        "twist": {"greenery": {s: round(100 * shares[TWIST, s, BEST], 3) for s in SOURCES}, "distance_m": float(a.distance_m),
                  "yaw": yaw(a, "pnx"), "turn": TURN_TO_TREE, "credit": {analysis.TAGS[t]: credit(a, t) for t in analysis.TAGS}},
    }


def fonts():
    """Overpass (SIL Open Font License), only the characters that the slides can use."""
    if not (CACHE / "fonts" / "Overpass.ttf").exists():
        return print("cache/fonts/Overpass.ttf is missing, the font in docs/presentation/fonts is kept")
    from fontTools import subset
    opt = subset.Options(flavor="woff", layout_features=["kern", "liga", "tnum", "ccmp", "mark"])
    font = subset.load_font(CACHE / "fonts" / "Overpass.ttf", opt)
    s = subset.Subsetter(opt)
    s.populate(unicodes=[*range(0x20, 0x7F), *range(0xA0, 0x180), 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x2190, 0x2192, 0x2212, 0x00D7])
    s.subset(font)
    subset.save_font(font, OUT / "fonts" / "overpass.woff", opt)
    (OUT / "fonts" / "OFL.txt").write_text((CACHE / "fonts" / "OFL.txt").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    for d in ["data", "img", "fonts"]:
        (OUT / d).mkdir(parents=True, exist_ok=True)
    pr = analysis.load_pairs().set_index("pair_id", drop=False)
    by_year = analysis.save(analysis.coverage_by_year(FIRST), "coverage_by_year.csv", 6)
    N = facts(pr) | numbers(pr, by_year)
    mask = smooth_mask(planets.DIR / f"{OPENING[0]}_{OPENING[1]}_mask.png")
    N["opening"]["anchors"] = {k: anchors(mask, N["opening"]["yaw"], a) for k, a in [("wide", 41), ("tall", 17)]}
    write_data("numbers", N)
    for city in CFG["cities"]:
        write_data(f"map_{city}", street_map(city))

    # scene 1: the 360 photo and still pictures for the first moment, for print and for browsers without WebGL
    pano = fill_below(Image.open(planets.DIR / f"{OPENING[0]}_{OPENING[1]}.jpg"))
    write_data("pano_opening", jpeg_uri(pano, 80))
    ball = planets.planet(np.asarray(pano), 1600, 0)
    save_img(Image.fromarray(ball).resize((1080, 1080), Image.LANCZOS), "planet_opening.jpg")
    street = equirect_to_view(pano, 0, N["opening"]["yaw"], 100, (1920, 1080), 1)
    save_img(street, "street_opening.jpg", 80)

    # scene 2: what the model sees on the same sphere
    buf = io.BytesIO()
    Image.fromarray(mask * 25).save(buf, "PNG", optimize=True)
    write_data("mask_opening", "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())
    from svbench.projection import view_grid
    lon, lat = view_grid((1920, 1080), 100, N["opening"]["yaw"])
    h, w = mask.shape
    codes = mask[np.clip(((0.5 - lat / np.pi) * h).astype(int), 0, h - 1), ((lon / (2 * np.pi) + 0.5) * w).astype(int) % w]
    save_img(paint(street, codes), "street_mask.jpg", 80)

    # scene 7: the photo pairs, cut to 4:3 and never stretched
    for pid in CURTAIN:
        for tag in analysis.TAGS:
            im = Image.open(view_path(pid, tag)).convert("RGB")
            k = min(im.width / 4, im.height / 3)
            save_img(plots.cover(im, (round(4 * k), round(3 * k))), f"{pid}_{tag}.jpg", 86)

    # scene 9: one canal, three models
    path = CACHE / "canals" / f"{CANAL}.jpg"
    im, codes = Image.open(path).convert("RGB"), [plots.view_codes(CANAL, m, "canals") for m in analysis.MODELS]
    save_img(im, "canal.jpg", 86)
    for m, c in zip(analysis.MODELS, codes):
        save_img(paint(im, c), f"canal_{m}.jpg", 84)
    save_img(plots.disagreement(path, codes, im.size)[0], "canal_disagree.jpg", 86)

    # scene 8: both photos, the greenery that the model found, and the same 360 photo turned to the tree
    for tag in analysis.TAGS:
        p = view_path(TWIST, tag)
        save_img(Image.open(p).convert("RGB"), f"twist_{tag}.jpg", 86)
        green = plots.view_codes(p.stem, BEST) == CODES["greenery"]
        rgba = np.zeros((*green.shape, 4), np.uint8)
        rgba[green] = [*(int(plots.MASK["greenery"][i:i + 2], 16) for i in (1, 3, 5)), 255]
        save_img(Image.fromarray(rgba).quantize(4), f"twist_{tag}_green.png")
    pano = Image.open(planets.DIR / f"{TWIST}_pnx.jpg")
    write_data("pano_twist", jpeg_uri(pano, 80))
    save_img(equirect_to_view(pano, 0, N["twist"]["yaw"] + TURN_TO_TREE, 90, (1024, 768)), "twist_tree.jpg", 86)

    # the last scene: a second planet and the address of the project
    tag = "mly"
    turn = yaw(pr.loc[TWIST], tag)
    save_img(Image.fromarray(planets.planet(np.asarray(Image.open(planets.DIR / f"{TWIST}_{tag}.jpg")), 1600, turn)).resize((1080, 1080), Image.LANCZOS), "planet_amsterdam.jpg")
    import segno
    segno.make(REPO, error="m").save(OUT / "img" / "qr.svg", scale=10, border=3, dark="#0d1117", light="#ffffff")
    photos = {"pairs": [f"{OPENING[0]}_{OPENING[1]}", *(f"{p}_{t}" for p in [*CURTAIN, TWIST] for t in analysis.TAGS if (p, t) != OPENING)], "water": [CANAL]}
    analysis.save_json(photos, "presentation_photos.json")
    fonts()
    print(f"total {sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6:.1f} MB")
