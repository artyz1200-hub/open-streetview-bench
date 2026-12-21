"""All numbers of the study. Notebooks and the README only show what these functions return."""
import json

import numpy as np
import pandas as pd
from PIL import Image

from . import camvid, geo, pairs
from .config import CACHE, CFG, RESULTS, SOURCES
from .metrics import CODES, GROUPS, bootstrap_ci, camvid_to_groups, confusion, iou, quality, shares
from .projection import crop_to_hfov
from .segment import group_lut, id2label, load_mask

MODELS = list(CFG["models"])
LABEL = {k: m["label"] for k, m in CFG["models"].items()}
TAGS = {"mly": "Mapillary", "pnx": "Panoramax"}


def save(df, name, digits=8):
    RESULTS.mkdir(exist_ok=True)
    df.round(digits).to_csv(RESULTS / name, index=False, encoding="utf-8", lineterminator="\n")
    return df


def save_json(obj, name):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
    return obj


# ---------------------------------------------------------------- experiment A: coverage and metadata
def coverage_tables():
    """Coverage and metadata of every candidate city, plus the number of shared places."""
    r, cov, meta, days, lic, n_places = CFG["coverage"]["radius_m"], [], [], [], [], {}
    for city, c in CFG["cities"].items():
        pts = geo.sample_points(geo.streets(city), CFG["coverage"]["step_m"])
        imgs = {s: geo.images(city, s) for s in SOURCES if geo.available(city, s)}
        n_places[city] = len(pairs.places(city, pts, imgs)) if len(imgs) == 2 else np.nan
        for s, g in imgs.items():
            for period, sub in [("all", g), ("last 3 years", geo.recent(g))]:
                hit = geo.covered(pts, sub, r)
                for kind in ["road", "footpath", "all streets"]:
                    m = np.ones(len(pts), bool) if kind == "all streets" else (pts.kind == kind).to_numpy()
                    cov.append({"city": city, "source": s, "period": period, "kind": kind, "network_km": pts.len_m[m].sum() / 1000,
                                "covered_pct": 100 * pts.len_m[m & hit].sum() / pts.len_m[m].sum(), "n_points": int(m.sum())})
            ok = g[g.date_ok]
            who = g.author_id.fillna("unknown").value_counts()
            row = {"city": city, "country": c["country"], "source": s, "images": len(g), "bad_dates": int((~g.date_ok).sum()),
                   "median_date": ok.captured_at.median().strftime("%Y-%m-%d") if len(ok) else "",
                   "recent_pct": 100 * len(geo.recent(g)) / len(ok) if len(ok) else np.nan,
                   "pano_pct": 100 * g.is_pano.mean() if len(g) else np.nan, "authors": g.author_id.nunique(),
                   "top_author_pct": 100 * who.iloc[0] / len(g) if len(g) else np.nan}
            row |= {f"{q}_pct": 100 * (ok.season == q).mean() if len(ok) else np.nan for q in ["winter", "spring", "summer", "autumn"]}
            meta.append(row)
            d = pd.DataFrame({"year": ok.captured_at.dt.year, "doy": ok.captured_at.dt.dayofyear})
            days += [{"city": city, "source": s, "year": y, "doy": x, "images": n} for (y, x), n in d.value_counts().sort_index().items()]
            lic += [{"city": city, "source": s, "license": k, "images": int(n)} for k, n in g.license.fillna("unknown").value_counts().items()]
    chosen = pairs.select_cities(n_places)
    sel = pd.DataFrame([{"city": k, "country": CFG["cities"][k]["country"], "places": n, "both_measured": n == n, "selected": k in chosen}
                        for k, n in n_places.items()])
    return {"coverage": pd.DataFrame(cov), "metadata": pd.DataFrame(meta), "capture_days": pd.DataFrame(days),
            "licenses": pd.DataFrame(lic), "city_selection": sel}


def coverage_by_year(first=2012):
    """Share of the street length that had a photo within 15 m by the end of each year. Older photos are in the first year.

    A few photos have a broken date and fit no year. The streets that only they cover are in only_broken_date_pct,
    so the last year plus this column is exactly the value in coverage.csv.
    """
    last, rows = pd.Timestamp(CFG["dates"]["reference"]).year, []
    for city in CFG["cities"]:
        pts = geo.sample_points(geo.streets(city), CFG["coverage"]["step_m"])
        for s in SOURCES:
            if not geo.available(city, s):
                continue
            imgs, r = geo.images(city, s), CFG["coverage"]["radius_m"]
            year = pd.DatetimeIndex(geo.first_seen(pts, imgs, r)).year.to_numpy()
            broken = geo.covered(pts, imgs, r) & np.isnan(year)
            for kind in ["road", "footpath", "all streets"]:
                m = np.ones(len(pts), bool) if kind == "all streets" else (pts.kind == kind).to_numpy()
                rows += [{"city": city, "source": s, "kind": kind, "year": y,
                          "covered_pct": 100 * pts.len_m[m & (year <= y)].sum() / pts.len_m[m].sum(),
                          "only_broken_date_pct": 100 * pts.len_m[m & broken].sum() / pts.len_m[m].sum()} for y in range(first, last + 1)]
    return pd.DataFrame(rows)


def selected_cities():
    s = pd.read_csv(RESULTS / "city_selection.csv")
    s = s[s.selected]
    return s.sort_values(["places", "city"], ascending=[False, True]).city.tolist()


# ---------------------------------------------------------------- experiment B: models
def camvid_benchmark(names=None, folder="camvid"):
    """Pooled confusion matrices on CamVid. Speed comes from the separate clean test (scripts/measure_speed.py)."""
    names, acc, cms, boots, unknown = names or camvid.names(), [], {}, {}, []
    speed = pd.read_csv(RESULTS / "speed.csv").set_index("model")
    gts = {}
    for n in names:
        gts[n], u = camvid_to_groups(camvid.label(n))
        unknown.append(u)
    for k in MODELS:
        lut, cm = group_lut(k), 0
        per_image = []
        for n in names:
            ids, meta = load_mask(k, folder, n)
            one = confusion(gts[n], lut[ids])
            per_image.append(one)
            cm = cm + one
        per, miou = iou(cm)
        cms[k] = cm
        stack, rng = np.array(per_image), np.random.default_rng(CFG["seed"])
        boot = [iou(stack[rng.integers(0, len(stack), len(stack))].sum(0))[1] for _ in range(1000)]
        boots[k] = boot
        acc.append({"model": k, "label": LABEL[k], "n_images": len(names), "miou": miou, "miou_low": np.quantile(boot, .025),
                    "miou_high": np.quantile(boot, .975), **{f"iou_{g}": v for g, v in per.items()},
                    "median_seconds": speed.median_seconds[k], "speed_photos": speed.n_photos[k], "device": speed.device[k],
                    "threads": speed.threads[k],
                    "input_size": meta["input_size"], "photo_size": meta["photo_size"], "params_million": meta["params"] / 1e6,
                    "n_classes": len(id2label(k)), "has_water": bool((lut == CODES["water"]).any()),
                    "revision": CFG["models"][k]["revision"], "name": CFG["models"][k]["name"]})
    cm_long = pd.DataFrame([{"model": k, "true_group": g, "predicted_group": p, "pixels": int(cms[k][i, j])}
                            for k in MODELS for i, g in enumerate(GROUPS) for p, j in CODES.items()])
    # Every model saw the same resampled photos, so the differences are paired.
    gaps = pd.DataFrame([{"model_a": a, "model_b": b, "miou_b_minus_a": acc[j]["miou"] - acc[i]["miou"],
                          "ci_low": np.quantile(np.subtract(boots[b], boots[a]), .025),
                          "ci_high": np.quantile(np.subtract(boots[b], boots[a]), .975)}
                         for i, a in enumerate(MODELS) for j, b in enumerate(MODELS) if j > i])
    return pd.DataFrame(acc), cm_long, gaps, float(np.mean(unknown))


# ---------------------------------------------------------------- experiment A: pairs
def load_pairs():
    return pd.read_csv(RESULTS / "pairs.csv", dtype={"mly_id": str, "pnx_id": str})


def pair_measures(pr):
    """One row per photo and model: shares; one row per photo: quality."""
    luts, q, sh = {k: group_lut(k) for k in MODELS}, [], []
    for r in pr.itertuples():
        flat_fov = [getattr(r, f"{t}_hfov") for t in TAGS if not getattr(r, f"{t}_is_pano")]
        for t, s in TAGS.items():
            p = pairs.view_path(r.pair_id, t)
            pano = getattr(r, f"{t}_is_pano")
            base = {"pair_id": r.pair_id, "city": r.city, "source": s, "is_pano": pano}
            q.append(base | quality(Image.open(p)))
            for k in MODELS:
                codes = luts[k][load_mask(k, "views", p.stem)[0]]
                row = base | {"model": k} | shares(codes)
                # Extra check: cut the 360 view down to the angle of the other photo when that angle is known.
                fov = flat_fov[0] if r.pair_type == "360+flat" else np.nan
                if r.pair_type == "360+flat":
                    ok = np.isfinite(fov) and 20 < fov <= 90
                    c2 = crop_to_hfov(codes, CFG["pairs"]["view_hfov_deg"], fov) if pano and ok else codes
                    row["greenery_same_fov"] = shares(c2)["greenery"] if ok else np.nan
                else:
                    row["greenery_same_fov"] = np.nan
                sh.append(row)
    return pd.DataFrame(q), pd.DataFrame(sh)


def source_differences(pr, sh, q):
    """Panoramax minus Mapillary for each pair: median and bootstrap interval over places."""
    rows, n, seed = [], CFG["bootstrap_samples"], CFG["seed"]
    pr = pr.set_index("pair_id")
    subsets = {"same season": pr.index[pr.same_season], "other season": pr.index[~pr.same_season], "all pairs": pr.index}
    check = pd.read_csv(RESULTS / "pair_view_check.csv").set_index("pair_id").same_view.reindex(pr.index)
    subsets["same season, same view confirmed"] = pr.index[pr.same_season & check.eq(True)]
    subsets["same season, different day"] = pr.index[pr.same_season & (pr.date_gap_days >= 1)]
    for t in ["360+360", "360+flat", "flat+flat"]:
        subsets[f"same season, {t}"] = pr.index[pr.same_season & (pr.pair_type == t)]
    for c in pr.city.unique():
        subsets[f"same season, {c}"] = pr.index[pr.same_season & (pr.city == c)]

    def add(metric, model, wide):
        for name, ids in subsets.items():
            w = wide.reindex(ids).dropna()
            d = w["Panoramax"] - w["Mapillary"]
            med, lo, hi = bootstrap_ci(d, np.median, n, seed)
            rows.append({"metric": metric, "model": model, "subset": name, "n_pairs": len(d), "median_diff": med, "ci_low": lo,
                         "ci_high": hi, "median_abs_diff": d.abs().median(), "median_mapillary": w["Mapillary"].median(),
                         "median_panoramax": w["Panoramax"].median()})
    for k in MODELS:
        s = sh[sh.model == k]
        for g in ["greenery", "sky", "building", "ground", "vehicle", "person", "greenery_same_fov"]:
            add(g, k, s.pivot(index="pair_id", columns="source", values=g))
    for m in ["sharpness", "overexposed", "black"]:
        add(m, "", q.pivot(index="pair_id", columns="source", values=m))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- agreement and findings
def model_agreement(sh):
    """How close two models are on the same city photos. This is agreement, not accuracy."""
    from scipy.stats import spearmanr
    rows = []
    for g in ["greenery", "sky"]:
        w = sh.pivot(index=["pair_id", "source"], columns="model", values=g)
        for i, a in enumerate(MODELS):
            for b in MODELS[i + 1:]:
                rows.append({"group": g, "model_a": a, "model_b": b, "n_photos": len(w), "spearman": spearmanr(w[a], w[b])[0],
                             "mean_abs_diff": (w[a] - w[b]).abs().mean(), "median_diff_b_minus_a": (w[b] - w[a]).median()})
    return pd.DataFrame(rows)


def city_ranking(pr, sh):
    """Median greenery per city for every source and model, on same-season pairs."""
    ids = pr[pr.same_season].pair_id
    s = sh[sh.pair_id.isin(ids)]
    t = s.groupby(["source", "model", "city"]).greenery.agg(["median", "size"]).reset_index()
    t.columns = ["source", "model", "city", "median_greenery", "n_places"]
    t["rank"] = t.groupby(["source", "model"]).median_greenery.rank(ascending=False, method="min").astype(int)
    return t


def swap_changes(sh, ids):
    """Absolute change of the greenery share at each place for every swap, and the average over the source and the model swaps."""
    w = sh[sh.pair_id.isin(ids)].pivot(index="pair_id", columns=["source", "model"], values="greenery")
    changes = {("source", LABEL[k]): (w["Panoramax", k] - w["Mapillary", k]).abs() for k in MODELS}
    for i, a in enumerate(MODELS):
        for b in MODELS[i + 1:]:
            changes["model", f"{LABEL[a]} vs {LABEL[b]}"] = sum((w[s, a] - w[s, b]).abs() for s in SOURCES) / 2
    src, mod = (pd.concat([changes[c] for c in changes if c[0] == what], axis=1).mean(axis=1) for what in ["source", "model"])
    return changes, src, mod


def source_vs_model(pr, sh):
    """Typical change of the greenery share at one place when only the source, or only the model, is swapped."""
    changes, src, mod = swap_changes(sh, pr[pr.same_season].pair_id)
    rows = []
    for (what, name), d in changes.items():
        m, lo, hi = bootstrap_ci(d, np.mean, CFG["bootstrap_samples"], CFG["seed"])
        rows.append({"swap": what, "detail": name, "n_places": len(d), "mean_abs_change": m, "ci_low": lo, "ci_high": hi,
                     "median_abs_change": d.median()})
    for name, d in [("source", src), ("model", mod), ("source minus model", src - mod)]:
        m, lo, hi = bootstrap_ci(d, np.mean, CFG["bootstrap_samples"], CFG["seed"])
        rows.append({"swap": name, "detail": "average of all swaps", "n_places": len(d), "mean_abs_change": m, "ci_low": lo,
                     "ci_high": hi, "median_abs_change": d.median()})
    return pd.DataFrame(rows)

def source_vs_model_checks(pr, sh, outlier="Amsterdam_08"):
    """Does "source minus model" survive without one extreme pair, without wrong views and without same-day pairs?"""
    p = pr.set_index("pair_id")
    same_view = pd.read_csv(RESULTS / "pair_view_check.csv").set_index("pair_id").same_view.reindex(p.index).eq(True)
    subsets = {"same season": p.same_season, f"same season, without {outlier}": p.same_season & (p.index != outlier),
               "same season, same view confirmed": p.same_season & same_view,
               "same season, same view confirmed, different day": p.same_season & same_view & (p.date_gap_days >= 1)}
    rows = []
    for name, keep in subsets.items():
        _, src, mod = swap_changes(sh, p.index[keep])
        m, lo, hi = bootstrap_ci(src - mod, np.mean, CFG["bootstrap_samples"], CFG["seed"])
        rows.append({"subset": name, "n_places": len(src), "source_change": src.mean(), "model_change": mod.mean(),
                     "source_minus_model": m, "ci_low": lo, "ci_high": hi})
    return pd.DataFrame(rows)
