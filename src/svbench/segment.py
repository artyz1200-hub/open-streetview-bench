"""Three segmentation models behind one interface. Uses CUDA when it is available."""
import json
import time

import numpy as np
from PIL import Image

from .config import CACHE, CFG
from .metrics import LM, class_lut
from .net import write_atomic


def input_size(photo, pixels):
    """(width, height) close to the wanted number of pixels. Keeps the shape of the photo, multiples of 32."""
    k = (pixels / (photo[0] * photo[1])) ** 0.5
    return tuple(max(32, round(v * k / 32) * 32) for v in photo)


class Segmenter:
    def __init__(self, key, pixels=None):
        import torch
        from transformers import AutoImageProcessor, AutoModelForSemanticSegmentation, Mask2FormerForUniversalSegmentation
        self.torch, self.key, self.spec = torch, key, CFG["models"][key]
        kw = {"revision": self.spec["revision"]}
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.m2f = key.startswith("mask2former")
        cls = Mask2FormerForUniversalSegmentation if self.m2f else AutoModelForSemanticSegmentation
        self.proc = AutoImageProcessor.from_pretrained(self.spec["name"], **kw)
        self.model = cls.from_pretrained(self.spec["name"], **kw).eval().to(self.device)
        self.params = sum(p.numel() for p in self.model.parameters())
        self.pixels = pixels or CFG["input_pixels"]["main"]
        self.input_size = None

    def predict(self, img):
        """Class ids at the size of the photo. All models get the same input size."""
        torch = self.torch
        with torch.inference_mode():
            w, h = input_size(img.size, self.pixels)
            inputs = self.proc(images=img, size={"height": h, "width": w}, return_tensors="pt").to(self.device)
            self.input_size = "x".join(map(str, reversed(inputs["pixel_values"].shape[-2:])))
            out = self.model(**inputs)
            if self.m2f:
                ids = self.proc.post_process_semantic_segmentation(out, target_sizes=[img.size[::-1]])[0]
            else:
                ids = torch.nn.functional.interpolate(out.logits, size=img.size[::-1], mode="bilinear",
                                                      align_corners=False).argmax(1)[0]
            return ids.cpu().numpy().astype(np.uint8)


def id2label(key):
    from transformers import AutoConfig
    m = CFG["models"][key]
    return AutoConfig.from_pretrained(m["name"], revision=m["revision"]).id2label


def group_lut(key):
    return class_lut(id2label(key), LM[key])


def mask_path(key, folder, name):
    return CACHE / "masks" / folder / key / f"{name}.png"


def run(key, folder, items, warmup=3, pixels=None):
    """Segment {name: path} and cache native class masks. Finished files are skipped, so a run can be resumed."""
    todo = [(n, p) for n, p in items.items() if not mask_path(key, folder, n).with_suffix(".json").exists()]
    if not todo:
        return
    seg = Segmenter(key, pixels)
    for _ in range(warmup):
        seg.predict(Image.open(todo[0][1]).convert("RGB"))
    for i, (name, path) in enumerate(todo):
        img = Image.open(path).convert("RGB")
        t = time.perf_counter()
        ids = seg.predict(img)
        sec = time.perf_counter() - t
        out = mask_path(key, folder, name)
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(ids).save(out)
        meta = {"seconds": sec, "device": seg.device, "input_size": seg.input_size, "params": seg.params,
                "threads": seg.torch.get_num_threads(), "photo_size": f"{img.width}x{img.height}"}
        write_atomic(out.with_suffix(".json"), json.dumps(meta).encode())
        if i % 10 == 0:
            print(f"{key} {folder} {i + 1}/{len(todo)} {sec:.1f}s", flush=True)


def load_mask(key, folder, name):
    p = mask_path(key, folder, name)
    return np.asarray(Image.open(p)), json.loads(p.with_suffix(".json").read_text())
