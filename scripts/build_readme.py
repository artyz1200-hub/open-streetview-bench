"""Fill docs/README.template.md with numbers from results/ and write README.md and ATTRIBUTION.md.

{{table:name}} inserts a table, {{expression}} is evaluated on the values below. No number is typed by hand.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pandas as pd

from svbench.analysis import LABEL, MODELS, selected_cities
from svbench.config import CFG, RESULTS, ROOT, SOURCES
from svbench.metrics import GROUPS

R = {p.stem: pd.read_csv(p) for p in RESULTS.glob("*.csv") if p.stat().st_size > 5}
ADE, CITY, VIS = MODELS
SELECTED = selected_cities()
bench, meta = R["model_benchmark"].set_index("model"), R["metadata"].set_index(["city", "source"])
cov = R["coverage"].set_index(["city", "source", "period", "kind"]).covered_pct
sdiff, sw = R["source_differences"].fillna({"model": ""}).set_index(["metric", "model", "subset"]), R["source_vs_model"].set_index(["swap", "detail"])
pr, rk = R["pairs"], R["city_ranking"]
ck, shares_ = R["source_vs_model_checks"].set_index("subset"), R["pair_shares"].set_index(["pair_id", "source", "model"]).greenery


def f(x, d=0, sign=False, k=1):
    return f"{x * k:{'+' if sign else ''},.{d}f}"


def interval(row, mid, d=1, sign=True, k=100):
    return f"{f(row[mid], d, sign, k)} [{f(row.ci_low, d, sign, k)}, {f(row.ci_high, d, sign, k)}]"


def source_diff(model, subset="same season", metric="greenery", d=1, k=100):
    return interval(sdiff.loc[(metric, model, subset)], "median_diff", d, True, k)


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "|".join([" --- "] + [" ---: "] * (len(head) - 1)) + "|"] +
                     ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def both(value):
    """Mapillary / Panoramax, with n/a for a window that was not measured."""
    out = []
    for s in SOURCES:
        try:
            out.append(value(s))
        except KeyError:
            out.append("n/a")
    return " / ".join(out)


def places(c):
    n = R["city_selection"].set_index("city").places[c]
    return "n/a" if pd.isna(n) else f(n)


def by_city():
    c = R["city_selection"].sort_values("places", ascending=False)
    return c.city.tolist()


TABLES = {
    "coverage": lambda: table(
        ["City", "Photos M / P", "Roads M / P, %", "Footpaths M / P, %", "Roads, last 3 years M / P, %", "360° M / P, %", "Authors M / P", "Shared places"],
        [[f"**{c}**" if c in SELECTED else c, both(lambda s: f(meta.images[c, s]))] +
         [both(lambda s: f(cov[c, s, p, k])) for p, k in [("all", "road"), ("all", "footpath"), ("last 3 years", "road")]] +
         [both(lambda s: f(meta.pano_pct[c, s])), both(lambda s: f(meta.authors[c, s])),
          places(c)] for c in by_city()]),
    "models": lambda: table(
        ["", *[LABEL[m] for m in MODELS]],
        [["**Mean IoU, %**", *[f"**{f(bench.miou[m], 1, k=100)}** [{f(bench.miou_low[m], 1, k=100)}, {f(bench.miou_high[m], 1, k=100)}]" for m in MODELS]]] +
        [[f"IoU {g}, %", *[f(bench[f"iou_{g}"][m], 1, k=100) for m in MODELS]] for g in GROUPS] +
        [["Seconds per photo (CPU)", *[f(bench.median_seconds[m], 1) for m in MODELS]],
         ["Parameters, million", *[f(bench.params_million[m]) for m in MODELS]],
         ["Native classes", *[f(bench.n_classes[m]) for m in MODELS]],
         ["Has a water class", *["yes" if bench.has_water[m] else "no" for m in MODELS]]]),
    "checks": lambda: table(
        ["Places", "n", "Another photo", "Another model", "Difference, 95% interval"],
        [[r.Index[0].upper() + r.Index[1:].replace("Amsterdam_08", "`Amsterdam_08`"), r.n_places, f(r.source_change, 1, k=100), f(r.model_change, 1, k=100),
          interval(ck.loc[r.Index], "source_minus_model")] for r in ck.itertuples()]),
    "ranking": lambda: table(
        ["Source", "Model", *[f"#{i + 1}" for i in range(len(SELECTED))]],
        [[s, LABEL[m], *[f"{r.city} ({f(r.median_greenery, 0, k=100)}%)" for r in rk[(rk.source == s) & (rk.model == m)].sort_values(["rank", "city"]).itertuples()]]
         for s in SOURCES for m in MODELS]),
}


def values():
    ag, gaps = R["model_agreement"], R["model_gaps"].set_index(["model_a", "model_b"])
    orders = rk.sort_values(["rank", "city"]).groupby(["source", "model"]).city.apply(tuple)
    d = R["capture_days"]
    before2020 = {s: 100 * g.images[g.year < 2020].sum() / g.images.sum() for s, g in d.groupby("source")}
    return dict(globals(), ag=ag.set_index(["group", "model_a", "model_b"]), gaps=gaps, n_orders=orders.nunique(), n_combos=len(orders), before2020=before2020,
                n_same=int(pr.same_season.sum()), n_images=int(R["metadata"].images.sum()))


def attribution():
    pairs_, rows = pr.set_index("pair_id"), []
    hero = json.loads((RESULTS / "hero_photos.json").read_text())
    shown = json.loads((RESULTS / "shown_pairs.json").read_text())
    use = [(h.rsplit("_", 1), "assets/hero.jpg") for h in hero] + [((p, t), "assets/weave.jpg") for p in shown for t in ["mly", "pnx"]]
    use += [((p, t), "assets/photo_scatter.jpg") for p in pr.pair_id for t in ["mly", "pnx"]]
    show = json.loads((RESULTS / "presentation_photos.json").read_text())
    use += [(p.rsplit("_", 1), "docs/presentation") for p in show["pairs"]]
    src = {"mly": "Mapillary", "pnx": "Panoramax"}
    for (pid, t), where in use:
        r = pairs_.loc[pid]
        rows.append([f"`{where}`", r.city, src[t], r[f"{t}_author"], r[f"{t}_date"], f"[photo]({r[f'{t}_page_url']})", f"[{r[f'{t}_license']}]({r[f'{t}_license_url']})"])
    for r in R["water_photos"].itertuples():
        rows.append(["`assets/model_gallery.jpg`", r.city, r.source, r.author, r.date, f"[photo]({r.page_url})", f"[{r.license}]({r.license_url})"])
        if r.photo in show["water"]:
            rows.append(["`docs/presentation`", *rows[-1][1:]])
    head = ["Used in", "City", "Source", "Author", "Date", "Original", "Licence"]
    return ("# Photo credits\n\nThis file is generated by `scripts/build_readme.py`. It lists every photo shown in this repository, including the photos "
            "behind collages, crops and masks.\n\nAll photos were changed: resized, cropped, 360° photos were cut to a normal view, and masks were computed from them. In the presentation the empty area under the car in the 360° photo of Paris is filled with the colours around it.\n\n"
            + table(head, rows).replace(" ---: ", " --- ") +
            "\n\nThe same images also appear in the outputs of the notebooks.\n\n"
            "**Collages and masks** that contain CC BY-SA photos are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).\n\n"
            "Street and water geometry: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.\n")


if __name__ == "__main__":
    v = values()

    def fill(m):
        e = m.group(1).strip()
        return TABLES[e[6:]]() if e.startswith("table:") else str(eval(e, v))
    text = re.sub(r"\{\{(.+?)\}\}", fill, (ROOT / "docs" / "README.template.md").read_text(encoding="utf-8"))
    assert "nan" not in re.findall(r"\bnan\b", text), "a value is missing"
    (ROOT / "README.md").write_text(text, encoding="utf-8", newline="\n")
    (ROOT / "ATTRIBUTION.md").write_text(attribution(), encoding="utf-8", newline="\n")
    print("README.md and ATTRIBUTION.md written")
