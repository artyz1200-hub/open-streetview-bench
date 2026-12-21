"""Paths and settings. All caches stay inside the project folder."""
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "cache"
RESULTS = ROOT / "results"
ASSETS = ROOT / "assets"
DOCS = ROOT / "docs"
CAMVID = ROOT / "data" / "raw" / "camvid"
SOURCES = ["Mapillary", "Panoramax"]

os.environ.setdefault("HF_HOME", str(CACHE / "hf"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


def load_config():
    return yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


def load_label_map():
    return yaml.safe_load((ROOT / "configs" / "label_map.yaml").read_text(encoding="utf-8"))


CFG = load_config()
