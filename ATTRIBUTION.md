# Attribution and reuse boundaries

The [MIT license](LICENSE) applies to the project's original software, documentation, procedural artwork and generated fictional examples. The typeface is separately licensed. These terms do not convey rights to any historical repository or external dataset.

## Implementation history

- Earlier research on typography, row layout, background availability, weather effects and annotation alignment informed the choice of test conditions. The examples use original procedural scenes and fictional text.
- **[NNDam/Vietnamese-License-Plate-Generator](https://github.com/NNDam/Vietnamese-License-Plate-Generator/tree/b440ae69f0c897a767bb5b877cf348445ae89fbb)** at `b440ae69f0c897a767bb5b877cf348445ae89fbb` provided historical examples of one- and two-row rendering, punctuation handling and per-character annotations. No affirmative reuse permission was established for its font, photos, code or sample outputs. None are distributed here.
- **[thtcsec/vn-lpr-gpu-synthesis, January](https://github.com/thtcsec/vn-lpr-gpu-synthesis/tree/62e2e9867a1bcb40f90cacfe7bbe15a1ad73b887)** at `62e2e9867a1bcb40f90cacfe7bbe15a1ad73b887` and **[March](https://github.com/thtcsec/vn-lpr-gpu-synthesis/tree/7380fc17393c01fdd27ef7ed91616b839d95af02)** at `7380fc17393c01fdd27ef7ed91616b839d95af02` motivated the shared pixel and label transforms. January could pair transformed images with original boxes. March tracked boxes through augmentations. This implementation projects an ordinal mask. No historical code or speed claims were carried over.
- **[thtcsec/vn-lpr-auto-trainer, January](https://github.com/thtcsec/vn-lpr-auto-trainer/tree/aceb7f9fd0d033d971cc2457d63498226b5c9254)** at `aceb7f9fd0d033d971cc2457d63498226b5c9254` and **[March](https://github.com/thtcsec/vn-lpr-auto-trainer/tree/99d02a32fd84af2caf3b84213b4c96e17598fca1)** at `99d02a32fd84af2caf3b84213b4c96e17598fca1` exposed risks in file-level splitting and metric interpretation. This project groups related samples, validates complete file sets and scores held-out predictions separately. No trainer or publishing automation was imported.

The two historical thtcsec repositories have inconsistent MIT references and additional restrictions. This release uses independently written components and excludes the disputed material.

## New work

The accepted research prototype supplies the camera-style renderer, synthetic marks and mask-derived labels. The alpha extends that implementation with seeded variations, connected-component splits, statistics, replay, an aggregate OCR scorer and CPU measurements. All synthetic text is generated from an artificial prefix vocabulary. Backgrounds, illumination, distortion and obstruction are procedural. Public examples contain no source photography.

## Included font

Barlow Condensed SemiBold, copyright 2017 The Barlow Project Authors. The unmodified [font](vn_lpr/assets/BarlowCondensed-SemiBold.ttf) and [license](vn_lpr/assets/OFL.txt) come from [google/fonts at cffbc424fcb5505f068e47bd9e0ee9c20e0d183b](https://github.com/google/fonts/tree/cffbc424fcb5505f068e47bd9e0ee9c20e0d183b/ofl/barlowcondensed). The font remains under SIL OFL 1.1. Retain its copyright and license when redistributing. Do not sell the font on its own. The [OFL FAQ](https://openfontlicense.org/ofl-faq/) explains treatment of artwork.

| File | SHA-256 |
|---|---|
| BarlowCondensed-SemiBold.ttf | `7b619d14bc2327509a9ef32b0890f709626f7ecc9ff61191c2a4314c5499d2d9` |
| OFL.txt | `186d750eb496a4c17a76385f82be6aea2ac1cf2de074a811d63786cf374ea73f` |

## External dependencies and data

[Python](https://docs.python.org/3.11/license.html), [NumPy](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt), [Pillow](https://github.com/python-pillow/Pillow/blob/11.3.0/LICENSE), [OpenCV](https://github.com/opencv/opencv/blob/4.10.0/LICENSE) and its [Python packaging](https://github.com/opencv/opencv-python/blob/4.x/LICENSE.txt) retain their own terms. No interpreter, native wheel, model weights or third-party dataset is bundled. See [references](REFERENCES.md) for research access requirements. Dataset users must independently obtain authorization.
