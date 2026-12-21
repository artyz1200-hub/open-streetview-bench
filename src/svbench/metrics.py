"""Label groups, IoU, image quality numbers, bootstrap."""
import numpy as np
from PIL import Image

from .config import load_label_map

LM = load_label_map()
GROUPS = LM["groups"]
CODES = {g: i for i, g in enumerate(GROUPS + LM["extra"] + ["other", "exclude"])}
IGNORE = 255


def class_lut(id2label, mapping):
    """Class id -> group code. Names must match exactly after strip + lower."""
    names = {int(i): n.strip().lower() for i, n in id2label.items()}
    wanted = {str(c).strip().lower(): g for g, cs in mapping.items() for c in cs}
    missing = set(wanted) - set(names.values())
    if missing:
        raise ValueError(f"classes not found in the model: {sorted(missing)}")
    lut = np.full(256, CODES["other"], np.uint8)
    for i, n in names.items():
        lut[i] = CODES[wanted.get(n, "other")]
    return lut


def camvid_to_groups(rgb):
    """CamVid colour label -> group codes, 255 = ignored. Unknown colours raise an error."""
    key = (rgb[..., 0].astype(np.int32) << 16) | (rgb[..., 1].astype(np.int32) << 8) | rgb[..., 2]
    out, seen = np.full(key.shape, IGNORE, np.uint8), np.zeros(key.shape, bool)
    for g, classes in LM["camvid"].items():
        for r, gr, b in classes.values():
            m = key == ((r << 16) | (gr << 8) | b)
            seen |= m
            if g != "ignore":
                out[m] = CODES[g]
    return out, float((~seen).mean())


def confusion(gt, pred):
    """Rows = true group, columns = predicted code (all codes, so "other" counts as an error)."""
    n = len(CODES)
    ok = gt != IGNORE
    return np.bincount(gt[ok].astype(int) * n + pred[ok], minlength=n * n).reshape(n, n)[:len(GROUPS)]


def iou(cm):
    """IoU per group from one pooled confusion matrix, and their mean."""
    k = len(GROUPS)
    tp = np.diag(cm[:, :k]).astype(float)
    union = cm.sum(1) + cm[:, :k].sum(0) - tp
    per = np.divide(tp, union, out=np.full(k, np.nan), where=union > 0)
    return dict(zip(GROUPS, per)), float(np.nanmean(per))


def shares(codes):
    """Share of the image per group. Parts of the camera car are not in the denominator."""
    c = np.bincount(codes.ravel(), minlength=len(CODES))
    total = c.sum() - c[CODES["exclude"]]
    return {g: float(c[i] / total) if total else np.nan for g, i in CODES.items() if g != "exclude"}


def quality(img, width=512):
    """Sharpness (variance of the Laplacian) and clipped pixels, always on the same image width."""
    g = np.asarray(img.convert("L").resize((width, round(width * img.height / img.width)), Image.LANCZOS), np.float32)
    lap = g[1:-1, :-2] + g[1:-1, 2:] + g[:-2, 1:-1] + g[2:, 1:-1] - 4 * g[1:-1, 1:-1]
    return {"sharpness": float(lap.var()), "overexposed": float((g >= 250).mean()), "black": float((g <= 5).mean())}


def bootstrap_ci(values, stat=np.median, n=10000, seed=0):
    """Statistic and 95% percentile interval, resampling places."""
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if not len(v):
        return np.nan, np.nan, np.nan
    draws = stat(np.random.default_rng(seed).choice(v, (n, len(v))), axis=1)
    return float(stat(v)), *(float(q) for q in np.quantile(draws, [0.025, 0.975]))
