"""One look for all figures: opaque dark cards, so they work on light and dark GitHub pages."""
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Patch
from PIL import Image, ImageDraw, ImageOps

from . import geo
from .analysis import LABEL, MODELS, TAGS
from .config import ASSETS, CFG, SOURCES
from .metrics import CODES, GROUPS
from .pairs import view_path
from .segment import group_lut, load_mask

BG, INK, MUTED, GRID, AXIS = "#0d1117", "#f0f3f6", "#9aa4af", "#232a33", "#3a434e"
SRC = {"Mapillary": "#338ced", "Panoramax": "#e76624"}
MOD = {"segformer_ade": "#00a888", "segformer_cityscapes": "#d28e05", "mask2former_vistas": "#9887ef"}
MARK = {"segformer_ade": "o", "segformer_cityscapes": "s", "mask2former_vistas": "D"}
MASK = {"greenery": "#2e9e4f", "sky": "#94cfff", "building": "#cbb08a", "ground": "#4b4b57", "vehicle": "#d6249f",
        "person": "#ffd400", "water": "#1f4fd8", "other": "#ffffff", "exclude": "#000000"}
LUT = np.array([mpl.colors.to_rgb(MASK[g]) for g in CODES]) * 255


def style():
    mpl.rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG, "figure.dpi": 80,
        "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans"], "font.size": 11,
        "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": AXIS,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID,
        "axes.axisbelow": True, "xtick.major.size": 0, "ytick.major.size": 0, "legend.frameon": False, "axes.titlesize": 12.5,
        "axes.titlelocation": "left", "axes.titlecolor": INK})


def save(fig, name, width_px=1800):
    """Save to assets/, always under 1 MB. Pictures with photos are JPEG, charts are PNG."""
    ASSETS.mkdir(exist_ok=True)
    path, dpi = ASSETS / name, width_px / fig.get_size_inches()[0]
    if name.endswith(".jpg"):
        for q in range(92, 50, -5):
            fig.savefig(path, dpi=dpi, pil_kwargs={"quality": q, "optimize": True})
            if path.stat().st_size < 950_000:
                break
    else:
        fig.savefig(path, dpi=dpi)
        Image.open(path).convert("RGB").quantize(256, dither=Image.Dither.NONE).save(path, optimize=True)
    plt.close(fig)
    assert path.stat().st_size < 1_000_000, f"{name} is {path.stat().st_size / 1e6:.2f} MB"
    return path


def title(fig, text, sub=""):
    """The title states the finding; the line below says what is shown and how many observations."""
    h = fig.get_size_inches()[1]
    fig.text(0.02, 1 - 0.2 / h, text, ha="left", va="top", fontsize=17, weight="semibold")
    if sub:
        fig.text(0.02, 1 - 0.6 / h, sub, ha="left", va="top", fontsize=10.5, color=MUTED)


# ---------------------------------------------------------------- coverage
def city_discs(cities, cov, text, sub):
    """Round night maps: every street glows in the colour of the source that has a photo of it."""
    cols = 4
    rows = int(np.ceil(len(cities) / cols))
    W, cell = 14, 3.4
    H = 1.42 + rows * (cell + 0.55) + 0.05
    fig = plt.figure(figsize=(W, H))
    colors = {"both sources": "#ffffff", "Mapillary only": SRC["Mapillary"], "Panoramax only": SRC["Panoramax"], "no photo": "#39424d"}
    for i, city in enumerate(cities):
        left, bottom = 0.1 + (i % cols) * 3.45, H - 1.37 - (i // cols + 1) * cell - (i // cols) * 0.55
        ax = fig.add_axes([left / W, bottom / H, cell / W, cell / H])
        pts, (_, (x0, y0, x1, y1)) = geo.sample_points(geo.streets(city), CFG["coverage"]["step_m"]), geo.window(city)
        cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
        clip = Circle((cx, cy), r, transform=ax.transData)
        ax.add_patch(Circle((cx, cy), r, facecolor="#10161f", edgecolor=AXIS, lw=1))
        hit = [geo.covered(pts, geo.images(city, s), CFG["coverage"]["radius_m"]) if geo.available(city, s) else np.zeros(len(pts), bool)
               for s in SOURCES]
        a = np.radians(pts.bearing)
        d = np.c_[np.sin(a), np.cos(a)] * (pts.len_m.to_numpy()[:, None] / 2)
        p = pts[["x", "y"]].to_numpy()
        segs = np.stack([p - d, p + d], 1)
        wa = geo.water(city)
        if len(wa):
            wa.plot(ax=ax, color="#16283d", lw=0)
            for col in ax.collections:
                col.set_clip_path(clip)
        for name, m in [("no photo", ~hit[0] & ~hit[1]), ("Mapillary only", hit[0] & ~hit[1]), ("Panoramax only", ~hit[0] & hit[1]), ("both sources", hit[0] & hit[1])]:
            glow = [(0.7, 1)] if name == "no photo" else [(4.5, 0.10), (2.4, 0.22), (0.9, 1)]
            for lw, alpha in glow:
                lc = LineCollection(segs[m], colors=colors[name], linewidths=lw, alpha=alpha, capstyle="round")
                ax.add_collection(lc)
                lc.set_clip_path(clip)
        ax.set(xlim=(x0 - 12, x1 + 12), ylim=(y0 - 12, y1 + 12), aspect="equal")
        ax.set_axis_off()
        v = [cov[(cov.city == city) & (cov.source == s) & (cov.period == "all") & (cov.kind == "all streets")].covered_pct for s in SOURCES]
        v = [f"{x.iloc[0]:.0f}%" if len(x) else "not measured" for x in v]
        mid = (left + cell / 2) / W
        fig.text(mid, (bottom - 0.04) / H, city, ha="center", va="top", fontsize=13.5, weight="semibold")
        fig.text(mid, (bottom - 0.29) / H, f"Mapillary {v[0]}   Panoramax {v[1]}", ha="center", va="top", fontsize=10, color=MUTED)
    fig.legend(handles=[Line2D([], [], color=c, lw=3, label=n) for n, c in colors.items()], loc="upper left", bbox_to_anchor=(0.012, 1 - 0.80 / H),
               ncols=4, fontsize=10.5, handlelength=1.4, columnspacing=1.6)
    title(fig, text, sub)
    return fig


def coverage_bars(cov, order, text, sub):
    """Roads and footpaths. Solid bar = last 3 years, dim bar = all images."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.6), sharey=True)
    fig.subplots_adjust(left=0.085, right=0.98, top=0.765, bottom=0.095, wspace=0.06)
    y = np.arange(len(order))[::-1]
    for ax, kind in zip(axes, ["road", "footpath"]):
        for k, s in enumerate(SOURCES):
            t = cov[(cov.source == s) & (cov.kind == kind)].pivot(index="city", columns="period", values="covered_pct").reindex(order)
            yy = y + (0.19 if k == 0 else -0.19)
            ax.barh(yy, t["all"], 0.33, color=SRC[s], alpha=0.35, lw=0)
            ax.barh(yy, t["last 3 years"], 0.33, color=SRC[s], lw=0)
            for a, v in zip(yy, t["all"]):
                ax.text(np.nan_to_num(v) + 1, a, f"{v:.0f}" if v == v else "not measured", va="center", fontsize=10, color=INK)
        ax.set(xlim=(0, 106), yticks=y, xlabel="street length with a photo within 15 m (%)")
        ax.set_yticklabels(order, fontsize=12, color=INK)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x")
        ax.set_title({"road": "Roads", "footpath": "Footpaths"}[kind])
    fig.legend(handles=[Patch(color=SRC[s], alpha=a, label=f"{s}, {p}") for s in SOURCES for a, p in [(0.35, "any year"), (1, "last 3 years")]],
               loc="upper left", bbox_to_anchor=(0.012, 0.878), ncols=4, fontsize=10.5, handlelength=1.1, columnspacing=1.6)
    title(fig, text, sub)
    return fig


def season_rings(days, text, sub, first=2012):
    """Like tree rings: the angle is the day of the year, the radius is the year, the dot size is the number of photos."""
    fig = plt.figure(figsize=(14, 7.6))
    last = pd.Timestamp(CFG["dates"]["reference"]).year
    for i, s in enumerate(SOURCES):
        ax = fig.add_axes([0.02 + 0.49 * i, 0.03, 0.47, 0.77], projection="polar")
        t = days[(days.source == s) & (days.year >= first)]
        ax.set(theta_zero_location="N", theta_direction=-1, rlim=(0, last - first + 4.2))
        for yr in range(first, last + 1):
            ax.plot(np.linspace(0, 2 * np.pi, 361), np.full(361, yr - first + 3), color=GRID, lw=0.7, zorder=1)
        ax.scatter(2 * np.pi * (t.doy - 1) / 366, t.year - first + 3, s=3 + 2.1 * np.sqrt(t.images), color=SRC[s], alpha=0.55, lw=0, zorder=3)
        for yr in (first, 2016, 2020, 2024):
            ax.text(0, yr - first + 3, str(yr), fontsize=8.5, color=INK, ha="center", va="center", zorder=4,
                    bbox={"facecolor": BG, "edgecolor": "none", "pad": 1.2, "alpha": 0.8})
        ax.set_xticks(2 * np.pi * (np.array([15, 105, 196, 288])) / 366)
        ax.set_xticklabels(["Jan", "Apr", "Jul", "Oct"], fontsize=11.5, color=MUTED)
        ax.set_yticks([])
        ax.grid(False)
        ax.spines["polar"].set_visible(False)
        ax.text(0, 0, f"{t.images.sum() / 1000:,.0f}k\nphotos", ha="center", va="center", fontsize=11, weight="semibold")
        fig.text(0.255 + 0.49 * i, 0.845, s, ha="center", fontsize=15, weight="semibold")
    title(fig, text, sub)
    return fig


# ---------------------------------------------------------------- models
def accuracy(b, text, sub):
    """Left: accuracy against speed. Right: IoU of every group."""
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(14, 6.2), gridspec_kw={"width_ratios": [1, 1.15]})
    fig.subplots_adjust(left=0.055, right=0.98, top=0.765, bottom=0.115, wspace=0.17)
    for r in b.itertuples():
        for lw, al in [(9, 0.12), (5, 0.2), (2, 1)]:
            ax.plot([r.median_seconds] * 2, [100 * r.miou_low, 100 * r.miou_high], color=MOD[r.model], lw=lw, alpha=al, solid_capstyle="round")
        ax.plot(r.median_seconds, 100 * r.miou, MARK[r.model], color=MOD[r.model], ms=13, mec=BG, mew=2)
        right = r.median_seconds > 0.6 * b.median_seconds.max()
        ax.annotate(f"{r.label}\n{100 * r.miou:.1f}%, {r.median_seconds:.1f} s", (r.median_seconds, 100 * r.miou), xytext=(-14 if right else 14, 0),
                    textcoords="offset points", va="center", ha="right" if right else "left", fontsize=11)
    ax.set(xlim=(0, b.median_seconds.max() * 1.12), xlabel="seconds per photo on a laptop CPU, median", ylabel="mean IoU over 6 groups (%)")
    ax.set_ylim(5 * np.floor((100 * b.miou_low.min() - 2) / 5), 5 * np.ceil((100 * b.miou_high.max() + 2) / 5))
    ax.set_title("Accuracy and speed")
    order = b[[f"iou_{g}" for g in GROUPS]].mean().sort_values().index
    for y, g in enumerate(order):
        bx.plot([100 * b[g].min(), 100 * b[g].max()], [y, y], color=AXIS, lw=3, zorder=1, solid_capstyle="round")
        for r in b.itertuples():
            bx.plot(100 * getattr(r, g), y, MARK[r.model], color=MOD[r.model], ms=11, mec=BG, mew=1.5, zorder=3)
    bx.set(yticks=range(len(order)), xlabel="IoU (%)", xlim=(5 * np.floor(20 * b[list(order)].min().min() - 1), 101), ylim=(-0.6, len(order) - 0.4))
    bx.set_yticklabels([g[4:] for g in order], color=INK, fontsize=12)
    bx.spines["left"].set_visible(False)
    bx.grid(axis="y", visible=False)
    bx.grid(axis="x")
    bx.set_title("By group")
    fig.legend(handles=[Line2D([], [], marker=MARK[m], ls="", color=MOD[m], ms=9, label=LABEL[m]) for m in MODELS], loc="upper left",
               bbox_to_anchor=(0.012, 0.875), ncols=3, fontsize=10.5, handletextpad=0.3)
    title(fig, text, sub)
    return fig


def mask_rgb(codes):
    return Image.fromarray(LUT[codes].astype(np.uint8))


def view_codes(stem, model, folder="views"):
    return group_lut(model)[load_mask(model, folder, stem)[0]]


def cover(img, size, resample=Image.LANCZOS):
    """Centre crop to the wanted shape, no stretching."""
    return ImageOps.fit(img, size, resample)


def mask_legend(fig, y, groups=("greenery", "sky", "building", "ground", "vehicle", "person", "water", "other"), size=10.5):
    fig.legend(handles=[Patch(facecolor=MASK[g], edgecolor=AXIS, lw=0.6, label=g) for g in groups], loc="lower center",
               bbox_to_anchor=(0.5, y), ncols=len(groups), fontsize=size, handlelength=1.1, columnspacing=1.5)


def picture(fig, img, box):
    """Place an image. box = left, bottom, width, height in inches."""
    W, H = fig.get_size_inches()
    ax = fig.add_axes([box[0] / W, box[1] / H, box[2] / W, box[3] / H])
    ax.imshow(img, aspect="auto", interpolation="lanczos")
    ax.set_axis_off()
    return ax


def disagreement(path, codes):
    """Dark photo with a glow where the models do not name the same group."""
    base = np.asarray(cover(Image.open(path).convert("L"), (600, 400)), float)[..., None] / 255
    c = [np.asarray(cover(Image.fromarray(x), (600, 400), Image.NEAREST)) for x in codes]
    n = (c[0] != c[1]).astype(int) + (c[1] != c[2]) + (c[0] != c[2])       # 0 all agree, 2 one differs, 3 all differ
    out = base * np.array([[[0.32, 0.36, 0.42]]])
    for k, col, a in [(2, (1.0, 0.62, 0.10), 0.72), (3, (1.0, 0.97, 0.82), 0.95)]:
        out = np.where((n == k)[..., None], (1 - a) * base * np.array(col) + a * np.array(col), out)
    return Image.fromarray((255 * out.clip(0, 1)).astype(np.uint8)), float((n > 0).mean())


def model_gallery(items, text, sub):
    """Photo, one mask per model, and the places where the models disagree. items = (label, credit, path, [codes])."""
    W, w, h, top, foot = 14, 2.46, 1.64, 1.35, 0.5
    H = top + len(items) * (h + 0.27) + foot
    fig = plt.figure(figsize=(W, H))
    heads = ["Photo"] + [LABEL[m] for m in MODELS] + ["Where they disagree"]
    for i, (label, credit, path, codes) in enumerate(items):
        y = H - top - (i + 1) * h - i * 0.27
        glow, share = disagreement(path, codes)
        ims = [cover(Image.open(path).convert("RGB"), (600, 400))] + [cover(mask_rgb(c), (600, 400), Image.NEAREST) for c in codes] + [glow]
        for j, im in enumerate(ims):
            x = 1.25 + j * (w + 0.06)
            picture(fig, im, (x, y, w, h))
            if i == 0:
                fig.text((x + w / 2) / W, (y + h + 0.07) / H, heads[j], ha="center", va="bottom", fontsize=11.5)
        fig.text(1.12 / W, (y + h / 2) / H, label, ha="right", va="center", fontsize=12, weight="semibold")
        fig.text(1.25 / W, (y - 0.04) / H, credit, ha="left", va="top", fontsize=8, color=MUTED)
        fig.text((1.25 + 5 * (w + 0.06) - 0.06) / W, (y - 0.04) / H, f"{100 * share:.0f}% of the photo", ha="right", va="top", fontsize=8.5, color=MUTED)
    mask_legend(fig, 0.08 / H)
    title(fig, text, sub)
    return fig


# ---------------------------------------------------------------- pairs
def weave(a, b, strips=9, gap=5):
    """Cut two photos into vertical strips and take them in turn."""
    out, w = Image.new("RGB", a.size, BG), a.width / strips
    for i in range(strips):
        x0, x1 = round(i * w), round((i + 1) * w) - (gap if i < strips - 1 else 0)
        out.paste((a if i % 2 == 0 else b).crop((x0, 0, x1, a.height)), (x0, 0))
    return out


def weave_figure(items, model, text, sub):
    """One place per row: Mapillary, both woven together (photo and mask), Panoramax."""
    W, top, sw, sh, bw, bh = 14, 1.25, 3.5, 2.375, 6.42, 4.815
    row = bh + 0.62
    H = top + len(items) * row
    fig = plt.figure(figsize=(W, H))
    for i, r in enumerate(items):
        y = H - top - bh - i * row
        ims, masks = {}, {}
        for t, s in TAGS.items():
            p = view_path(r.pair_id, t)
            ims[t] = cover(Image.open(p).convert("RGB"), (1024, 768))
            masks[t] = cover(mask_rgb(view_codes(p.stem, model)), (1024, 768), Image.NEAREST)
        both = weave(ims["mly"], ims["pnx"])
        low = weave(masks["mly"], masks["pnx"])
        mixed = Image.blend(both, low, 0.80)
        cut = round(768 * 0.62)
        both.paste(mixed.crop((0, cut, 1024, 768)), (0, cut))
        x0 = (W - bw) / 2
        picture(fig, both, (x0, y, bw, bh))
        for k in range(9):                                       # colour keys above the strips
            s = SOURCES[k % 2]
            fig.add_artist(Line2D([(x0 + bw * (k + 0.06) / 9) / W, (x0 + bw * (k + 0.92) / 9) / W], [(y + bh + 0.07) / H] * 2, color=SRC[s], lw=4,
                                  solid_capstyle="butt"))
        for t, s in TAGS.items():
            x = 0.15 if t == "mly" else W - 0.15 - sw
            shape = (round(300 * sw), round(300 * sh))
            picture(fig, cover(ims[t], shape), (x, y + bh - sh, sw, sh))
            picture(fig, cover(masks[t], shape, Image.NEAREST), (x, y, sw, sh))
            fig.add_artist(Line2D([x / W, (x + sw) / W], [(y + bh + 0.07) / H] * 2, color=SRC[s], lw=4, solid_capstyle="butt"))
            fig.text(x / W, (y - 0.07) / H, s, fontsize=12.5, weight="semibold", va="top")
            fig.text((x + sw) / W, (y - 0.09) / H, f"{getattr(r, t + '_date')[:7]}, {getattr(r, t + '_author')}, {getattr(r, t + '_license')}",
                     fontsize=8.5, color=MUTED, va="top", ha="right")
        fig.text(x0 / W, (y - 0.08) / H, f"{r.city}, cameras {r.distance_m:.0f} m apart", fontsize=12.5, weight="semibold", va="top")
    title(fig, text, sub)
    return fig


def disc(img, size):
    """Round picture with a soft edge."""
    im = cover(img, (size, size)).convert("RGBA")
    m = Image.new("L", (size * 3, size * 3), 0)
    ImageDraw.Draw(m).ellipse((3, 3, size * 3 - 4, size * 3 - 4), fill=255)
    im.putalpha(m.resize((size, size), Image.LANCZOS))
    return im


def photo_scatter(pr, sh, model, text, sub):
    """Every point is the place itself: left half Mapillary, right half Panoramax."""
    w = sh[sh.model == model].pivot(index="pair_id", columns="source", values="greenery") * 100
    n, size = len(pr), 0.082
    root = lambda v: np.sqrt(np.asarray(v, float))
    top = root(np.ceil(w.to_numpy().max() / 10) * 10 + 3)
    P = np.c_[root(w.loc[pr.pair_id, "Mapillary"]), root(w.loc[pr.pair_id, "Panoramax"])] / top
    Q, rng = P + np.random.default_rng(1).normal(0, 1e-3, P.shape), np.arange(n)
    for _ in range(600):                                        # push overlapping pictures apart, a thin line keeps the true position
        d = Q[:, None] - Q[None]
        dist = np.hypot(*d.transpose(2, 0, 1)) + np.eye(n)
        push = np.clip(size * 1.06 - dist, 0, None)[..., None] * d / dist[..., None]
        push[rng, rng] = 0
        Q = np.clip(Q + 0.35 * push.sum(1) + 0.02 * (P - Q), size / 2 + 0.005, 1.0)
    fig = plt.figure(figsize=(12, 12.4))
    ax = fig.add_axes([0.085, 0.06, 0.88, 0.88 * 12 / 12.4])
    ax.fill_between([0, 1.05], [0, 1.05], [1.05, 1.05], color=SRC["Panoramax"], alpha=0.06, lw=0)
    ax.fill_between([0, 1.05], [0, 0], [0, 1.05], color=SRC["Mapillary"], alpha=0.06, lw=0)
    ax.plot([0, 1.05], [0, 1.05], color=MUTED, lw=1.3, ls=(0, (6, 4)))
    for i, r in enumerate(pr.itertuples()):
        a, b = (cover(Image.open(view_path(r.pair_id, t)).convert("RGB"), (260, 260)) for t in TAGS)
        a.paste(b.crop((130, 0, 260, 260)), (130, 0))
        ax.plot([P[i, 0], Q[i, 0]], [P[i, 1], Q[i, 1]], color=MUTED, lw=1, zorder=2)
        ax.plot(*P[i], "o", color=INK, ms=4, zorder=2.6, clip_on=False)
        ax.add_patch(Circle(Q[i], size / 2 + 0.003, facecolor=INK if r.same_season else "#5b6570", lw=0, zorder=3 + i))
        ax.imshow(disc(a, 260), extent=[Q[i, 0] - size / 2, Q[i, 0] + size / 2, Q[i, 1] - size / 2, Q[i, 1] + size / 2], zorder=3.5 + i, interpolation="lanczos")
    ticks = [t for t in [0, 1, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90] if root(t) <= top]
    ax.set(xlim=(0, 1.05), ylim=(0, 1.05), aspect="equal", xticks=root(ticks) / top, yticks=root(ticks) / top,
           xlabel="greenery in the Mapillary photo (%, square root scale)", ylabel="greenery in the Panoramax photo (%, square root scale)")
    ax.set_xticklabels(ticks)
    ax.set_yticklabels(ticks)
    ax.grid(True, axis="both")
    ax.text(0.03, 1.02, "more greenery in Panoramax", fontsize=11, color=MUTED, va="top")
    ax.text(1.02, 0.03, "more greenery in Mapillary", fontsize=11, color=MUTED, ha="right")
    title(fig, text, sub)
    return fig


def paired_differences(d, text, sub, subsets=("same season", "same season, same view confirmed", "same season, different day", "all pairs")):
    """Median difference with a 95% interval for each model and subset."""
    fig, axes = plt.subplots(1, len(subsets), figsize=(14, 4.8), sharex=True)
    fig.subplots_adjust(left=0.155, right=0.985, top=0.74, bottom=0.13, wspace=0.08)
    for j, (ax, name) in enumerate(zip(axes, subsets)):
        t = d[(d.metric == "greenery") & (d.subset == name)].set_index("model")
        for i, m in enumerate(MODELS):
            r, y = t.loc[m], len(MODELS) - 1 - i
            for lw, al in [(9, 0.12), (5, 0.2), (2.2, 1)]:
                ax.plot([100 * r.ci_low, 100 * r.ci_high], [y, y], color=MOD[m], lw=lw, alpha=al, solid_capstyle="round")
            ax.plot(100 * r.median_diff, y, MARK[m], color=MOD[m], ms=10, mec=BG, mew=1.5)
            ax.annotate(f"{100 * r.median_diff:+.1f}", (100 * r.median_diff, y), xytext=(0, 13), textcoords="offset points", ha="center", fontsize=10.5)
        ax.axvline(0, color=MUTED, lw=1.2, ls=(0, (6, 4)))
        ax.set(ylim=(-0.6, len(MODELS) - 0.3), yticks=range(len(MODELS)))
        ax.set_yticklabels([LABEL[m] for m in MODELS[::-1]] if j == 0 else [], color=INK)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x")
        ax.set_title(f"{name[0].upper() + name[1:]}\nn = {int(t.n_pairs.max())} places", fontsize=10.5)
    fig.supxlabel("Panoramax minus Mapillary, greenery share (percentage points)", fontsize=11, color=MUTED)
    title(fig, text, sub)
    return fig


# ---------------------------------------------------------------- does the conclusion change?
def conclusion(rk, sv, text, sub):
    """Left: the city comparison for every source and model. Right: how far one swap moves the number."""
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(14, 6.4))
    fig.subplots_adjust(left=0.215, right=0.975, top=0.80, bottom=0.11, wspace=0.62)
    cities = sorted(rk.city.unique(), key=lambda c: -rk[rk.city == c].median_greenery.mean())
    look = dict(zip(cities, [{"mfc": INK, "mec": BG}, {"mfc": BG, "mec": INK}]))
    combos = [(s, m) for s in SOURCES for m in MODELS]
    for i, (s, m) in enumerate(combos):
        y = len(combos) - 1 - i + (0.35 if s == "Mapillary" else 0)
        t = rk[(rk.source == s) & (rk.model == m)].set_index("city").median_greenery * 100
        for lw, al in [(9, 0.15), (3, 1)]:
            ax.plot(t[cities], [y] * len(cities), color=SRC[s], lw=lw, alpha=al, zorder=1, solid_capstyle="round")
        for c in cities:
            ax.plot(t[c], y, "o", ms=12, mew=2, zorder=3, **look[c])
        ax.text(-0.02, y, f"{s}, {LABEL[m]}", transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=10.5)
    ax.set(xlim=(-0.6, 100 * rk.median_greenery.max() * 1.12), ylim=(-0.6, len(combos)), yticks=[], xlabel="median greenery share (%)")
    ax.legend(handles=[Line2D([], [], ls="", marker="o", ms=10, mew=2, label=c, **look[c]) for c in cities], loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncols=2,
              handletextpad=0.2, fontsize=11)
    t = sv[sv.detail != "average of all swaps"].reset_index(drop=True)
    y = np.arange(len(t))[::-1] + np.where(t.swap == "source", 0.35, 0)
    bx.barh(y, 100 * t.mean_abs_change, 0.55, color=np.where(t.swap == "source", "#d5dbe1", "#66717d"), lw=0)
    bx.hlines(y, 100 * t.ci_low, 100 * t.ci_high, color=[("#66717d" if s == "source" else "#d5dbe1") for s in t.swap], lw=2)
    for a, v, hi in zip(y, t.mean_abs_change, t.ci_high):
        bx.text(100 * hi + 0.35, a, f"{100 * v:.1f}", va="center", fontsize=10.5)
    short = [d.replace("SegFormer-", "").replace("Mask2Former-L ", "") for d in t.detail]
    bx.set(yticks=y, xlim=(0, 100 * t.ci_high.max() * 1.15), ylim=(-0.6, len(t)), xlabel="mean change of the greenery share (percentage points)")
    bx.set_yticklabels([f"other source, {d}" if s == "source" else f"other model, {d}" for s, d in zip(t.swap, short)], color=INK, fontsize=10.5)
    for x in (ax, bx):
        x.spines["left"].set_visible(False)
        x.grid(axis="y", visible=False)
        x.grid(axis="x")
    bx.set_title("Swap one thing at the same place")
    title(fig, text, sub)
    return fig
