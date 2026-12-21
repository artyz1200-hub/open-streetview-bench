"""Cover picture: little planets from 360 photos of both sources, half photo, half mask."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np

from svbench import analysis, planets, plots
from svbench.config import CFG
from svbench.metrics import CODES
from svbench.segment import Segmenter, group_lut

MODEL = "mask2former_vistas"
plots.style()
photos = CFG["hero"]
pr = {r.pair_id: r for r in analysis.load_pairs().itertuples()}
seg = None if all((planets.DIR / f"{p}_{t}_mask.png").exists() for p, t in photos) else Segmenter(MODEL)
lut, S = group_lut(MODEL), 900
W, H, D = 16, 5.72, 3.72
fig = plots.plt.figure(figsize=(W, H))
for i, (pid, t) in enumerate(photos):
    r, source = pr[pid], analysis.TAGS[t]
    pano = planets.panorama(r, t)
    mask = planets.pano_mask(f"{pid}_{t}", pano, seg, lut)
    turn = r.azimuth - getattr(r, f"{t}_heading")
    photo = planets.planet(np.asarray(pano), S, turn)
    codes = planets.planet(mask, S, turn, nearest=True)
    codes = np.where(codes == CODES["exclude"], CODES["other"], codes)
    out = photo.copy()
    x, y = np.meshgrid(np.arange(S), np.arange(S))
    edge = S * 0.5 + (y - S / 2) * 0.16                          # a slightly tilted cut
    half = x > edge
    out[half] = (0.86 * plots.LUT[codes] + 0.14 * photo)[half].astype(np.uint8)
    out[np.abs(x - edge) < 2.2] = 255
    left, bottom = 0.26 + i * 3.92, 1.02
    ax = fig.add_axes([(left - 0.2) / W, (bottom - 0.2) / H, (D + 0.4) / W, (D + 0.4) / H])
    for k, a in zip(np.linspace(1.0, 1.1, 14), np.linspace(0.16, 0.0, 14)):
        ax.add_patch(plots.Circle((0, 0), k, color=plots.SRC[source], alpha=a, lw=0))
    ax.add_patch(plots.Circle((0, 0), 1.012, color=plots.SRC[source], lw=0))
    ax.imshow(plots.disc(plots.Image.fromarray(out), S), extent=(-1, 1, -1, 1), interpolation="lanczos", zorder=3)
    ax.add_patch(plots.Circle((0, 0), 0.115, facecolor=plots.BG, edgecolor=plots.SRC[source], lw=2.5, zorder=4))
    ax.text(0, -0.004, source[0], ha="center", va="center", fontsize=14, weight="bold", zorder=5)
    lim = 1 + 0.4 / D
    ax.set(xlim=(-lim, lim), ylim=(-lim, lim))
    ax.set_axis_off()
    mid = (left + D / 2) / W
    fig.text(mid, 0.80 / H, f"{r.city}, {source}", ha="center", va="top", fontsize=14.5, weight="semibold")
    fig.text(mid, 0.47 / H, f"{getattr(r, t + '_date')[:4]}, photo by {getattr(r, t + '_author')}", ha="center", va="top", fontsize=10, color=plots.MUTED)
fig.text(0.26 / W, 1 - 0.24 / H, "Same street. Different eyes.", fontsize=25, weight="bold", va="top")
fig.text(1 - 0.26 / W, 1 - 0.36 / H, "360° street photos, half photo, half what the model sees", fontsize=12.5, color=plots.MUTED, va="top", ha="right")
print(plots.save(fig, "hero.jpg", 2000).stat().st_size // 1000, "KB")
(analysis.RESULTS / "hero_photos.json").write_text(json.dumps([f"{p}_{t}" for p, t in photos]) + "\n")
