"""Original generated vehicle art, registered to blank mount corners."""

from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import cv2 as cv
import numpy as np
from .formats import PLAN, describe
from .profiles import TIERS, FONTS

from .packs import BUILTIN

MOUNTS = [r["quad"] for r in BUILTIN[:8]]
SHEETS = {r["file"]: r["sha256"] for r in BUILTIN}
ASSET_SHA = SHEETS["vehicles.png"]


@lru_cache(maxsize=3)
def atlas(name="vehicles.png"):
    raw = (Path(__file__).parent / "assets" / name).read_bytes()
    if sha256(raw).hexdigest() != SHEETS[name]:
        raise ValueError("vehicle artwork digest mismatch")
    return cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)[:, :, ::-1]


def profile(key, i, token, parent, arm, tier=None):
    vehicle, layout, _ = PLAN[i]
    tier = i % 4 if tier is None else tier
    # Fit the scene to 392x272. Vary framing and plate tilt together with the body.
    rect = [
        (28, 42, 474, 352),
        (34, 61, 450, 369),
        (44, 47, 462, 357),
        (24, 52, 434, 369),
        (8, 45, 504, 370),
        (31, 62, 483, 342),
        (10, 62, 500, 370),
        (31, 42, 483, 348),
    ][i]
    x, y, r, b = rect
    corners = (np.float32(MOUNTS[i]) - [x, y]) * [392 / (r - x), 272 / (b - y)]
    return dict(
        key=key,
        vehicle=vehicle,
        mount="tail" if i < 4 else "grille" if layout == "single" else "recess",
        lighting=key,
        typeface=FONTS[i % 3],
        format=describe(i, token, parent),
        series_end=len(token) - 5,
        suffix_length=5,
        tile=i,
        rect=rect,
        quad=corners.round(3).tolist(),
        arm=arm,
        style=i % 4,
        surround=[52, 63, 69],
        scale=1,
        roll=0,
        body_roll=0,
        shift=0,
        yaw=0,
        shade=0.92,
        night_mode=["mono", "warm", "cool", "mono", "cool", "mono", "warm", "mono"][i],
        condition=["clear", "shadow", "motion", "edge"][tier],
        difficulty=TIERS[tier],
        obstruction="left" if i < 4 else "bottom",
        resample="linear",
        width=[206, 154, 134, 104][tier],
        jpeg=[76, 59, 41, 32][tier],
        sigma=[0.8, 1, 1.35, 1.5][tier],
        noise=2 + tier,
        motion=[1, 1, 7, 3][tier],
        tint=[0.96, 0.99, 1.0],
    )


def backdrop(p):
    i = p["tile"]
    x, y, r, b = p["rect"]
    x0, y0 = i % 2 * 512, i // 2 * 384
    if "_local" in p:
        tile = p["_local"][y:b, x:r]
    else:
        tile = atlas(p.get("sheet", "vehicles.png"))[y0 + y : y0 + b, x0 + x : x0 + r]
    rgb = cv.resize(tile, (392, 272), interpolation=cv.INTER_AREA).astype("f")
    if p["key"] == "night":
        # Red lens response and localized lamp spill belong to the vehicle.
        red = np.clip((rgb[:, :, 0] - rgb[:, :, 1] * 1.5 - 25) / 70, 0, 1)
        rgb *= np.array([0.16, 0.17, 0.21])
        if i < 4:
            rgb += red[..., None] * [230, 12, 5]
            rgb += cv.GaussianBlur(red, (0, 0), 11)[..., None] * [163, 21, 9]
        if p["mount"] == "recess":
            yy, xx = np.mgrid[:272, :392]
            for u, v in p["quad"][:2]:
                center = u * 0.65 + 196 * 0.35
                rgb += np.exp(-(((xx - center) / 23) ** 2) - ((yy - v + 18) / 10) ** 2)[
                    ..., None
                ] * [230, 219, 178]
    return rgb
