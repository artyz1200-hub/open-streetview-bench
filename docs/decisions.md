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
