import json

import numpy as np
import pytest
from PIL import Image

from svbench.config import CFG
from svbench.geo import crawl, split_bbox, thin, window
from svbench.metrics import CODES, GROUPS, IGNORE, LM, camvid_to_groups, class_lut, confusion, iou, shares
from svbench.net import CellTooHeavy
from svbench.projection import angle_diff, crop_to_hfov, equirect_to_view
from svbench.sources.mapillary import hfov


def test_split_bbox_tiles_the_area():
    cells = split_bbox((0, 0, 2, 4))
    assert sorted(cells) == [(0, 0, 1, 2), (0, 2, 1, 4), (1, 0, 2, 2), (1, 2, 2, 4)]


def test_crawl_splits_full_and_failed_cells():
    pts = np.random.default_rng(0).random((500, 2))

    def fetch(b):
        if b[2] - b[0] > 0.4:
            raise CellTooHeavy
        hit = [i for i, (x, y) in enumerate(pts) if b[0] <= x < b[2] and b[1] <= y < b[3]]
        return hit[:20]
    assert sorted(crawl((0, 0, 1, 1), fetch, limit=20, start=1)) == list(range(500))


def test_crawl_never_hides_missing_data():
    with pytest.raises(RuntimeError):
        crawl((0, 0, 1, 1), lambda b: [0] * 5, limit=5, start=1, max_depth=1)


def test_windows_are_small_enough_for_mapillary():
    for city in CFG["cities"]:
        (w, s, e, n), (x0, y0, x1, y1) = window(city)
        assert (e - w) * (n - s) < 0.01 and round(x1 - x0) == round(y1 - y0) == CFG["window_m"]


def pano():
    """Four coloured quarters centred on 0, 90, 180 and 270 degrees, black above and below."""
    lon = (np.arange(720) + 0.5) / 2 - 180
    colours = np.array([[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 0]], np.uint8)
    a = np.repeat(colours[((lon + 45) % 360 // 90).astype(int)][None], 360, 0)
    a[:60] = a[-60:] = 0
    return Image.fromarray(a)


@pytest.mark.parametrize("azimuth,colour", [(0, (255, 0, 0)), (90, (0, 255, 0)), (180, (0, 0, 255)), (270, (255, 255, 0))])
def test_view_looks_the_right_way(azimuth, colour):
    v = np.asarray(equirect_to_view(pano(), 0, azimuth, 90, (64, 48)))
    assert tuple(v[24, 32]) == colour and tuple(v[24, 3]) == colour and tuple(v[24, 60]) == colour
    turned = np.asarray(equirect_to_view(pano(), 30, azimuth + 30, 90, (64, 48)))
    assert np.array_equal(v, turned)


def test_view_left_right_and_up():
    v = np.asarray(equirect_to_view(pano(), 0, 45, 90, (64, 48)))
    assert tuple(v[24, 5]) == (255, 0, 0) and tuple(v[24, 58]) == (0, 255, 0)      # north is left of east
    a = np.zeros((180, 360, 3), np.uint8)
    a[:90] = 255                                                                   # bright sky half
    v = np.asarray(equirect_to_view(Image.fromarray(a), 0, 0, 90, (64, 48)))
    assert v[2].min() == 255 and v[-2].max() == 0


def test_angles_and_crop():
    assert angle_diff(350, 10) == 20 and angle_diff(10, 200) == 170
    assert crop_to_hfov(np.zeros((768, 1024)), 90, 53.13).shape == (384, 512)
    assert hfov({"is_pano": False, "camera_type": "perspective", "camera_parameters": [0.5, 0, 0],
                 "width": 4000, "height": 3000}) == pytest.approx(90)


@pytest.mark.parametrize("key", list(CFG["models"]))
def test_label_map_matches_the_model(key):
    names = json.loads((CFG_DIR / f"{key}.json").read_text())
    lut = class_lut(names, LM[key])
    by_name = {v.strip().lower(): lut[int(k)] for k, v in names.items()}
    assert by_name["car"] == CODES["vehicle"] and by_name["sky"] == CODES["sky"]
    if key == "mask2former_vistas":
        assert by_name["car mount"] == by_name["ego vehicle"] == CODES["exclude"]


CFG_DIR = __import__("pathlib").Path(__file__).parent / "labels"


def test_unknown_class_is_an_error():
    with pytest.raises(ValueError):
        class_lut({0: "car"}, {"vehicle": ["cars"]})


def test_iou_by_hand():
    g, s, other = CODES["greenery"], CODES["sky"], CODES["other"]
    gt = np.array([[g, g, g, g], [s, s, IGNORE, IGNORE]], np.uint8)
    pred = np.array([[g, g, s, other], [s, s, g, g]], np.uint8)
    per, mean = iou(confusion(gt, pred))
    assert per["greenery"] == 2 / 4 and per["sky"] == 2 / 3        # ignored pixels do not count
    assert mean == pytest.approx((1 / 2 + 2 / 3) / 2)


def test_shares_drop_the_camera_car():
    m = np.array([CODES["greenery"], CODES["sky"], CODES["exclude"], CODES["exclude"]], np.uint8)
    assert shares(m)["greenery"] == 0.5


def test_camvid_colours():
    rgb = np.array([[[128, 128, 0], [0, 128, 192], [1, 2, 3]]], np.uint8)
    out, unknown = camvid_to_groups(rgb)
    assert out.tolist() == [[CODES["greenery"], IGNORE, IGNORE]] and unknown == pytest.approx(1 / 3)
    assert set(GROUPS) | {"ignore"} == set(LM["camvid"]) and sum(map(len, LM["camvid"].values())) == 32


def test_thinning_keeps_distance():
    p = np.random.default_rng(1).random((300, 2)) * 500
    k = p[thin(p, 50, range(300))]
    d = np.hypot(*(k[:, None] - k[None]).transpose(2, 0, 1)) + np.eye(len(k)) * 99
    assert d.min() >= 50
