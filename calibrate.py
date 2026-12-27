"""Optional local analysis of manually selected, UI-free scene rectangles."""

import argparse
import json
from pathlib import Path
import cv2 as cv
import numpy as np

cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)


def features(image):
    """BGR input without overlays. All spatial measures use a common grid."""
    h, w = image.shape[:2]
    small = cv.resize(image, (160, 96), interpolation=cv.INTER_AREA)
    y = cv.cvtColor(small, cv.COLOR_BGR2GRAY).astype(np.float32)
    energy = np.abs(np.fft.rfft2(y - y.mean())) ** 2
    f = np.hypot(np.fft.fftfreq(96)[:, None], np.fft.rfftfreq(160))
    return np.array(
        [
            w,
            h,
            y.mean(),
            y.std(),
            np.ptp(small, axis=2).mean(),
            np.mean(y >= 245) * 100,
            np.mean(y < 16) * 100,
            np.abs(cv.Laplacian(y, cv.CV_32F)).mean(),
            100 * energy[f < 0.08].sum() / max(1, energy.sum()),
            y.reshape(4, 24, 4, 40).mean((1, 3)).std(),
        ]
    )


def summarize(pairs):
    groups = {}
    for k, im in pairs:
        groups.setdefault(k, []).append(features(im))
    if any(len(v) < 5 for v in groups.values()) or not groups:
        raise ValueError("need at least five crops per group")
    return {
        k: np.percentile(v, [25, 50, 75], axis=0).round(2).tolist()
        for k, v in groups.items()
    }


COLUMNS = [
    "width",
    "height",
    "mean",
    "contrast",
    "channel_range",
    "bright_pct",
    "dark_pct",
    "edge",
    "low_band_pct",
    "tile_std",
]


def regions(table):
    rows = json.loads(table.read_bytes())
    for row in rows:
        key = row["lighting"]
        if key not in ("day", "night"):
            raise ValueError("invalid stratum")
        a, b, c, d = row["roi"]
        file = (table.parent / row["file"]).resolve()
        if not file.is_relative_to(
            table.parent.resolve()
        ) or file.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            raise ValueError("invalid source")
        image = cv.imdecode(np.fromfile(file, dtype=np.uint8), 1)
        if image is None or not (
            0 <= a < c <= image.shape[1] and 0 <= b < d <= image.shape[0]
        ):
            raise ValueError("invalid rectangle")
        yield key, image[b:d, a:c]


def run(folder):
    data = json.loads((folder / "manifest.json").read_bytes())
    if data.get("synthetic") is not True:
        raise ValueError("expected a synthetic run")
    for r in data["records"]:
        image = cv.imdecode(
            np.fromfile(folder / "images" / (r["id"] + ".png"), dtype=np.uint8), 1
        )
        yield r["profile"], image[:272]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--regions", type=Path)
    group.add_argument("--synthetic", type=Path)
    options = parser.parse_args()
    try:
        stats = summarize(
            regions(options.regions) if options.regions else run(options.synthetic)
        )
    except (ValueError, KeyError, TypeError, OSError, cv.error, IndexError):
        parser.exit(1, "Check local inputs, lighting groups and ROI bounds.\n")
    print(json.dumps(dict(columns=COLUMNS, quartiles=stats), indent=2))
