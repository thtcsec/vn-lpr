# VN-LPR

A small CPU toolkit for generating fictional Vietnamese-layout OCR research crops, checking character annotations and scoring independently authorized predictions. **v0.1.0-alpha** is a research prototype.

![Synthetic crops across six camera conditions](contact.png)

[Annotation overlays](overlays.png) · [Example manifest](samples/manifest.json) · [Dataset schemas](docs/SCHEMAS.md) · [Research and regulations](REFERENCES.md)

Open `preview.html` in a local checkout with the samples folder beside it. Toggle the boxes and inspect each transcript, mask and recipe. Green marks full geometric visibility and amber marks partial visibility.

## Quick start

Use Python 3.11 or 3.12 in an isolated environment. Run from the repository root.

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# On Linux or macOS use source .venv/bin/activate instead
python -m pip install .
vn-lpr generate runs/demo
vn-lpr validate runs/demo
```

The default command creates 24 marked images from four fictional parents under six profiles. The committed examples contain 18 two-line and six single-line images with 216 mask-derived boxes. All four parents have daylight, night, motion, rain/glare, shadow and dim obstruction variants.

## CLI

| Command | Result |
|---|---|
| `vn-lpr generate runs/second --seed 712 --families 2` | Create 48 samples in a fresh directory. Seed range is 0 through 2⁶³−1. Each of 1–8 families adds four parents, with additional deterministic variation in sampling, noise, blur and JPEG quality. |
| `vn-lpr validate runs/second` | Re-render and verify every file, then print JSON counts by class, profile, layout and partition, plus visibility and duplicate statistics. |
| `vn-lpr benchmark` | Time three one-worker builds with validation in temporary directories and compare the results. |
| `vn-lpr score /local/authorized.json /local/predictions.json` | Check independent local crop references and report aggregate exact match and character error rate. See the [contract](docs/SCHEMAS.md#external-ocr-evaluation). |

The equivalent module command is `python -m vn_lpr`. Run tests with `python -m unittest discover -s tests -v`. The optional `python review.py` refreshes the sheets and HTML from the fixed 24-sample checkout, not arbitrary external inputs.

## CPU measurement

On an Intel Core i7-13620H laptop running Windows 11, one worker produced **2.41 validated samples/s** at the median. Three 24-sample runs took 9.94, 10.49 and 9.73 seconds, including rendering, disk writes, replay and annotation checks. Imports, preview generation and cleanup were outside the timer. No dedicated warm-up or hardware isolation. Other applications were open. These timings describe this workload only.

The measured host used CPython 3.11.9, NumPy 2.2.6, Pillow 11.3.0 and OpenCV 4.10.0 via the existing contrib wheel. The package uses the headless OpenCV build. PNG bytes may vary across platforms, codecs and font engines. Validate a fresh local build on the same environment. The tests independently check the shipped file hashes. No GPU or model download is needed.

## Limits

- All identifiers use deliberately fictional letter prefixes. These low-resolution marked crops contain no issuing logic, physical templates or official security features.
- The typeface and simulated illumination are approximations. A fixed footer, repeated backgrounds and limited vocabulary can create shortcuts. A few hand-selected conditions cannot establish photographic fidelity.
- The default split contains just four independent groups. It demonstrates grouping and data integrity. It cannot estimate real-world recognition performance.
- No real images, pretrained models, training, camera services or tracking are included. External datasets have their own authorization requirements.

[MIT](LICENSE) for original code and fictional outputs. Barlow Condensed is distributed under [SIL OFL 1.1](vn_lpr/assets/OFL.txt). See [attribution](ATTRIBUTION.md) and [changes](CHANGELOG.md).
