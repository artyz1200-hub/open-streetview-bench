"""CamVid test images: a fixed random sample. The photos stay in data/raw and are never published."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

from .config import CAMVID, CFG
from .net import get, write_atomic

BASE = f"https://raw.githubusercontent.com/{CFG['camvid']['repo']}/main"


def names(n=None):
    """Seeded sample from the official test split. The first 3 are used for the smoke test."""
    lst = CAMVID / "camvid_test.txt"
    if not lst.exists():
        write_atomic(lst, get(f"{BASE}/camvid_test.txt").content)
    every = sorted(line.split()[0].split("/")[-1][:-4] for line in lst.read_text().splitlines() if line.strip())
    pick = np.random.default_rng(CFG["seed"]).permutation(every)[:CFG["camvid"]["n_images"]]
    return [str(x) for x in pick[:n]]


def photo(name):
    return CAMVID / "rgb" / f"{name}.png"


def download():
    def one(job):
        url, path = job
        if not path.exists():
            write_atomic(path, get(url).content)
    jobs = [(f"{BASE}/CamVid_RGB/{n}.png", photo(n)) for n in names()]
    jobs += [(f"{BASE}/CamVid_Label/{n}_L.png", CAMVID / "label" / f"{n}_L.png") for n in names()]
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, jobs))


def label(name):
    return np.asarray(Image.open(CAMVID / "label" / f"{name}_L.png").convert("RGB"))
