"""Step 2: segment photos with all models. Finished masks are skipped, so the run can be stopped and resumed.

Usage: python scripts/run_models.py camvid|views|canals [limit]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from svbench import camvid, segment
from svbench.config import CACHE, CFG

folder = sys.argv[1]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
if folder == "camvid":
    camvid.download()
    items = {n: camvid.photo(n) for n in camvid.names(limit)}
else:
    items = {p.stem: p for p in sorted((CACHE / folder).glob("*.jpg"))[:limit]}
for key in CFG["models"]:
    segment.run(key, folder, items, CFG["camvid"]["warmup_images"],
                CFG["input_pixels"]["main"])
print("done", folder, len(items))
