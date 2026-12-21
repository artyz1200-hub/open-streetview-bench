"""Step 2b: download the photos of rivers and canals that are listed in config.yaml."""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pandas as pd
from PIL import Image

from svbench import analysis, geo
from svbench.config import CACHE, CFG
from svbench.sources import mapillary, panoramax

rows = []
for i, (city, source, pid) in enumerate(CFG["water_gallery"]):
    g = geo.images(city, source)
    r = g[g.id == pid].iloc[0]
    path = CACHE / "canals" / f"canal_{i + 1:02d}.jpg"
    if not path.exists():
        img = Image.open(io.BytesIO({"Mapillary": mapillary, "Panoramax": panoramax}[source].download(r))).convert("RGB")
        k = CFG["pairs"]["view_size"][0] / max(img.size)
        path.parent.mkdir(parents=True, exist_ok=True)
        img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS).save(path, quality=93)
    rows.append({"photo": path.stem, "city": city, "source": source, "id": r.id, "date": r.captured_at.strftime("%Y-%m-%d"), "author": r.author,
                 "license": r.license, "license_url": r.license_url, "page_url": r.page_url})
analysis.save(pd.DataFrame(rows), "water_photos.csv")
print(len(rows), "photos")
