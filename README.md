# VN-LPR

Generate fictional Vietnamese license plate research crops with character boxes, instance masks and OCR transcripts. Test a data loader, inspect partial characters or compare OCR predictions across lighting conditions. Generation runs offline on CPU after installation.

> This version uses [Pillow 13.1.0](docs/RISK.md).

## Install and run

From a checkout in a fresh Python 3.11 or 3.12 environment on Windows or Ubuntu:

```sh
python -m pip install .
vn-lpr run
```

Run the second command from any working directory. It generates 64 marked synthetic images, validates them by replay and samples up to 16 views. No browser opens by default.

## Find your results

Open **`outputs/run-001/index.html`** locally. Click the gallery to toggle character boxes. Each run reserves a new numbered directory. The terminal prints its absolute path.

- `dataset/images/` contains the individual PNGs. Matching files live in `masks/`, `ocr/`, `detection/`, `yolo/` and `metadata/` inside the dataset.
- `dataset/manifest.json` records splits, settings and hashes. Keep related samples together. Combining splits across runs can leak scenes.
- `summary.json` records the seed, configuration, validation result and quality counts.
- `preview/` contains the optional contact sheet, HTML gallery and selected IDs.

![Stationary research samples with day and night views](docs/images/native.png)

## Customize

```sh
vn-lpr run --interactive
vn-lpr run --count 16 --seed 42 --output "my studies" --open
vn-lpr run --count 128 --no-preview
vn-lpr help run
vn-lpr validate outputs/run-001/dataset
```

| Run option | Meaning |
|---|---|
| `--count` | 1–256 images, default 64 |
| `--seed` | Random by default. Reuse the recorded integer from 0 through 9223372036854775807 |
| `--output` | Parent folder, default `./outputs`. Use a trusted local directory without links |
| `--interactive` | Numbered choices and confirmation in a terminal |
| `--open` | Request the default browser after success |
| `--no-preview` | Keep the index and summary, skip the gallery. Incompatible with `--open` |
| `--profile` | Default `traffic` with 64 compositions from eight sources, or `stationary` |
| `--workers` | 1 by default, maximum 2 |
| `--resolution` | Traffic only, 392x298 by default, 343x264 or 294x230 |
| `--typography` | Single-line passenger cars only. Default `balanced-v1`, or `standard-v1`, `slim-v1`, `original` |
| `--vehicles` | Traffic weights for scooter, motorcycle, car, van and truck. Default `2,2,2,1,1`, each 0–100 with at least one positive |

### Compare lettering on the same cars

```sh
vn-lpr generate standard --traffic-set all --vehicles 0,0,1,0,0 --count 20 --seed 43146 --typography standard-v1
vn-lpr generate slim --traffic-set all --vehicles 0,0,1,0,0 --count 20 --seed 43146 --typography slim-v1
```

Compare matching filenames. Both commands retain two-line cars as controls. Single-line crops share a font family, scene, text and pose. The slim study narrows glyphs, uses weight 400 on Oswald and Roboto Condensed and thins the fixed Barlow strokes. These are visual proxies for older lettering. No official typeface or OCR gain is established.

Native `run` and `generate --count` balance font families within difficulty levels for eligible parents, then balance stroke styles per family and difficulty. Paired lighting views share lettering. Inspect `single_car_tier_font_style` in quality counts for actual coverage. Small groups and individual splits can be uneven. Use `--typography original` for the v0.3.0 schedule. Keep matching parents in the same split across experiments.


```sh
vn-lpr run --resolution 343x264 --vehicles 1,1,2,1,1 --workers 2
vn-lpr run --profile stationary
```

See [traffic grouping](docs/TRAFFIC03.md) and [scene packs](docs/ENGINEERING.md). The archived gallery above shows the earlier stationary schedule. The standalone generate command retains its existing defaults. For JSON output use the existing commands individually, starting with `vn-lpr generate study --count 64`. See [CLI](docs/CLI.md), [schemas](docs/SCHEMAS.md) and [case study](docs/CASE_STUDY.md).

Read the [security model](docs/SECURITY_MODEL.md) before handling outside data. Use `vn-lpr generate study --count 64 --preflight` to estimate resources. Validation defaults to strict replay.

## Research limits

The baseline library contains **24 synthetic scenes** across 12 motorcycles and 12 cars. Day and night views reuse the same mounts. Larger counts add variants. Fonts can look too uniform, shadows can hide context and some occlusion edges look unnaturally straight. Visible ink measures geometry, not readability.

Identifiers are fictional research strings. The format checks do not establish legal validity, issuance or availability. Real-world recognition performance remains unverified. The [VNLP adapter](docs/VNLP.md) is optional and requires separately authorized data.

[Roadmap](ROADMAP.md) · [References](REFERENCES.md) · [Changes](CHANGELOG.md) · [Attribution](ATTRIBUTION.md)

[MIT](LICENSE) covers the software and project-held artwork rights. The eight AI-generated traffic sheets have separate provenance notes. Three bundled fonts retain their SIL OFL 1.1 notices.
