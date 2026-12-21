"""The slides must say exactly what results/ says."""
import json
import re

import pandas as pd
import pytest

from svbench.config import CFG, RESULTS, ROOT, SOURCES

DECK = ROOT / "docs" / "presentation"
HTML = (DECK / "index.html").read_text(encoding="utf-8")
N = json.loads(re.search(r"\{.*\}", (DECK / "data" / "numbers.js").read_text(encoding="utf-8"), re.S)[0])


def read(name):
    return pd.read_csv(RESULTS / f"{name}.csv")


def expected():
    """The numbers that stand in the page, computed here again and not with the code that builds the page."""
    cov, bench, pr = read("coverage"), read("model_benchmark"), read("pairs")
    gap = read("model_gaps").set_index(["model_a", "model_b"])
    ck, sh = read("source_vs_model_checks").set_index("subset"), read("pair_shares")
    small, big = (bench[bench.model.str.contains(k, case=False)].iloc[0] for k in ["cityscapes", "vistas"])
    ci = lambda lo, hi: f"[{100 * lo:+.1f}, {100 * hi:+.1f}]"
    out = {"total.cities|0": str(cov.city.nunique()), "total.photos|int": f"{read('capture_days').images.sum():,}", "total.models|0": str(len(bench)),
           "total.pairs|0": str(len(pr)), "total.pair_cities|0": str(pr.city.nunique()), "total.labelled|0": str(bench.n_images[0]),
           "faster|1": f"{big.median_seconds / small.median_seconds:.1f}"}
    g = gap.loc[(small.model, big.model)]
    out |= {"gap.d|+1": f"{100 * g.miou_b_minus_a:+.1f}", "gap|ci": ci(g.ci_low, g.ci_high)}
    for key, name in [("all", "same season"), ("without", "same season, without Amsterdam_08")]:
        r = ck.loc[name]
        out |= {f"checks.{key}.d|+1": f"{100 * r.source_minus_model:+.1f}", f"checks.{key}|ci": ci(r.ci_low, r.ci_high), f"checks.{key}.n|0": str(int(r.n_places))}
    c = cov[(cov.city == "Lyon") & (cov.kind == "road")].set_index(["source", "period"]).covered_pct
    for s in SOURCES:
        for k, p in [("any", "all"), ("fresh", "last 3 years")]:
            out |= {f"cities.Lyon.{s}.{k}.road|0": f"{c[s, p]:.0f}", f"cities.Lyon.{s}.{k}.road|%": f"{c[s, p]:.0f}%"}
        v = 100 * sh[(sh.pair_id == "Amsterdam_08") & (sh.source == s) & (sh.model == big.model)].greenery.iloc[0]
        out |= {f"twist.greenery.{s}|0": f"{v:.0f}", f"twist.greenery.{s}|%": f"{v:.0f}%"}
    out["twist.distance_m|0"] = f"{pr.set_index('pair_id').distance_m['Amsterdam_08']:.0f}"
    return out


def test_city_numbers_match_results():
    cov = read("coverage").set_index(["city", "source", "period", "kind"]).covered_pct
    images = read("metadata").set_index(["city", "source"]).images
    assert set(N["cities"]) == set(CFG["cities"])
    for city, by_source in N["cities"].items():
        for s, v in by_source.items():
            if v is None:
                assert (city, s) not in images.index
                continue
            assert v["photos"] == images[city, s]
            for key, period in [("any", "all"), ("fresh", "last 3 years")]:
                for kind, full in [("road", "road"), ("footpath", "footpath"), ("all", "all streets")]:
                    assert v[key][kind] == pytest.approx(cov[city, s, period, full], abs=1e-3)


def test_years_and_models_match_results():
    y = read("coverage_by_year").query("city == 'Paris' and kind == 'all streets'").pivot(index="year", columns="source", values="covered_pct")
    for s in SOURCES:
        assert N["years"]["Paris"][s] == pytest.approx(y[s].tolist(), abs=1e-3)
    bench = read("model_benchmark").set_index("model")
    for m in N["models"]:
        r = bench.loc[m["key"]]
        assert [m["miou"], m["low"], m["high"], m["seconds"]] == pytest.approx([100 * r.miou, 100 * r.miou_low, 100 * r.miou_high, r.median_seconds])
        for k, v in m["iou"].items():
            assert v == pytest.approx(100 * r[f"iou_{k}"])


def test_year_ends_at_the_full_coverage():
    y = read("coverage_by_year").query("year == year.max()").set_index(["city", "source", "kind"])
    cov = read("coverage").query("period == 'all'").set_index(["city", "source", "kind"]).covered_pct
    total = y.covered_pct + y.only_broken_date_pct
    assert (total - cov.reindex(total.index)).abs().max() < 1e-4


def test_no_result_is_typed_into_the_page():
    body = re.sub(r"<svg.*?</svg>|<!--.*?-->|<script.*?</script>", "", HTML[HTML.index("<body"):], flags=re.S)
    allowed = ["360", "Mask2Former", "SegFormer-B2", "ADE20K", "15 m", "1.5 × 1.5 km", "1.5 km", "last 3 years", "95%", "4:3", "4.0", "3D"]
    for text in re.findall(r">([^<>]*\d[^<>]*)<", body):
        for a in allowed:
            text = text.replace(a, "")
        assert not re.search(r"\d", text), text


def test_the_page_loads_nothing_from_the_network():
    for f in [DECK / "index.html", *DECK.glob("css/*.css"), *DECK.glob("js/*.js")]:
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"""(<script[^>]+src|<link[^>]+stylesheet[^>]+href|<img[^>]+src|@import|url\()\s*=?\s*["']?\s*(https?:)?//""", t), f.name
    assert sum(p.stat().st_size for p in DECK.rglob("*") if p.is_file()) < 15e6


def test_the_numbers_on_the_screen():
    """Opens the real page. Needs Playwright and Microsoft Edge, so it is skipped where they are missing."""
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge")
        except api.Error:
            pytest.skip("Microsoft Edge is not installed")
        page = browser.new_context(offline=True).new_page()
        page.goto((DECK / "index.html").as_uri())
        page.wait_for_function("window.DECK && DECK.ready", timeout=60000)
        got = page.evaluate("[...document.querySelectorAll('[data-n]')].map(e => [e.dataset.n, e.textContent])")
        cities = page.evaluate("Object.fromEntries([...document.querySelectorAll('#s5 .board li')].map(e => [e.querySelector('h3').textContent, e.querySelector('.cap').textContent]))")
        claim = page.evaluate("document.querySelector('.s4-claim').textContent")
        browser.close()
    want = expected()
    assert len(got) > 20
    for key, text in got:
        assert text.replace("−", "-") == want[key], key
    cov = read("coverage").query("period == 'all' and kind == 'all streets'").set_index(["city", "source"]).covered_pct
    for city, text in cities.items():
        values = [f"{cov[city, s]:.0f}%" if (city, s) in cov.index else "not measured" for s in SOURCES]
        assert re.findall(r"\d+%|not measured", text) == values, city
    y = read("coverage_by_year").query("city == 'Paris' and kind == 'all streets'").pivot(index="year", columns="source", values="covered_pct")
    assert claim.endswith(f"in {y.index[y.Panoramax > y.Mapillary][0]}.")
