"""Bounded moment matching using rounded sample summaries only."""

import cv2 as cv
import numpy as np

# Quartiles of crop mean, within-crop contrast and mean channel range.
REFERENCE = {
    "day": [[63, 54, 9], [98, 62, 14], [124, 72, 23]],
    "night": [[53, 59, 1], [91, 69, 3], [120, 82, 20]],
}


def settings(key, index):
    # Rotate bins across tier and vehicle, independently of the text seed.
    slot = (index % 3 + index // 3 + index // 12) % 3
    tone, contrast, chroma = REFERENCE[key][slot]
    return dict(
        mean=tone,
        shadow_pct=([17, 11, 2] if key == "day" else [44, 15, 2])[slot],
        contrast=contrast,
        chroma=chroma,
        ink=[0.02, 0.09, 0.16][(index + index // 3) % 3],
        amber=index in (14, 22) and key == "day",
    )


def transfer(frame, cfg):
    """Apply an RGB luminance transform before the sampling and codec stages."""
    rgb = np.clip(frame, 0, 255).astype(np.float32)
    y = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
    gain = np.clip(cfg["contrast"] / max(1.0, float(y.std())), 0.75, 1.85)
    lifted = (y - y.mean()) * gain + 0.8 * cfg["mean"] + 0.2 * y.mean()
    # A global offset alone turns deep shadows into flat gray. Anchor the
    # lower tail independently and keep the scene mean as the upper pivot.
    floor = np.percentile(lifted, cfg["shadow_pct"])
    pivot = max(float(lifted.mean()), floor + 8)
    if floor > 15:
        lifted -= np.clip((pivot - lifted) / (pivot - floor), 0, 1) * (floor - 15)
    spread = np.ptp(rgb, axis=2).mean()
    saturation = np.clip(1.25 * cfg["chroma"] / max(1.0, float(spread)), 0.02, 1.45)
    return lifted[..., None] + (rgb - y[..., None]) * saturation
