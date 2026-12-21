"""Interactive map for GitHub Pages: coverage of all windows and the pairs. Links only, no embedded photos."""
import html

import folium
import geopandas as gpd
import numpy as np

from . import geo, pairs
from .analysis import selected_cities
from .config import CFG, DOCS, SOURCES

ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}"
STATUS = {(True, True): ("both sources", "#ffffff"), (True, False): ("Mapillary only", "#257de0"),
          (False, True): ("Panoramax only", "#f47230"), (False, False): ("no photo", "#5b5b5b")}


def coverage_lines(city):
    """Street pieces of 10 m joined into one multi-line per coverage status."""
    from shapely.geometry import MultiLineString
    pts = geo.sample_points(geo.streets(city), CFG["coverage"]["step_m"])
    hit = [geo.covered(pts, geo.images(city, s), CFG["coverage"]["radius_m"]) for s in SOURCES]
    a = np.radians(pts.bearing)
    dx, dy = np.sin(a) * pts.len_m / 2, np.cos(a) * pts.len_m / 2
    segs = np.stack([np.c_[pts.x - dx, pts.y - dy], np.c_[pts.x + dx, pts.y + dy]], 1)
    rows = [{"status": k, "geometry": MultiLineString(list(segs[(hit[0] == k[0]) & (hit[1] == k[1])]))}
            for k in STATUS if ((hit[0] == k[0]) & (hit[1] == k[1])).any()]
    return gpd.GeoDataFrame(rows, crs=CFG["cities"][city]["utm"]).to_crs(4326).set_index("status").geometry.set_precision(1e-5)


def build(pr, sh):
    m = folium.Map(location=[48.5, 8.5], zoom_start=5, tiles=None, prefer_canvas=True)
    folium.TileLayer(ESRI, attr="Esri, HERE, Garmin, OpenStreetMap contributors", name="Dark map", max_native_zoom=16, max_zoom=19).add_to(m)
    chosen = selected_cities()
    layers = {k: folium.FeatureGroup(name=f'<span style="display:inline-block;width:11px;height:11px;background:{c};border:1px solid #333"></span> {n}') for k, (n, c) in STATUS.items()}
    for city, c in CFG["cities"].items():
        if not all(geo.available(city, s) for s in SOURCES):
            continue
        for k, g in coverage_lines(city).items():
            folium.GeoJson(g.__geo_interface__, style_function=lambda _, col=STATUS[k][1]: {"color": col, "weight": 2.5, "opacity": 0.85}).add_to(layers[k])
        folium.Marker([c["lat"], c["lon"]], tooltip=f"{city}: zoom in", icon=folium.Icon(color="blue" if city in chosen else "gray")).add_to(m)
    for g in layers.values():
        g.add_to(m)
    green = sh[sh.model == "mask2former_vistas"].pivot(index="pair_id", columns="source", values="greenery") * 100
    fg = folium.FeatureGroup(name="Compared pairs").add_to(m)
    for r in pr.itertuples():
        side = "".join(f'<b>{s}</b>: <a href="{html.escape(getattr(r, t + "_page_url"))}" target="_blank" rel="noopener">photo</a> by '
                       f'{html.escape(str(getattr(r, t + "_author")))}, {getattr(r, t + "_date")}, {getattr(r, t + "_license")}, '
                       f'greenery {green.loc[r.pair_id, s]:.0f}%<br>' for t, s in [("mly", "Mapillary"), ("pnx", "Panoramax")])
        folium.CircleMarker([(r.mly_lat + r.pnx_lat) / 2, (r.mly_lon + r.pnx_lon) / 2], radius=6, color="#191919", weight=1.5, fill=True,
                            fill_color="#ffd400", fill_opacity=1, popup=folium.Popup(f"<b>{r.pair_id}</b><br>{side}", max_width=320)).add_to(fg)
    folium.LayerControl(collapsed=False).add_to(m)
    m.get_root().html.add_child(folium.Element("<title>open-streetview-bench: coverage map</title>"))
    DOCS.mkdir(exist_ok=True)
    m.save(DOCS / "index.html")
    print(f"docs/index.html, {(DOCS / 'index.html').stat().st_size / 1e6:.1f} MB")
