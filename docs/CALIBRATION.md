# Offline calibration study

The package includes a self-contained renderer. Optional analysis uses OpenCV and NumPy already required by the generator. It does not run during generation. The code never needs a provider dataset, API key, model or private image.

## Repeat the synthetic experiment

Use the installed package from the checkout with fresh output folders. The runner rejects Python socket creation, resolution and subprocess launch via an audit hook. It probes socket creation before each command and exits if the probe succeeds. This checks the interpreter path, not OS network isolation or native network syscalls. No machine-wide network setting changes.

```sh
python offline_check.py generate runs/base --control
python offline_check.py generate runs/matched --calibrated
python offline_check.py validate runs/matched
python offline_check.py benchmark --calibrated
python review.py runs/matched --out runs/inspection
python calibrate.py --synthetic runs/base
python calibrate.py --synthetic runs/matched
python -m unittest discover -s tests -v
```

The two arms share parent IDs, font, transcript, pose, obstruction, sampling grid, codec and seed. Day and night pairs share masks. Control uses the existing domain appearance. The intervention bundles luminance, saturation, ink reflectance, body reflections, suspension and wheel shading. Differences cannot be attributed to one change in isolation. Don't concatenate paired runs as independent data.

## Vehicle and text checks

- Car scenes use a recessed panel or front grille. A short car layout has three symbols above the sequence. A long car has a separator after its single series letter. Recess lighting is tied to the mount.
- Motorcycle scenes place two rows below the rear lamp. A two-letter or letter-digit series follows the fictional prefix. A tilted mount, mudguard, wheel and suspension provide context. All are approximate.
- The historical length exercises include three- and four-digit endings and motorcycle letter-digit series with four or five digits. A five-digit ending displays a 3+2 grouping. Shortened samples exclude zero-only suffixes. Letter-digit series use a separate seeded draw from 1–9. The resulting combinations are research categories, not a registration authority's allocation rules. See [historical sources](../REFERENCES.md).
- The [weight vectors](CLI.md#weighting-the-gallery) control the parent sampler. Shortening can alter the resulting frequencies. The five leading digits and small fixed design remain biased. Read settings.format and the ordered manifest classes rather than inferring category from text or row count. Q remains reserved for classic samples. Geometry checks exclude punctuation and the synthetic footer.
- Barlow Condensed, Oswald and Roboto Condensed use the [bundled OFL notices](../ATTRIBUTION.md). Ink reflectance changes appearance without moving the projected ordinal mask. The preview includes matched font controls. No rank by OCR accuracy is implied.

## Optional reference study

A human selected one interior scene rectangle per retained source. The local experiment used 30 selections (14 daylight-like and 16 night-like) from 31 distinct supplied screenshots, omitting one near-repeat. For grids, select only one unobstructed interior. Avoid UI, prediction text, badges, frame borders, arrows and letterboxing. Do not inpaint or read identifiers. Lighting is an appearance judgment, not verified capture metadata. Repeated views may remain. The collection is a convenience sample.

For your own authorized material, keep an array of rows like the example below in a trusted folder outside the checkout. Use a relative file and half-open pixel edges left, top, right, bottom. Run `python calibrate.py --regions /local/regions.local.json`. Select regions yourself. The helper checks bounds but cannot detect overlays. Each supplied group needs at least five crops. Never commit the table, filenames, images or per-image statistics. This example is illustrative.

```json
[{"file":"example.png","lighting":"day","roi":[20,30,250,170]}]
```

The private ROI map is deliberately excluded. Regenerating the synthetic experiment requires only the rounded constants in vn_lpr/calibration.py. Independent reproduction of the private estimates would require the same authorized selections.

Each rectangle is area-resampled to 160 × 96 for comparisons. Generated samples use the 392 × 272 scene before the footer. Width and height measure displayed crop extent only. Aspect ratio, viewer interpolation and camera processing confound sharpness. For each lighting group the helper returns 25th, 50th and 75th percentiles. Mean grayscale, within-crop standard deviation, channel range and dark fraction guide rounded targets. The dark fraction is paired in reverse order with brightness. These are design choices, not measured joint distributions.

Other diagnostics include mean absolute Laplacian, highlight fraction, variation of 16 tile means and the share of mean-centered real FFT half-spectrum energy below 0.08 cycles per grid pixel. Tile and frequency statistics describe spatial variation, not counts of independent scenes. No individual spectrum is stored. Only group-level statistics inform the public code.

[Fourier Domain Adaptation](https://arxiv.org/abs/2004.05498) replaces low-frequency amplitude information using a target image. Here direct transfer would tie outputs to private pixels. We use spectra for diagnosis only. [Statistical color transfer](https://pages.cs.wisc.edu/~dyer/cs534/papers/color-transfer-cga2001.pdf) motivated the bounded adjustment of luminance moments and channel spread. This implementation uses neither that paper's exact color space nor a learned adapter.


## Results on the matched release candidate

Seed 42173, two recipes × 48 views. The table reports group medians across the full scene, excluding the footer. The separate background-only measurements for older recipes in QUALITY.md have different denominators.

| Day / night | Control | Calibrated | Private aggregate |
|---|---:|---:|---:|
| Mean luminance | 75.24 / 44.32 | 88.61 / 62.58 | 98.44 / 91.43 |
| Contrast | 41.05 / 55.74 | 56.16 / 62.39 | 62.01 / 68.68 |
| Channel range | 13.70 / 16.89 | 11.49 / 1.55 | 13.87 / 2.74 |
| Dark pixels below 16 (%) | 3.16 / 31.10 | 9.15 / 15.86 | 11.14 / 14.77 |
| Highlights at least 245 (%) | 0.01 / 0.20 | 0.57 / 1.58 | 0.00 / 0.88 |
| Edge magnitude | 13.70 / 11.04 | 14.26 / 10.94 | 14.11 / 10.65 |
| Low band (%) | 78.19 / 87.55 | 80.93 / 88.90 | 80.44 / 89.14 |
| Tile variation | 23.81 / 40.33 | 36.81 / 45.35 | 33.73 / 50.09 |

Mean intensity and contrast move closer in both groups. Night remains about 29 grayscale levels darker than the reference median. Day color spread moves away from the reference. Highlight clipping increases in both groups and night color drops below target. The original reference crops have varying field of view and median displayed widths about 441 and 427 pixels. Neither sensor resolution nor true scene diversity can be inferred. Statistics describe the calibration set itself. No independent recognition or photographic realism claim follows.

| Vehicle | Views by layout and ending |
|---|---|
| Motorcycles | 12 two-letter with five digits, 6 letter-digit with five digits, 6 letter-digit with four digits |
| Cars | 12 long with five digits, 4 long with four digits, 6 short with five digits, 2 short with three digits |

All three faces appear 16 times each. All 20 gallery letters and 10 digits appear. Exact and near-duplicate checks returned zero within the calibrated run. There were 24 groups split across 36/6/6 views. The 394 boxes include 22 partial glyphs with minimum retained ink 66.9%. The two arms have identical projected corners and all 192 non-image annotation files match byte for byte. No real transcripts enter the comparison. Sample size and repeated material patterns limit generalization.
