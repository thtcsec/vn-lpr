# Command guide

Install locks/dev.txt with the same hash and wheel flags before running tests. See [native-v2](ENGINEERING.md) for local packs, weights, worker limits and reporting. Use a fresh Python 3.11 or 3.12 environment. Follow the hash-checked checkout installation in the [README](../README.md). Replace `vn-lpr` with `python -m vn_lpr` if preferred. Run `python -m unittest discover -s tests -v` to exercise the local test suite.

## Single-line passenger car lettering

Use `--typography` on `run` or native `generate --count`. It leaves two-line layouts and other vehicle categories unchanged. The older fixed-size `--traffic` pilot has its own replay recipe.

```sh
vn-lpr run --vehicles 0,0,1,0,0 --count 20 --seed 43146 --typography balanced-v1
vn-lpr generate control --traffic-set all --vehicles 0,0,1,0,0 --count 20 --seed 43146 --typography standard-v1
vn-lpr generate narrow --traffic-set all --vehicles 0,0,1,0,0 --count 20 --seed 43146 --typography slim-v1
```

Compare matching filenames in `control/images` and `narrow/images`. Both use the same family planner. The default `balanced-v1` mixes the two styles. Choose `original` to reproduce the v0.3.0 schedule. Existing manifests select their recorded recipe automatically. Inspect `settings.letter_style` on eligible records and `single_car_tier_font_style` in the quality report. The slim treatment is an approximation for research, with no verified historical font match.

## Native dataset

```sh
vn-lpr generate runs/data --count 256 --seed 914602
vn-lpr validate runs/data
vn-lpr preview runs/data runs/view --format both --seed 87013 --limit 16
```

Count is a positive number of images. It implies primary vehicle rendering and also accepts explicit --primary. Use a fresh path, one family, no weight file and no other mode. Default weights pair day and night in seeded order. Unequal lighting weights give one view per parent. The complete dataset shares one manifest and partition assignment. With fewer than three connected components all records are train only. Indexed candidates still have a quadratic worst case. No claim of unbounded scale.

Preview is optional and requires a fresh directory outside a native dataset. Options are html, sheet or both (default). It checks the quick inventory first, samples without replacement by vehicle, light and difficulty, and writes selection.json with IDs. The default limit is 16 and the default sampling seed is 42. The preview command never creates training data.

## Fixed primary study

```sh
vn-lpr generate runs/study --primary --seed 42173
vn-lpr validate runs/study
vn-lpr generate runs/matched --primary-control --seed 42173
```

Use a fresh folder for each run. Primary modes take a single family, 16 views and a seed from 0 through 2^63 - 1. They reject custom weights. See [formats](PILOT.md). Use --count for larger datasets. Validation and partitions are local to each directory. Never pool local splits without regrouping by identity, similarity and background. The benchmark subcommand measures legacy modes.

## Legacy fixtures and inspection

```sh
vn-lpr generate runs/basic
vn-lpr generate runs/larger --seed 712 --families 2
vn-lpr generate runs/gallery --gallery
vn-lpr validate runs/gallery
python review.py runs/gallery --out runs/gallery-review
```

The classic recipe creates 24 crops per family. Choose 1–8 families and a seed from 0 to 2⁶³−1. The separate gallery recipe uses exactly one family of 24 parents, balanced across both row layouts. Each parent has paired day and night views. Additional families cannot be combined with gallery mode. Failed builds stop before publishing the staged dataset.

The optional review script requires a fresh directory outside the default gallery. It leaves the checkout examples untouched.

| Tier | Profiles | Controlled changes |
|---|---|---|
| Easy | clear | Relatively high sampling width and low blur |
| Moderate | shadow | Uneven light |
| Hard | wet, motion | Streaks, glare, low resolution, motion and compression |
| Extreme | edge | Low JPEG quality and partial edge obstruction |

Day and night pairs share the text, projection, random scene, sample width, blur and codec settings. Tone, tint and illumination differ. The remaining profiles vary several factors together. These labels describe experimental settings. They are not human difficulty scores. The compact gallery uses paired views from eight predetermined parents. The HTML includes all outputs, including ambiguous and clipped characters.

### Weighting the gallery

Save this JSON as weights.json and run `vn-lpr generate runs/weighted --gallery --weights weights.json --seed 712`.

```json
{"leading":[1,1,1,1,1],"letters":[1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],"digits":[1,1,1,1,1,1,1,1,1,1]}
```

All entries must be integer weights from 1 to 100. The equal-weight defaults above follow leading digits `01489`, letters `ABCDEFGHKLMNPSTUVXYZ` and digits `0123456789`. Increasing the third leading weight favors 4. Only predefined fictional prefixes are available. Weights are recorded in the manifest and reused on validation. The preview script requires the default weights and seed.

For each layout, draw 12 leading digits and independently sample each of five suffix positions. Select second digits within each leading stratum from the research pool. Allocate the 36 letter slots across both layouts together. Each draw places evenly spaced points with a seeded random offset on the weighted cumulative distribution and shuffles the result. A zero-only suffix gets a nonzero final digit. Skewed weights can reduce coverage and repeat transcripts. Equal transcripts must remain in one split.

## Score predictions

```sh
vn-lpr score runs/gallery/manifest.json runs/predictions.json
```

Supply a JSON array containing each test ID exactly once, for example `[{"id":"example-a","text":"ALPA"}]`. Store predictions outside the validated dataset. Substitute actual test IDs from your run. The command replays generated data, checks the test coverage and compares strings without altering case, spaces or punctuation. For independent references, see [VNLP](VNLP.md).

- **Exact match** counts identical strings divided by the number of samples.
- **CER** pools all edit operations before dividing by the total number of reference characters. Insertions can raise CER above one.
- Every group reports samples, reference characters, edits, exact match and CER. Group breakdowns appear only when that metadata is supplied. Missing values within an available field appear as unknown. No condition or tier is inferred from image pixels.

A test that compares ALPHA with ALPHA and BETA with BET has one exact match out of two and one deletion in nine characters. These are deliberately authored predictions used to check arithmetic, not outputs from an OCR model. Reporting synthetic scores as real-image performance would be misleading.

## CPU benchmark

`vn-lpr benchmark` builds the 24-crop default three times in fresh temporary directories and requires identical validation summaries. Each trial includes generation, writes, replay and annotation checks. Imports and cleanup are outside the timer.

The local development run measured **3.937, 3.772 and 3.691 seconds** on an Intel Core i7-13620H running Windows 11. Median throughput was **6.36 validated samples/s**. One process, OpenCV limited to one thread, OpenCL off. CPython 3.11.9, NumPy 2.2.6, Pillow 11.3.0 and the existing OpenCV 4.10.0 contrib build were used. The package declares the headless build. No hardware isolation or dedicated warm-up was used. Background load and filesystem caching vary. This is a local observation for the default recipe and does not establish a speedup over another version or device.

## Safety and validation in 0.2.1a0

    vn-lpr generate runs/data --count 16 --workers 1 --preflight
    vn-lpr generate runs/data --count 16
    vn-lpr validate runs/data --mode quick
    vn-lpr validate runs/data --mode full
    vn-lpr validate runs/data --mode replay

Preflight writes nothing. Generation and synthetic scoring still require replay.
Quick checks manifest structure, annotation headers, inventory and checksums. It does not establish image or YOLO semantics.
Full also decodes images, verifies masks, annotations, duplicates and split groups. Replay additionally regenerates and compares bytes. Omitting the mode selects replay. Use matching dependencies and platform for strict equality. A failed replay never switches modes.
Preview checks the inventory and selected images, with at most 64 cards. See the [security model](SECURITY_MODEL.md) for input limits.
