# Gallery quality record

Default seed 42173, recipe gallery-v3. All 48 marked crops are visible in the offline preview. The README shows predetermined parents 1, 5, 9, 10 and their car counterparts. The [day](images/daytime.png), [night](images/nighttime.png) and [hard cases](images/hard-cases.png) sheets include every member of their respective sets.

## Design and measurements

- 24 independent parent IDs, each rendered twice. Three samples per layout × lighting × tier cell. Each cell contains one example per typeface. There are 24 images per layout and 24 per lighting state.
- 408 boxes and transcript characters. Twelve glyphs have partial geometric support. Minimum retained ink is 73.3%. Blur, compression and glare can obscure complete masks. No human transcription experiment was conducted.
- 36 train, six validation and six test views. All 24 groups stay intact. No exact image duplicates or pairs at thumbnail MAE ≤ 5. Day/night pairs can evade pixel similarity, so parent grouping matters. The six test views represent only three parents and omit easy examples. Do not use them as a population benchmark.
- For each image, take the mean Pillow L value outside the projected quadrilateral in the upper 272 rows. The median across 24 such means is 78.7 by day and 23.1 at night (0–255). All 24 day means exceed their matched night means by at least 25.0. Ranges are 57.5–123.1 and 13.0–49.5. In an earlier eight-pair recipe the medians were 31.7 and 16.7. The two recipes also differ in composition, so this is descriptive. Perfect separation by a brightness threshold is itself a potential shortcut.
- The new daylight model adds diffuse surface illumination, painted body panels, sky reflections, cast shade and road texture. Night emphasizes lamp bloom and localized reflections. Repeating grille and lamp shapes, a fixed obstruction direction and simplified material response remain visible. These are procedural scenes with no photographic fidelity measurement.

## Position counts

Both views count. Divide by two for distinct parent counts. No authorized VNLP release was available. These counts measure research coverage only. Run `vn-lpr validate runs/gallery` for positions and cells.

### Single row layout

| Position | Distinct | Counts |
|---|---|---|
| 1 | 5 | 0 × 4, 1 × 6, 4 × 4, 8 × 6, 9 × 4 |
| 2 | 6 | 0 × 6, 1 × 2, 2 × 4, 5 × 2, 6 × 2, 7 × 8 |
| 3 | 11 | A × 2, B × 2, D × 4, E × 2, L × 2, N × 2, P × 2, S × 2, T × 2, U × 2, Z × 2 |
| 4 | 10 | 0 × 4, 1 × 2, 2 × 2, 3 × 2, 4 × 2, 5 × 4, 6 × 2, 7 × 2, 8 × 2, 9 × 2 |
| 5 | 10 | 0 × 2, 1 × 4, 2 × 2, 3 × 2, 4 × 2, 5 × 2, 6 × 4, 7 × 2, 8 × 2, 9 × 2 |
| 6 | 10 | 0 × 2, 1 × 4, 2 × 2, 3 × 2, 4 × 2, 5 × 2, 6 × 4, 7 × 2, 8 × 2, 9 × 2 |
| 7 | 10 | 0 × 4, 1 × 2, 2 × 2, 3 × 2, 4 × 2, 5 × 4, 6 × 2, 7 × 2, 8 × 2, 9 × 2 |
| 8 | 10 | 0 × 2, 1 × 4, 2 × 2, 3 × 2, 4 × 2, 5 × 2, 6 × 4, 7 × 2, 8 × 2, 9 × 2 |

### Double row layout

| Position | Distinct | Counts |
|---|---|---|
| 1 | 5 | 0 × 4, 1 × 6, 4 × 4, 8 × 4, 9 × 6 |
| 2 | 8 | 0 × 6, 1 × 4, 2 × 2, 4 × 2, 5 × 2, 6 × 2, 7 × 4, 9 × 2 |
| 3 | 9 | E × 2, F × 2, H × 4, K × 4, L × 2, N × 2, T × 2, V × 2, X × 4 |
| 4 | 9 | B × 2, C × 4, G × 4, M × 2, P × 2, S × 2, V × 2, Y × 4, Z × 2 |
| 5 | 10 | 0 × 2, 1 × 2, 2 × 2, 3 × 2, 4 × 4, 5 × 2, 6 × 2, 7 × 2, 8 × 2, 9 × 4 |
| 6 | 10 | 0 × 2, 1 × 2, 2 × 2, 3 × 4, 4 × 2, 5 × 2, 6 × 2, 7 × 2, 8 × 4, 9 × 2 |
| 7 | 10 | 0 × 4, 1 × 2, 2 × 2, 3 × 2, 4 × 2, 5 × 4, 6 × 2, 7 × 2, 8 × 2, 9 × 2 |
| 8 | 10 | 0 × 4, 1 × 2, 2 × 2, 3 × 2, 4 × 2, 5 × 4, 6 × 2, 7 × 2, 8 × 2, 9 × 2 |
| 9 | 10 | 0 × 2, 1 × 2, 2 × 4, 3 × 2, 4 × 2, 5 × 2, 6 × 2, 7 × 4, 8 × 2, 9 × 2 |

All 10 digits occur in each suffix position for both layouts. All 20 gallery letters occur across the dataset, with two or four observations each. Q is retained only for compatibility with the classic mapping. The first slot uses just five digits. Zero occurs in eight of 48 views, down from 48 of 48. The second slot still depends strongly on the first. No national frequency model is implied.

## Typography

[Matched renders](images/fonts.png) compare four scenes under three fonts. These controls are separate from the dataset. Each face covers all 32 requested code points including the period and dash, checked against the font Unicode maps. Rendering uses Barlow Condensed SemiBold and weight 600 for both variable faces. Glyphs are fitted to a common box, which changes natural proportions. In the first row Oswald has heavier upright strokes, Roboto Condensed has a more oval zero and Barlow retains a squarer contour. Motion and compression make these differences harder to see in the final row. None has been verified against an official face or ranked by recognition accuracy. See [font sources](../ATTRIBUTION.md).

## Domain challenge v1

The original control remains available through `--gallery`. Use fresh folders for the separate challenge and review.

```sh
python -m vn_lpr generate runs/domain --domain
python -m vn_lpr validate runs/domain
python review.py runs/domain --out runs/inspection
```

Open runs/inspection/preview.html. The review requires the default seed and weights. The all.png and annotations.png sheets in the review's docs/images folder show every crop. This is a paired synthetic stress test. No real images or predicted labels were imported.

### Root causes and changes

The control conflated motorcycles with double rows, projected the body using the plate homography and clipped only the right edge. Background intensity separated the two lighting labels perfectly for this seed. Position-normalized glyphs, repeated suspension and grille shapes and a single enlargement method further reduced variation. These are implementation findings. Whether an OCR model exploits any one of them remains untested.

The challenge uses separate body and plate poses, a recessed mount on some cars, different framing and intermediate sampling widths, shaded daylight and warm, cool or monochrome night responses. An inclined edge clips from the left, bottom or right. A quantile limit keeps some ink for every ordinal. Fully missing characters are outside this contract. Pairs share pose, sampling and masks. Body motion, lens response and exposure are approximations. The smooth recess is especially artificial. Typography is still stretched to a common box. A constant footer, fixed scenarios and a limited prefix pool can become shortcuts.

### Local results for seed 42173

| Measure | Gallery v3 | Domain v1 |
|---|---:|---:|
| Single / double rows | 24 / 24 | 16 / 32 |
| Two-row car views | 0 | 8 |
| Lengths 6 / 7 / 8 / 9 | 0 / 0 / 24 / 24 | 2 / 4 / 24 / 18 |
| Partial glyphs / total | 12 / 408 | 22 / 394 |
| Estimated glyph heights below 10 pixels | 16 | 76 |
| Median estimated height in pixels | 18.2 | 16.2 |
| Daytime background means, range | 57.5–123.1 | 35.8–126.3 |
| Night background means, range | 13.0–49.5 | 10.3–45.4 |

Scale each visible box height by round(272 × settings.width / 392) divided by 272 to estimate height on the intermediate sampling grid. This proxy includes occlusion. It cannot recover sensor resolution. The luminance method above excludes the projected plate and footer. All 24 day views remain brighter than their respective night views, but ranges now overlap. The two recipes have different scene seeds. These are coverage changes, with no measured transfer gain.

Each vehicle × lighting × tier cell contains three views. The new recipe covers all ten digits and twenty gallery letters across 24 paired parents. When shortening a motorcycle series it preferentially retains the rarer letter. The fictional leading pool is unchanged. Check B/8, S/5, Z/2 and G/6 by position and size rather than inferring errors from character counts. The six-character case represents one parent only. Splits contain 36/6/6 views with zero cross-group overlap and zero exact or thumbnail-threshold duplicates. Minimum visible ink is 66.9%. The font controls are additional renders outside these counts.

### Acquisition and evaluation boundaries

A displayed crop cannot establish camera settings. Foreshortening, apparent motion, highlight clipping and dark surrounds are plausible scene or acquisition effects. Sharpening halos, block edges and soft contours could arise from the camera processing chain, later compression, enhancement or viewer scaling. Exclude player margins, detection rectangles, arrows, badges, timestamps and OCR text. Never use a prior prediction as a reference. Separate repeated views before splitting.

| Approach | Useful for | Limitation |
|---|---|---|
| A. Procedural | Reproducible geometry and rare-character checks | Shape, material and exposure biases |
| B. Authorized real crops | Actual optics and vehicle context | Permissions, missing groups and annotation quality |
| C. Mixed | Fill measured training gaps while preserving real context | Synthetic shortcuts, unproven mixing ratio |

Prefer C once authorized data exists. Split real data by declared parent before augmentation. Reserve untouched real test groups. Have two readers adjudicate ambiguous strings, record unreadable cases and report exclusions. Only augment training views. Apply shared geometric transforms to masks with nearest-neighbor sampling. Recompute bounds and reject invalid crops. Do not invent character masks from transcript-only labels. Compare A, B and C at matched training budgets on the same independent real holdout. Report exact match, micro CER, sample counts and errors by length, vehicle, lighting and size where verified. No real evaluation or training was performed.

### Evidence and rights

- [VNLP](https://github.com/fict-labs/VNLP#dataset-access) reports 19,086 one-row and 18,211 two-row images with 6–9 characters. These are published counts, not measurements of a local edition or national prevalence. The authors require a request for noncommercial research. No authorized archive or verified native schema was available. See [adapter limits](VNLP.md).
- [Vietnamese detection candidate](https://universe.roboflow.com/thnhs-workspace-zd3at/vietnamese-license-plate-tptd0-lkfjg) lists CC BY 4.0. Verify the underlying image rights, release, attribution, modifications, transcripts and grouping before use. A model card cannot establish them. No files were obtained.
- [Real scene-text augmentation](https://arxiv.org/abs/2103.04400), [real low-resolution plate acquisition](https://arxiv.org/abs/2505.06393), [synthetic degradation](https://arxiv.org/abs/2107.10833) and [resizing effects](https://arxiv.org/abs/2104.11222) inform the comparison. No models, training code or imagery from these works are used.
- Reused [OpenCV transforms](https://docs.opencv.org/4.x/da/d54/group__imgproc__transform.html), Pillow resampling and JPEG, and NumPy sampling. [Albumentations](https://github.com/albumentations-team/albumentations) was reviewed but not added. Existing operations suffice. See [licenses and OFL notices](../ATTRIBUTION.md). No historical assets are included.
- [Vietnamese registration sources](../REFERENCES.md) distinguish long and short car layouts, motorcycles and historical transitions. Three- and four-digit suffixes exercise variable text lengths. They do not reconstruct any specific historical issuance table. Modern-style five-digit suffixes use a 3+2 display grouping. A format match proves neither registration nor authenticity. No official security elements, real identities or physical templates are provided.
