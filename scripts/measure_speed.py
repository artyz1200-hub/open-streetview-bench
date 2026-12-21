"""Clean speed test: run it when nothing else is running. Same CamVid photos for every model, after a warm-up."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import pandas as pd
from PIL import Image

from svbench import analysis, camvid
from svbench.config import CFG
from svbench.segment import Segmenter

photos = [Image.open(camvid.photo(n)).convert("RGB") for n in camvid.names(CFG["camvid"]["speed_images"])]
rows = []
for key in CFG["models"]:
    seg = Segmenter(key)
    for _ in range(CFG["camvid"]["warmup_images"]):
        seg.predict(photos[0])
    sec = []
    for p in photos:
        t = time.perf_counter()
        seg.predict(p)
        sec.append(time.perf_counter() - t)
    rows.append({"model": key, "median_seconds": np.median(sec), "min_seconds": min(sec), "max_seconds": max(sec), "n_photos": len(sec),
                 "device": seg.device, "threads": seg.torch.get_num_threads(), "input_size": seg.input_size})
print(analysis.save(pd.DataFrame(rows), "speed.csv", 3).to_string())
