# open-streetview-bench

**Which open street photos and which segmentation model should you use to study a city?** We measured street coverage in 8 European city centres, compared photo pairs in 2 of them, and tested 3 models on labelled photos.

<p align="center">
  <a href="https://artyz1200-hub.github.io/open-streetview-bench/presentation/"><img src="assets/presentation.jpg" width="860" alt="A slide: the centre of Paris at night, seen from above. Streets glow white, blue and orange, and a line shows how Mapillary and Panoramax grew from 2012 to 2026."></a><br><br>
  <a href="https://artyz1200-hub.github.io/open-streetview-bench/presentation/"><img src="assets/open_presentation.svg" height="56" alt="Open the presentation"></a><br>
  <sub>"Same street. Different eyes." 13 slides, 8 minutes. Works in the browser, on a computer and on a phone.</sub>
</p>

![Four little planets made from 360 degree street photos in Paris and Amsterdam. Each is half photo and half segmentation mask. Two come from Mapillary and two from Panoramax.](assets/hero.jpg)

<sub>Each planet is one 360° photo wrapped into a ball. M = Mapillary, P = Panoramax. Colours: green = greenery, light blue = sky, sand = building, dark grey = ground, pink = vehicle, yellow = person. Photo credits: [ATTRIBUTION.md](ATTRIBUTION.md).</sub>

## Key findings

1. **The best photo source depends on the city.** Panoramax covers {{f(cov['Paris','Panoramax','all','road'])}}% of the roads in our Paris window and Mapillary {{f(cov['Paris','Mapillary','all','road'])}}%. In Barcelona it is {{f(cov['Barcelona','Panoramax','all','road'])}}% against {{f(cov['Barcelona','Mapillary','all','road'])}}%.
2. **In France, Panoramax is much fresher.** Photos from the last 3 years cover {{f(min(cov[c,'Panoramax','last 3 years','road'] for c in ['Paris','Lyon','Strasbourg']))}}–{{f(max(cov[c,'Panoramax','last 3 years','road'] for c in ['Paris','Lyon','Strasbourg']))}}% of the roads there. For Mapillary it is {{f(min(cov[c,'Mapillary','last 3 years','road'] for c in ['Paris','Lyon','Strasbourg']))}}–{{f(max(cov[c,'Mapillary','last 3 years','road'] for c in ['Paris','Lyon','Strasbourg']))}}%.
3. **Models trained on street photos are more accurate.** On labelled CamVid photos Mask2Former reaches {{f(100*bench.miou[VIS],1)}}% mean IoU, SegFormer-B2 Cityscapes {{f(100*bench.miou[CITY],1)}}% and SegFormer-B2 ADE20K {{f(100*bench.miou[ADE],1)}}%. The gap between the first two is not clear: {{interval(gaps.loc[(CITY, VIS)], 'miou_b_minus_a')}} points.
4. **Two photos of the same place can differ more than two models on the same photo.** The largest gap comes from framing: at one place a big tree is in one photo and not in the other. Without this pair the difference between the two effects drops from {{interval(ck.loc['same season'], 'source_minus_model')}} to {{interval(ck.loc['same season, without Amsterdam_08'], 'source_minus_model')}} points. These data cannot show that the source itself is the reason.
5. **The simple conclusion survived.** In these photos Paris has more greenery than Amsterdam in all {{n_combos}} combinations of source and model. With two cities this is an easy test.

> [!NOTE]
> This is a small study: {{len(pr)}} photo pairs in 2 cities and {{f(bench.n_images[ADE])}} labelled photos. The coverage numbers are solid. The pair results are a first look.

## Which one should I use?

| If you need | Use | Why (measured here) |
| --- | --- | --- |
| Photos in a French city | **Panoramax** | Covers {{f(min(cov[c,'Panoramax','all','road'] for c in ['Paris','Lyon','Strasbourg']))}}–{{f(max(cov[c,'Panoramax','all','road'] for c in ['Paris','Lyon','Strasbourg']))}}% of roads, Mapillary {{f(min(cov[c,'Mapillary','all','road'] for c in ['Paris','Lyon','Strasbourg']))}}–{{f(max(cov[c,'Mapillary','all','road'] for c in ['Paris','Lyon','Strasbourg']))}}% |
| Photos in Vienna, Zagreb or Barcelona | **Mapillary** | Covers {{f(min(cov[c,'Mapillary','all','road'] for c in ['Vienna','Zagreb','Barcelona']))}}–{{f(max(cov[c,'Mapillary','all','road'] for c in ['Vienna','Zagreb','Barcelona']))}}% of roads, Panoramax {{f(min(cov[c,'Panoramax','all','road'] for c in ['Vienna','Zagreb','Barcelona']))}}–{{f(max(cov[c,'Panoramax','all','road'] for c in ['Vienna','Zagreb','Barcelona']))}}% |
| Footpaths in Amsterdam | **Mapillary**, if older photos are fine | {{f(cov['Amsterdam','Mapillary','all','footpath'])}}% against {{f(cov['Amsterdam','Panoramax','all','footpath'])}}%. With photos from the last 3 years only, Panoramax leads: {{f(cov['Amsterdam','Panoramax','last 3 years','footpath'])}}% against {{f(cov['Amsterdam','Mapillary','last 3 years','footpath'])}}% |
| Changes over many years | **Mapillary** | {{f(before2020['Mapillary'])}}% of its photos are from before 2020, Panoramax {{f(before2020['Panoramax'],1)}}% |
| Sharper photos | **No winner** | Difference in sharpness: {{interval(sdiff.loc[('sharpness','','same season')], 'median_diff', 0, True, 1)}}, zero is inside the interval |
| A fast model for greenery, sky and buildings | **SegFormer-B2 Cityscapes** | {{f(bench.median_seconds[CITY],1)}} s per photo, {{f(bench.median_seconds[VIS]/bench.median_seconds[CITY],1)}} times faster than Mask2Former, and the accuracy gap is not clear |
| The best greenery masks | **Mask2Former Vistas** | Greenery IoU {{f(100*bench.iou_greenery[VIS],1)}}%, against {{f(100*bench.iou_greenery[CITY],1)}}% and {{f(100*bench.iou_greenery[ADE],1)}}% |
| Water | **Mask2Former Vistas** or **SegFormer-B2 ADE20K** | The Cityscapes model has no water class. Seen in photos, not scored |
| Commercial use | **Check the licences first** | SegFormer weights are for non-commercial use only |

## Photo sources

### Night maps of 8 city centres

![Eight round night maps. Streets glow white where both sources have photos, blue for Mapillary only, orange for Panoramax only. The three French cities and Amsterdam are mostly white and orange, Vienna, Zagreb and Barcelona are mostly blue.](assets/night_maps.jpg)

All streets and photo pairs are on an [interactive map](https://artyz1200-hub.github.io/open-streetview-bench/). The file is `docs/index.html`.

{{table:coverage}}

<sub>M = Mapillary, P = Panoramax. **Bold** = used for the photo pairs. n/a = not measured: the Berlin window has so many Mapillary photos that we stopped the download. Shared places are at least 50 m apart and have photos from both sources.</sub>

### Roads, footpaths and freshness

![Bar chart of road and footpath coverage for 8 cities and both sources. Panoramax leads in the French cities, Mapillary leads in Vienna, Zagreb and Barcelona.](assets/coverage_bars.png)

### Season rings

![Two circular charts like tree rings, one per source. The angle is the day of the year and the radius is the year. Mapillary dots fill the rings from 2014 on, Panoramax dots are mostly in the outer rings from 2020 on.](assets/season_rings.png)

Look at who took the photos too. In Strasbourg one author made {{f(meta.top_author_pct['Strasbourg','Panoramax'])}}% of the Panoramax photos. In Paris the top Mapillary author made only {{f(meta.top_author_pct['Paris','Mapillary'])}}%.

## Models

![Left: accuracy against speed for three models. Right: IoU for each of the six groups. The ADE20K model is far behind for greenery and person.](assets/accuracy.png)

{{table:models}}

<sub>{{f(bench.n_images[ADE])}} random photos from the CamVid test split. Brackets: 95% interval. All models get the same input of about 672 x 512 pixels. Speed: {{f(bench.speed_photos[ADE])}} photos on a Ryzen 5 5625U laptop, {{f(bench.threads[ADE])}} threads, no GPU.</sub>

On the city photos the models mostly **agree** about greenery. The mean difference is {{f(100*ag.mean_abs_diff['greenery',CITY,VIS],1)}} points between the two street models and {{f(100*ag.mean_abs_diff['greenery',ADE,VIS],1)}} points between ADE20K and Mask2Former (Spearman {{f(ag.spearman['greenery',CITY,VIS],2)}} and {{f(ag.spearman['greenery',ADE,VIS],2)}}, n = {{f(ag.n_photos['greenery',ADE,VIS])}} photos). Agreement is not accuracy.

### What happens at the water

![Four photos of rivers and canals with the masks of three models and a picture of where they disagree. The Cityscapes model paints the water as ground or building.](assets/model_gallery.jpg)

## The same place, two sources

![Two places, one in Paris and one in Amsterdam. In the middle, strips from the Mapillary photo and the Panoramax photo take turns and form one street view. The single photos and their masks are on the sides.](assets/weave.jpg)

We compared {{len(pr)}} places where both sources have a photo that looks the same way. {{n_same}} pairs are from the same season.

![Scatter plot made of photos. Each round picture is one place, half Mapillary and half Panoramax. Most pictures lie close to the diagonal, which means a similar greenery share.](assets/photo_scatter.jpg)

Panoramax minus Mapillary, same season, median and 95% interval in percentage points of greenery:

| Model | All {{n_same}} places | Same view confirmed by eye ({{f(sdiff.n_pairs['greenery',VIS,'same season, same view confirmed'])}}) | Different days only ({{f(sdiff.n_pairs['greenery',VIS,'same season, different day'])}}) |
| --- | ---: | ---: | ---: |
| SegFormer-B2 ADE20K | {{source_diff(ADE)}} | {{source_diff(ADE,'same season, same view confirmed')}} | {{source_diff(ADE,'same season, different day')}} |
| SegFormer-B2 Cityscapes | {{source_diff(CITY)}} | {{source_diff(CITY,'same season, same view confirmed')}} | {{source_diff(CITY,'same season, different day')}} |
| Mask2Former-L Vistas | {{source_diff(VIS)}} | {{source_diff(VIS,'same season, same view confirmed')}} | {{source_diff(VIS,'same season, different day')}} |

All intervals in this table include zero, so for both cities together we cannot say that one source shows more greenery. The {{len(pr) - n_same}} pairs from different seasons are too few to judge.

Amsterdam alone looks different. In its {{f(sdiff.n_pairs['greenery',VIS,'same season, Amsterdam'])}} same-season places Mapillary shows more greenery with all three models: {{source_diff(ADE,'same season, Amsterdam')}}, {{source_diff(CITY,'same season, Amsterdam')}} and {{source_diff(VIS,'same season, Amsterdam')}} points, in the order of the table. These intervals do not include zero. But {{int((pr.same_season & (pr.city == 'Amsterdam') & pr.pair_id.isin(R['pair_view_check'].query('not same_view').pair_id)).sum())}} of these places do not show the same view in both photos, so this can come from the camera direction and not from the source.

## Does the choice change the conclusion?

![Left: median greenery of Paris and Amsterdam for six combinations of source and model, Paris is always higher. Right: another photo of the same place changes the greenery share more than another model, but one pair makes about half of this gap.](assets/conclusion.png)

- **The order did not change.** Paris is ahead of Amsterdam in all {{n_combos}} combinations.
- **The numbers did change.** With Mask2Former, Amsterdam has a median of {{f(100*rk[(rk.city=='Amsterdam')&(rk.source=='Mapillary')&(rk.model==VIS)].median_greenery.iloc[0],1)}}% in Mapillary and {{f(100*rk[(rk.city=='Amsterdam')&(rk.source=='Panoramax')&(rk.model==VIS)].median_greenery.iloc[0],1)}}% in Panoramax.
- **Two photos can differ more than two models.** Another photo of the same place moves the greenery share by {{f(100*ck.source_change['same season'],1)}} points on average, another model on the same photo by {{f(100*ck.model_change['same season'],1)}} points.
- **This is not proof of a source effect.** The table shows how fragile the difference is.

{{table:checks}}

About half of the difference comes from one pair, `Amsterdam_08`: {{f(100*shares_.loc[('Amsterdam_08','Mapillary',VIS)])}}% greenery against {{f(100*shares_.loc[('Amsterdam_08','Panoramax',VIS)])}}%. The same author took both photos on the same day. A large tree is in one photo and not in the other. That is camera position and framing, not a property of the source. In the other pairs the date and the light can differ too, and we cannot separate these reasons.

These are {{n_same}} places in two windows. They do not tell you which city is greener.

## Method

```mermaid
flowchart LR
  A[8 city windows<br/>fixed in config.yaml] --> B[Metadata<br/>Mapillary + Panoramax]
  A --> C[OSM streets<br/>one point per 10 m]
  B --> D[Coverage<br/>photo within 15 m]
  C --> D
  D --> E[2 cities<br/>rule set in advance]
  E --> F[Photo pairs<br/>same place, same direction]
  F --> G[3 models]
  H[CamVid<br/>labelled photos] --> G
  G --> I[Accuracy and speed]
  G --> J[Does the greenery<br/>share change?]
```

- **Coverage.** Streets come from OpenStreetMap, in the UTM zone of each city. Two-way streets count once.
- **Pairs.** At most 15 m apart, places at least 50 m apart, random with a fixed seed, roads and footpaths in turn. Normal photos must look the same way within 30 degrees. A 360° photo is cut to a normal view, 90 degrees wide, in the direction of the other photo.
- **Season.** The main result uses pairs from the same season. If a place has several possible pairs, we take the same season first, then the closest dates.
- **Models.** All three get the same input, about 672 x 512 pixels. Native classes are mapped to shared groups by exact name, see [label_map.yaml](configs/label_map.yaml). The Vistas model can recognise the camera car, and those pixels are not counted in the shares.
- **Intervals.** 95% bootstrap intervals over places or photos.

Every choice and every change of plan is in [docs/decisions.md](docs/decisions.md).

## Limits

- **Small samples.** {{len(pr)}} pairs and {{f(bench.n_images[ADE])}} labelled photos. The plan was larger, and we cut it to save time. Results for one city are only a hint.
- **CamVid is a narrow test.** It was filmed from a car in Cambridge, UK. Neighbouring frames look alike, so the true uncertainty is larger than the intervals. It has no water class in our test. Two of the three models were trained on street photos, which helps them here.
- **The models differ in more than one way.** Mask2Former-L is about {{f(bench.params_million[VIS] / bench.params_million[ADE])}} times larger than SegFormer-B2. Only the two SegFormer models are a like-for-like test of the training data.
- **Input size was not tested.** The Cityscapes and Vistas models were trained on larger photos and may do better with them.
- **A source swap changes more than the source.** Camera position, framing, date and light also change. So the pairs cannot tell you if the source itself is the reason for a difference.
- **Bare trees count as greenery.** The models paint a tree crown without leaves as greenery, together with the sky between the branches. You can see it in the March pair `Amsterdam_09` in [weave.jpg](assets/weave.jpg): Mask2Former gives {{f(100*shares_.loc[('Amsterdam_09','Mapillary',VIS)])}}% greenery for the Mapillary photo. So "greenery" here means vegetation in the frame, not leaves.
- **Metadata can be wrong.** Some compass angles are clearly off. In a check by eye, {{int((~R['pair_view_check'].same_view).sum())}} of {{len(pr)}} pairs did not show the same view. The AI coding assistant did this check, not a human annotator. Results without these pairs are in [source_differences.csv](results/source_differences.csv).
- **Camera angle.** For {{f(100 * (1 - pr[~pr.pnx_is_pano.astype(bool)].pnx_hfov.notna().mean()))}}% of the normal Panoramax photos in the pairs the camera angle is unknown.
- **City centres only.** Each window is 1.5 x 1.5 km. This says nothing about suburbs or whole cities.

## Why not Apple Look Around or Google Street View?

Their terms do not fit an open and repeatable study. No image from either service is used here. We read the terms on 21 December 2026.

- **Apple.** The [Apple Maps terms](https://www.apple.com/legal/internet-services/maps/terms-en.html) (last updated July 24, 2024) do not allow scraping, bulk downloads, storing parts of the service without permission, or "creation of any databases based upon data or content provided through the Service".
- **Google.** The [Google Maps Platform terms](https://cloud.google.com/maps-platform/terms), section 3.2.3, say "Customer will not export, extract, or otherwise scrape Google Maps Content for use outside the Services". They also restrict caching, bulk download of Street View images, and use with machine learning models. The [Street View policies](https://developers.google.com/maps/documentation/streetview/policies) repeat the rules on storage and derived content.

This is a summary for readers, not legal advice.

## Run it yourself

You need Git, Python 3.12 and about 5 GB of disk space. A GPU is used if there is one, but it is not needed.

**1. Get the code**

```bash
git clone https://github.com/artyz1200-hub/open-streetview-bench.git open-streetview-bench
cd open-streetview-bench
```

To only look at the results, stop here: open `docs/index.html` in a browser and read the saved [notebooks](notebooks/).

**2. Install**

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Linux and macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Run `pytest` to check the setup. It needs no token.

**3. Add the token**

Put a free [Mapillary token](https://www.mapillary.com/dashboard/developers) into `.env`. Panoramax needs no token.

**4. Run the study**

```bash
python scripts/collect_metadata.py        # image metadata and streets
python scripts/run_models.py camvid       # accuracy photos
python scripts/measure_speed.py           # run it alone
python scripts/run_notebooks.py 01        # coverage, picks the cities
python scripts/prepare_pairs.py
python scripts/prepare_water.py
python scripts/run_models.py views
python scripts/run_models.py canals
python scripts/run_notebooks.py           # all four notebooks
python scripts/make_hero.py
python scripts/build_presentation.py     # data and pictures for the slides
python scripts/shoot_presentation.py     # small slide pictures, needs playwright and Edge
python scripts/build_readme.py
```

Every step is cached and can be stopped and started again. The photos in the large pictures were chosen by eye to avoid large faces and readable number plates. The API data changes over time, so new downloads will give slightly different numbers.

## Repository

| Path | Content |
| --- | --- |
| [notebooks/](notebooks/) | The study as four short stories, saved with outputs |
| [results/](results/) | All final numbers as CSV and JSON |
| [src/svbench/](src/svbench/) | Sources, geometry, 360° projection, segmentation, metrics, plots |
| [config.yaml](config.yaml) | Windows, rules, seed, model revisions |
| [tests/](tests/) | Short tests for the parts that break easily |

## Licences

- **Code:** [MIT](LICENSE).
- **Photos:** Mapillary photos are CC BY-SA 4.0. In Panoramax each photo has its own licence. Every photo shown here is listed with author, link and licence in [ATTRIBUTION.md](ATTRIBUTION.md).
- **Collages and masks** made from CC BY-SA photos are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Map data:** © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
- **Models:** weights are not included. SegFormer uses the [NVIDIA Source Code License](https://github.com/NVlabs/SegFormer/blob/master/LICENSE), which allows only non-commercial use. The [Mask2Former model card](https://huggingface.co/facebook/mask2former-swin-large-mapillary-vistas-semantic) lists its licence only as "other". Check both before commercial work.
- **CamVid:** the [copy we used](https://github.com/lih627/CamVid) has an MIT licence file, but it is not clear that this covers the original video frames. We publish only numbers from CamVid, no images.
