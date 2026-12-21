"""Step 1: metadata of both sources, streets and water for all candidate windows. Cached and resumable.

Usage: python scripts/collect_metadata.py [Panoramax|Mapillary|osm] [city ...]
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from svbench import geo
from svbench.config import CFG, SOURCES

args = sys.argv[1:]
parts = [a for a in args if a in SOURCES + ["osm"]] or SOURCES + ["osm"]
for city in [a for a in args if a in CFG["cities"]] or CFG["cities"]:
    for part in parts:
        t = time.time()
        try:
            n = (len(geo.streets(city)), len(geo.water(city))) if part == "osm" else len(geo.images(city, part))
            print(f"{city:11s} {part:10s} {n} {time.time() - t:.0f}s", flush=True)
        except Exception as e:
            print(f"{city:11s} {part:10s} FAILED {type(e).__name__}: {e}", flush=True)
