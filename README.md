# VN-LPR

A self-contained synthetic data generation and annotation toolkit for Vietnamese license plate recognition research.

Use fictional car and motorcycle crops to test a data loader, inspect character boxes under occlusion or compare OCR predictions across lighting conditions. Each image carries a visible synthetic footer. After installation, generation and validation run offline on CPU without a model or external dataset.

## Quick start

In a fresh Python 3.11 or 3.12 environment, install from the checkout. Use new output directories for each run.

```sh
python -m pip install .
vn-lpr generate runs/study --count 64 --seed 914601
vn-lpr validate runs/study
vn-lpr preview runs/study runs/inspection --limit 16 --seed 87013 --format both
```

Open individual PNGs in `runs/study/images/`. The optional last command writes a contact sheet and an interactive `runs/inspection/preview.html` with character boxes. The preview below comes from these commands.

![Sixteen sampled day and night crops across four difficulty levels](docs/images/native.png)

## Using the dataset

- One `manifest.json` records the split, class mapping, generation settings and hashes. Each image has matching `masks/`, `ocr/`, `detection/`, `yolo/` and `metadata/` files.
- Generate the entire dataset in one command. Related scenes and near-duplicate candidates stay together within a run. Combining independently assigned splits can leak scenes across partitions.
- Use `--count` for the native dataset. The no-flag command retains the original fixture. [CLI guide](docs/CLI.md) · [Schemas](docs/SCHEMAS.md) · [Case study](docs/CASE_STUDY.md)

## Research limits

The finite library contains **24 synthetic scenes** across 12 motorcycles and 12 cars. Day and night views reuse the same mounts. Larger counts add variants. Fonts can look too uniform, shadows can hide context and some occlusion edges look unnaturally straight. Visible ink measures geometry, not readability.

Identifiers are fictional research strings. The format checks do not establish legal validity, issuance or availability. Real-world recognition performance remains unverified. The [VNLP adapter](docs/VNLP.md) is optional and requires separately authorized data.

[Roadmap](ROADMAP.md) · [References](REFERENCES.md) · [Changes](CHANGELOG.md) · [Attribution](ATTRIBUTION.md)

[MIT](LICENSE) covers the software and project-held artwork rights. Three bundled fonts retain their SIL OFL 1.1 notices.
