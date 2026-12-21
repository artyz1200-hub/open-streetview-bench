"""Step 2: find the pairs of the selected cities and download their photos (cached, resumable).

Usage: python scripts/prepare_pairs.py                   full run, writes results/pairs.csv
       python scripts/prepare_pairs.py --smoke Paris 3   small test, writes nothing to results/
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pandas as pd

from svbench import analysis, pairs

smoke = "--smoke" in sys.argv
cities = [sys.argv[2]] if smoke else analysis.selected_cities()
table = pd.concat([pairs.find(c) for c in cities], ignore_index=True)
if smoke:
    table = table.head(int(sys.argv[3]))


def views(row):
    """Both photos of a pair, or the reason why it failed."""
    try:
        for tag in analysis.TAGS:
            pairs.make_view(row, tag)
        return ""
    except Exception as e:
        return f"{type(e).__name__}: {e}"


with ThreadPoolExecutor(4) as ex:
    table["error"] = list(ex.map(views, table.itertuples()))
print(table.groupby(["city", "kind", "pair_type", "same_season"]).size().to_string())
print("failed downloads:", (table.error != "").sum(), table.error[table.error != ""].tolist()[:5])
if smoke:
    print(table[["pair_id", "pair_type", "distance_m", "heading_diff", "mly_date", "pnx_date", "azimuth"]].to_string())
else:
    analysis.save(table[table.error != ""][["pair_id", "city", "mly_id", "pnx_id", "error"]], "pairs_failed.csv")
    analysis.save(table[table.error == ""].drop(columns=["error", "mly_image_url"]), "pairs.csv", 7)
