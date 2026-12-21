# Decisions log

Rules were written before looking at results. Later changes are listed here with the reason.

- **2026-12-21, windows.** Each window is 1.5 x 1.5 km around the main cathedral or central old-town square.
  Two small Panoramax test requests near Notre-Dame were sent before `config.yaml` existed, only to see the
  response format. They did not influence the window centres.
- **2026-12-21, disk.** The system disk had 1.4 GB free, so the environment and all caches live inside the project folder.
- **2026-12-21, model input size (before any accuracy was computed).** The checkpoints ship with small square inputs:
  512 x 512 for both SegFormer models and 384 x 384 for Mask2Former. This squashes photos and gives the models different
  detail. All models now get the same input, about 672 x 512 pixels, with the photo shape kept.
- **2026-12-21, Panoramax API.** A test with `limit=5000` and `limit=10000`, followed by a run with 4 parallel requests,
  ended with the shared catalogue returning HTTP 500 for every request, even its landing page. We cannot tell if our
  requests caused it. The code now sends one request at a time with a longer pause.
- **2026-12-21, smaller samples.** The full plan needed about 2.5 hours of CPU time. The project owner asked for a much
  shorter run. New sizes: 30 CamVid photos (was 100), 10 pairs per city (was 40), 4 water photos (was 12). A planned
  repeat of CamVid at 1024 x 768 was dropped, so the effect of the input size is **not measured**. Only a 3-photo smoke
  test had been seen at that point. The seed and all selection rules are unchanged. Smaller samples mean wide intervals.
- **2026-12-21, very dense Mapillary cells.** In Berlin and Vienna some 16 m cells return an error at any split level, because
  the server stops after looking at 15,000 images. For these cells the code searches for the largest `limit` that still works
  and takes that many images (within 1%).
- **2026-12-21, checks added after looking at the pairs.** Two things were visible in the photos. (1) A few photos have a wrong
  compass angle, for example exactly 0 degrees, so the two views do not match. (2) Some authors upload the same trip to both
  services, so some pairs are from the same day. The selection rule and the main result were **not** changed. Two extra
  subsets show the result without such pairs. The check by eye was done by the AI coding assistant, not by the project
  owner, and is stored in `results/pair_view_check.csv`.
- **2026-12-21, two cities instead of four.** The metadata servers were slow and the project owner asked to stop at the two
  cities that were ready: Paris and Amsterdam. Both pass the rule (at least 40 shared places, different countries) and
  their pairs had already been chosen by the seeded rule. Nobody had looked at any greenery numbers for them yet.
- **2026-12-21, Mapillary in Berlin is not measured.** More than 220,000 images were collected for less than half of the window
  when the download was stopped. Partial numbers would be misleading, so the tables say n/a. Panoramax has only 38 photos
  there, which is below the rule of 40 shared places, so Berlin could not be selected in any case.
- **2026-12-21, water photos.** The first automatic rule (camera near water and pointing at it) picked photos taken on bridges
  with no water in view. The 4 gallery photos were then picked by eye by the AI coding assistant. Nothing is scored on them.
- **2026-12-21, finding 4 rewritten after a robustness check.** The README said that a change of source moves the greenery share more
  than a change of model, by +2.3 [+0.5, +4.8] points. The project owner checked this and found it fragile. Without one pair, `Amsterdam_08`,
  the difference is +1.2 [+0.3, +2.2]. With only the pairs that show the same view on different days it is +1.1 [-0.2, +2.3]. In `Amsterdam_08`
  the same author took both photos on the same day, and a large tree is in only one of them. This is framing, not the source. The text now says
  that two photos of one place can differ more than two models on one photo, and that these data cannot show a source effect. The old
  numbers in `results/source_vs_model.csv` did not change. The checks are in `results/source_vs_model_checks.csv`.
- **2026-12-21, bare trees added to the limits.** The models paint a tree crown without leaves as greenery, together with the sky between the
  branches. "Greenery" in this study means vegetation in the frame, not leaves.
- **2026-12-21, coverage by year.** `results/coverage_by_year.csv` counts a street point from the year of the oldest photo within 15 m. A few Mapillary
  photos have a broken date (16 in Paris, 2 in Strasbourg, 1 in Lyon) and fit no year. In Paris and Lyon a few metres of street are covered only by such photos, so
  the value for 2026 is up to 0.02 points below `coverage.csv`. The column `only_broken_date_pct` holds this part, and the sum is equal.
- **2026-12-22, presentation.** The slides in `docs/presentation/` read their numbers from a file that `scripts/build_presentation.py` makes from `results/`,
  and `tests/test_presentation.py` compares the text on the screen with `results/` again. Three things are only for the eye and touch no result:
  the black area under the car in the Paris 360 degree photo is filled with the colours around it, the mask on the first street has smoother edges, and the
  street maps are drawn at a tilt. All photos and masks were already in the cache. No model was run and no photo was downloaded.
