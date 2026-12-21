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

1. **The best photo source depends on the city.** Panoramax covers 93% of the roads in our Paris window and Mapillary 81%. In Barcelona it is 7% against 73%.
2. **In France, Panoramax is much fresher.** Photos from the last 3 years cover 87–92% of the roads there. For Mapillary it is 6–33%.
3. **Models trained on street photos are more accurate.** On labelled CamVid photos Mask2Former reaches 85.2% mean IoU, SegFormer-B2 Cityscapes 83.9% and SegFormer-B2 ADE20K 78.1%. The gap between the first two is not clear: +1.3 [-0.6, +2.7] points.
4. **Two photos of the same place can differ more than two models on the same photo.** The largest gap comes from framing: at one place a big tree is in one photo and not in the other. Without this pair the difference between the two effects drops from +2.3 [+0.5, +4.8] to +1.2 [+0.3, +2.2] points. These data cannot show that the source itself is the reason.
5. **The simple conclusion survived.** In these photos Paris has more greenery than Amsterdam in all 6 combinations of source and model. With two cities this is an easy test.

> [!NOTE]
> This is a small study: 20 photo pairs in 2 cities and 30 labelled photos. The coverage numbers are solid. The pair results are a first look.

## Which one should I use?

| If you need | Use | Why (measured here) |
| --- | --- | --- |
| Photos in a French city | **Panoramax** | Covers 93–95% of roads, Mapillary 72–81% |
| Photos in Vienna, Zagreb or Barcelona | **Mapillary** | Covers 64–96% of roads, Panoramax 7–36% |
| Footpaths in Amsterdam | **Mapillary**, if older photos are fine | 93% against 77%. With photos from the last 3 years only, Panoramax leads: 77% against 68% |
| Changes over many years | **Mapillary** | 29% of its photos are from before 2020, Panoramax 0.4% |
| Sharper photos | **No winner** | Difference in sharpness: +29 [-294, +687], zero is inside the interval |
| A fast model for greenery, sky and buildings | **SegFormer-B2 Cityscapes** | 2.4 s per photo, 3.3 times faster than Mask2Former, and the accuracy gap is not clear |
| The best greenery masks | **Mask2Former Vistas** | Greenery IoU 76.4%, against 72.9% and 55.4% |
| Water | **Mask2Former Vistas** or **SegFormer-B2 ADE20K** | The Cityscapes model has no water class. Seen in photos, not scored |
| Commercial use | **Check the licences first** | SegFormer weights are for non-commercial use only |

## Photo sources

### Night maps of 8 city centres

![Eight round night maps. Streets glow white where both sources have photos, blue for Mapillary only, orange for Panoramax only. The three French cities and Amsterdam are mostly white and orange, Vienna, Zagreb and Barcelona are mostly blue.](assets/night_maps.jpg)

All streets and photo pairs are on an [interactive map](https://artyz1200-hub.github.io/open-streetview-bench/). The file is `docs/index.html`.

| City | Photos M / P | Roads M / P, % | Footpaths M / P, % | Roads, last 3 years M / P, % | 360° M / P, % | Authors M / P | Shared places |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Amsterdam** | 87,582 / 57,761 | 99 / 99 | 93 / 77 | 60 / 97 | 25 / 94 | 70 / 11 | 472 |
| **Paris** | 30,301 / 45,902 | 81 / 93 | 75 / 89 | 33 / 92 | 24 / 34 | 88 / 52 | 394 |
| Strasbourg | 18,453 / 144,682 | 72 / 95 | 74 / 89 | 19 / 88 | 19 / 99 | 47 / 11 | 360 |
| Lyon | 18,743 / 36,333 | 73 / 94 | 69 / 87 | 6 / 87 | 8 / 74 | 39 / 28 | 311 |
| Zagreb | 31,598 / 5,467 | 64 / 36 | 70 / 37 | 42 / 34 | 11 / 0 | 45 / 9 | 187 |
| Barcelona | 21,635 / 282 | 73 / 7 | 73 / 9 | 37 / 2 | 3 / 0 | 46 / 4 | 89 |
| Vienna | 181,740 / 556 | 96 / 7 | 94 / 9 | 60 / 4 | 2 / 0 | 76 / 4 | 82 |
| Berlin | n/a / 38 | n/a / 1 | n/a / 2 | n/a / 1 | n/a / 0 | n/a / 6 | n/a |

<sub>M = Mapillary, P = Panoramax. **Bold** = used for the photo pairs. n/a = not measured: the Berlin window has so many Mapillary photos that we stopped the download. Shared places are at least 50 m apart and have photos from both sources.</sub>

### Roads, footpaths and freshness

![Bar chart of road and footpath coverage for 8 cities and both sources. Panoramax leads in the French cities, Mapillary leads in Vienna, Zagreb and Barcelona.](assets/coverage_bars.png)

### Season rings

![Two circular charts like tree rings, one per source. The angle is the day of the year and the radius is the year. Mapillary dots fill the rings from 2014 on, Panoramax dots are mostly in the outer rings from 2020 on.](assets/season_rings.png)

Look at who took the photos too. In Strasbourg one author made 99% of the Panoramax photos. In Paris the top Mapillary author made only 12%.

## Models

![Left: accuracy against speed for three models. Right: IoU for each of the six groups. The ADE20K model is far behind for greenery and person.](assets/accuracy.png)

|  | SegFormer-B2 ADE20K | SegFormer-B2 Cityscapes | Mask2Former-L Vistas |
| --- | ---: | ---: | ---: |
| **Mean IoU, %** | **78.1** [74.5, 81.4] | **83.9** [81.6, 85.9] | **85.2** [83.1, 86.9] |
| IoU greenery, % | 55.4 | 72.9 | 76.4 |
| IoU sky, % | 83.6 | 80.8 | 81.3 |
| IoU building, % | 86.2 | 91.0 | 85.3 |
| IoU ground, % | 98.7 | 98.5 | 98.6 |
| IoU vehicle, % | 91.1 | 91.6 | 94.9 |
| IoU person, % | 53.4 | 68.8 | 74.8 |
| Seconds per photo (CPU) | 2.9 | 2.4 | 7.9 |
| Parameters, million | 27 | 27 | 215 |
| Native classes | 150 | 19 | 65 |
| Has a water class | yes | no | yes |

<sub>30 random photos from the CamVid test split. Brackets: 95% interval. All models get the same input of about 672 x 512 pixels. Speed: 7 photos on a Ryzen 5 5625U laptop, 6 threads, no GPU.</sub>

On the city photos the models mostly **agree** about greenery. The mean difference is 0.9 points between the two street models and 2.4 points between ADE20K and Mask2Former (Spearman 0.96 and 0.94, n = 40 photos). Agreement is not accuracy.

### What happens at the water

![Four photos of rivers and canals with the masks of three models and a picture of where they disagree. The Cityscapes model paints the water as ground or building.](assets/model_gallery.jpg)

## The same place, two sources

![Two places, one in Paris and one in Amsterdam. In the middle, strips from the Mapillary photo and the Panoramax photo take turns and form one street view. The single photos and their masks are on the sides.](assets/weave.jpg)

We compared 20 places where both sources have a photo that looks the same way. 16 pairs are from the same season.

![Scatter plot made of photos. Each round picture is one place, half Mapillary and half Panoramax. Most pictures lie close to the diagonal, which means a similar greenery share.](assets/photo_scatter.jpg)

Panoramax minus Mapillary, same season, median and 95% interval in percentage points of greenery:

| Model | All 16 places | Same view confirmed by eye (13) | Different days only (12) |
| --- | ---: | ---: | ---: |
| SegFormer-B2 ADE20K | -1.7 [-3.3, +0.3] | -1.8 [-3.3, +0.6] | -1.6 [-3.2, +1.0] |
| SegFormer-B2 Cityscapes | -1.8 [-4.2, +0.2] | -2.0 [-4.2, +1.3] | -1.3 [-3.7, +0.3] |
| Mask2Former-L Vistas | -2.1 [-4.9, +0.7] | -2.0 [-4.9, +0.7] | -1.5 [-4.0, +1.1] |

All intervals in this table include zero, so for both cities together we cannot say that one source shows more greenery. The 4 pairs from different seasons are too few to judge.

Amsterdam alone looks different. In its 8 same-season places Mapillary shows more greenery with all three models: -3.1 [-13.1, -0.4], -3.4 [-14.0, -0.9] and -4.0 [-13.6, -0.5] points, in the order of the table. These intervals do not include zero. But 3 of these places do not show the same view in both photos, so this can come from the camera direction and not from the source.

## Does the choice change the conclusion?

![Left: median greenery of Paris and Amsterdam for six combinations of source and model, Paris is always higher. Right: another photo of the same place changes the greenery share more than another model, but one pair makes about half of this gap.](assets/conclusion.png)

- **The order did not change.** Paris is ahead of Amsterdam in all 6 combinations.
- **The numbers did change.** With Mask2Former, Amsterdam has a median of 6.5% in Mapillary and 0.7% in Panoramax.
- **Two photos can differ more than two models.** Another photo of the same place moves the greenery share by 4.6 points on average, another model on the same photo by 2.3 points.
- **This is not proof of a source effect.** The table shows how fragile the difference is.

| Places | n | Another photo | Another model | Difference, 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Same season | 16 | 4.6 | 2.3 | +2.3 [+0.5, +4.8] |
| Same season, without `Amsterdam_08` | 15 | 3.7 | 2.5 | +1.2 [+0.3, +2.2] |
| Same season, same view confirmed | 13 | 4.8 | 2.3 | +2.5 [+0.3, +5.5] |
| Same season, same view confirmed, different day | 9 | 4.1 | 3.0 | +1.1 [-0.2, +2.3] |

About half of the difference comes from one pair, `Amsterdam_08`: 19% greenery against 1%. The same author took both photos on the same day. A large tree is in one photo and not in the other. That is camera position and framing, not a property of the source. In the other pairs the date and the light can differ too, and we cannot separate these reasons.

These are 16 places in two windows. They do not tell you which city is greener.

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

- **Small samples.** 20 pairs and 30 labelled photos. The plan was larger, and we cut it to save time. Results for one city are only a hint.
- **CamVid is a narrow test.** It was filmed from a car in Cambridge, UK. Neighbouring frames look alike, so the true uncertainty is larger than the intervals. It has no water class in our test. Two of the three models were trained on street photos, which helps them here.
- **The models differ in more than one way.** Mask2Former-L is about 8 times larger than SegFormer-B2. Only the two SegFormer models are a like-for-like test of the training data.
- **Input size was not tested.** The Cityscapes and Vistas models were trained on larger photos and may do better with them.
- **A source swap changes more than the source.** Camera position, framing, date and light also change. So the pairs cannot tell you if the source itself is the reason for a difference.
- **Bare trees count as greenery.** The models paint a tree crown without leaves as greenery, together with the sky between the branches. You can see it in the March pair `Amsterdam_09` in [weave.jpg](assets/weave.jpg): Mask2Former gives 31% greenery for the Mapillary photo. So "greenery" here means vegetation in the frame, not leaves.
- **Metadata can be wrong.** Some compass angles are clearly off. In a check by eye, 4 of 20 pairs did not show the same view. The AI coding assistant did this check, not a human annotator. Results without these pairs are in [source_differences.csv](results/source_differences.csv).
- **Camera angle.** For 50% of the normal Panoramax photos in the pairs the camera angle is unknown.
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
