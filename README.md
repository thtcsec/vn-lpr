# VN-LPR

A self-contained synthetic data generation and annotation toolkit for Vietnamese license plate recognition research.

Use fictional car and motorcycle crops to test a data loader, inspect character boxes under occlusion or compare OCR predictions across lighting conditions. Each image carries a visible synthetic footer. After installation, generation and validation run offline on CPU without a model or external dataset.

## Traffic camera research

The traffic profile has 64 synthetic compositions from eight source groups. Use one worker by default. See [source grouping and limitations](docs/TRAFFIC03.md). The original stationary profile remains available by omitting --traffic-set.

```sh
vn-lpr generate runs/road --traffic-set all --count 64 --seed 38141
vn-lpr validate runs/road --mode full
vn-lpr report runs/road
vn-lpr preview runs/road runs/gallery --limit 24 --format both
```

> Release review in progress. See the [Pillow advisory and scope](docs/RISK.md) before installing.

## Quick start

In a fresh Python 3.11 or 3.12 environment, install from the checkout. Use new output directories for each run.

```sh
python -m pip install --require-hashes --only-binary=:all: -r locks/release.txt
python -m pip install --no-index --no-deps --no-build-isolation .
vn-lpr doctor
vn-lpr generate runs/study --count 64 --seed 914601 --progress
vn-lpr report runs/study
vn-lpr validate runs/study
vn-lpr preview runs/study runs/inspection --limit 16 --seed 87013 --format both
```

Open individual PNGs in `runs/study/images/`. The optional last command writes a contact sheet and an interactive `runs/inspection/preview.html` with character boxes. The archived preview below uses the earlier v0.2 schedule. New counts use native-v2. See [planning and scene packs](docs/ENGINEERING.md).

![Sixteen sampled day and night crops across four difficulty levels](docs/images/native.png)

## Using the dataset

- One `manifest.json` records the split, class mapping, generation settings and hashes. Each image has matching `masks/`, `ocr/`, `detection/`, `yolo/` and `metadata/` files.
- Generate the entire dataset in one command. Related scenes and near-duplicate candidates stay together within a run. Combining independently assigned splits can leak scenes across partitions.
- Use `--count` for the native dataset. The no-flag command retains the original fixture. [CLI guide](docs/CLI.md) · [Schemas](docs/SCHEMAS.md) · [Case study](docs/CASE_STUDY.md)

Read the [security model](docs/SECURITY_MODEL.md) before handling outside data. Generation accepts 1 to 256 samples. Use `--preflight` to check available resources. Validation defaults to strict replay.

## Research limits

The baseline library contains **24 synthetic scenes** across 12 motorcycles and 12 cars. Day and night views reuse the same mounts. Larger counts add variants. Fonts can look too uniform, shadows can hide context and some occlusion edges look unnaturally straight. Visible ink measures geometry, not readability.

Identifiers are fictional research strings. The format checks do not establish legal validity, issuance or availability. Real-world recognition performance remains unverified. The [VNLP adapter](docs/VNLP.md) is optional and requires separately authorized data.

[Roadmap](ROADMAP.md) · [References](REFERENCES.md) · [Changes](CHANGELOG.md) · [Attribution](ATTRIBUTION.md)

[MIT](LICENSE) covers the software and project-held artwork rights. The eight AI-generated traffic sheets have separate provenance notes. Three bundled fonts retain their SIL OFL 1.1 notices.
