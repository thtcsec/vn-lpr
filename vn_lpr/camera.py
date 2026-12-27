"""Local-only synthetic camera crop study. No external image inputs."""

import os

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)
ROOT = Path(__file__).resolve().parent
FONT = ROOT / "assets" / "BarlowCondensed-SemiBold.ttf"
FONT_SHA = "7b619d14bc2327509a9ef32b0890f709626f7ecc9ff61191c2a4314c5499d2d9"
W, H = 392, 272
CLASSES = "0123456789KQXZY"
Y, X = np.mgrid[:H, :W].astype(np.float32)


def digest(b):
    return sha256(b).hexdigest()


def font(size):
    if digest(FONT.read_bytes()) != FONT_SHA:
        raise ValueError("Unverified font")
    return ImageFont.truetype(str(FONT), size)


def blob(x, y, a, b):
    return np.exp(-(((X - x) / a) ** 2) - ((Y - y) / b) ** 2)


def texture(rng, h, w, scale):
    return cv.resize(
        rng.standard_normal((max(2, h // scale), max(2, w // scale))).astype("f"),
        (w, h),
        interpolation=cv.INTER_CUBIC,
    )


def faces(token, two, rng):
    """Paint the face and a separate ordinal mask in shared canvas coordinates."""
    w, h = (600, 400) if two else (960, 226)
    base = np.zeros((h, w), np.uint8)
    cv.rectangle(base, (0, 0), (w - 1, h - 1), 117, -1)
    for pad, value in [(4, 239), (8, 96), (13, 210), (18, 229)]:
        cv.rectangle(base, (pad, pad), (w - pad - 1, h - pad - 1), value, -1)
    ink = np.zeros_like(base)
    ids = np.zeros_like(base)
    lines = (
        [token[:2] + "-" + token[2:4], token[4:7] + "." + token[7:]]
        if two
        else [token[:4] + "-" + token[4:7] + "." + token[7:]]
    )
    count = 0
    f = font(200)
    for line, cy in zip(lines, [109, 291] if two else [113]):
        widths = [
            32 if c == "." else 40 if c == "-" else 76 if two else 70 for c in line
        ]
        gap = 21 if two else 16
        x = (w - sum(widths) - gap * (len(line) - 1)) // 2
        for c, width in zip(line, widths):
            stamp = Image.new("L", (240, 280))
            ImageDraw.Draw(stamp).text((5, 0), c, font=f, fill=255, stroke_width=1)
            height = 32 if c == "." else 21 if c == "-" else 150
            glyph = np.asarray(
                stamp.crop(stamp.getbbox()).resize(
                    (width, height), Image.Resampling.LANCZOS
                )
            )
            y = cy - height // 2 + (58 if c == "." else 0)
            ink[y : y + height, x : x + width] = glyph
            if c.isalnum():
                count += 1
                ids[y : y + height, x : x + width][glyph >= 128] = count
            x += width + gap
    if count != len(token):
        raise ValueError("glyph count")
    for x in [30, w - 31]:
        cv.circle(base, (x, h // 2), 10, 109, -1)
        cv.circle(base, (x + 1, h // 2 - 2), 6, 198, -1)
    paper = base.astype("f") + 7 * texture(rng, h, w, 31) + 10 * texture(rng, h, w, 4)
    relief = cv.GaussianBlur(ink, (9, 9), 2).astype("f")
    paper += (
        np.roll(relief, (-3, -2), (0, 1)) - np.roll(relief, (4, 3), (0, 1))
    ) * 0.21
    image = paper * (1 - ink / 255.0) + (19 + texture(rng, h, w, 5) * 6) * ink / 255.0
    alpha = np.zeros_like(ink)
    cv.rectangle(alpha, (17, 0), (w - 18, h - 1), 255, -1)
    cv.rectangle(alpha, (0, 17), (w - 1, h - 18), 255, -1)
    for i in (17, w - 18):
        for j in (17, h - 18):
            cv.circle(alpha, (i, j), 17, 255, -1)
    return image.astype("f"), ids, alpha, lines


def scene(token, two, profile, seed, angle):
    rng = np.random.default_rng(seed)
    tag = profile["key"]
    face, ids, alpha, lines = faces(token, two, rng)
    h, w = ids.shape
    pw, ph = (323, 213) if two else (376, 100)
    corners = np.float32([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * (pw / 2, ph / 2)
    corners[:, 1] *= 1 + corners[:, 0] / pw * profile["yaw"]
    a = np.deg2rad(angle + profile["roll"])
    corners = corners @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    corners += [W / 2 + profile["shift"], H / 2 + (11 if two else 6)]
    proj = cv.getPerspectiveTransform(
        np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]),
        corners.astype("f"),
    )

    def project(arr, mode=cv.INTER_LINEAR):
        return cv.warpPerspective(arr, proj, (W, H), flags=mode)

    mask = project(ids, cv.INTER_NEAREST)
    # Measure visibility against the uncut projected glyphs, including out-of-frame ink.
    padded = np.array([[1.0, 0.0, 100.0], [0.0, 1.0, 100.0], [0.0, 0.0, 1.0]]) @ proj
    full = cv.warpPerspective(ids, padded, (W + 200, H + 200), flags=cv.INTER_NEAREST)
    totals = np.bincount(full.ravel(), minlength=len(token) + 1)
    bg = 21 + 16 * texture(rng, H, W, 63) + 5 * texture(rng, H, W, 8)
    frame = bg[..., None] * np.array([0.74, 0.97, 1.03])
    lamp_y = (10 if two else 48) + rng.integers(-12, 6)
    lamp_x = 195 + rng.integers(-57, 57)
    strength = rng.uniform(0.4, 1.2) if two else 0.13
    frame += strength * blob(lamp_x, lamp_y, 97, 19)[..., None] * [208, 30, 24]
    frame += strength * blob(lamp_x, lamp_y - 2, 71, 5)[..., None] * [155, 95, 86]
    frame += blob(66, 107, 9, 148)[..., None] * [39, 68, 66]
    frame += blob(354, 170, 5, 93)[..., None] * [59, 74, 62]
    mat = project(alpha) / 255.0
    back = cv.dilate(mat, np.ones((13, 13), np.uint8))
    frame = np.where(back[..., None] > 0, frame * 0.34, frame)
    light = 1.02 - 0.21 * ((X - 190) / 220) ** 2 - 0.08 * ((Y - 154) / 160) ** 2
    light += 0.052 * texture(rng, H, W, 39)
    light += (0.105 if tag in ("wet", "motion") else 0.036) * texture(rng, H, W, 7)
    if tag == "shadow":
        light *= 0.48 + 0.52 * np.clip((X - 0.55 * Y - 35) / 58, 0, 1)
    if tag == "night":
        light *= 1.24
    if tag == "edge":
        light *= 0.76
    panel = project(face) * light
    frame = frame * (1 - mat[..., None]) + (panel * mat)[..., None] * profile["tint"]
    if tag == "wet":
        for _ in range(140):
            x, y = rng.integers(0, W), rng.integers(0, H)
            cv.line(
                frame, (int(x), int(y)), (int(x - 4), int(y + 11)), (180, 195, 204), 1
            )
        frame += blob(240, 118, 60, 69)[..., None] * 88
        frame = np.minimum(frame * 0.65 + 61, 233)
    if tag == "night":
        gray = frame.mean(axis=2)
        gray = (
            gray * 0.50
            + cv.GaussianBlur(np.maximum(gray - 148, 0), (0, 0), 7) * 0.44
            + 50
        )
        gray += 67 * blob(184, 32, 83, 44)
        gray = (
            195
            + 32 * np.tanh((gray - 195) / 32).clip(min=0)
            + np.minimum(gray - 195, 0)
        )
        gray = gray * 0.94 + 8
        frame = np.repeat(gray[..., None], 3, axis=2)
    if tag == "day":
        frame = frame * 0.94 + 19
    if tag == "edge":
        frame += 9
    if tag == "edge":
        obstruction = (
            X > (344 if two else 378) + 0.081 * (Y - 142) + texture(rng, H, W, 17) * 3
        )
        frame[obstruction] = (26 + texture(rng, H, W, 8)[obstruction, None] * 9) * [
            0.95,
            1.0,
            1.06,
        ]
        mask[obstruction] = 0
    frame = np.clip(frame, 0, 255).astype("f")
    k = profile["motion"]
    if k > 1:
        kernel = np.zeros((k, k), np.float32)
        cv.line(kernel, (0, k // 2 - 1), (k - 1, k // 2 + 1), 1, 1)
        frame = cv.filter2D(frame, -1, kernel / kernel.sum())
    frame = cv.GaussianBlur(frame, (0, 0), profile["sigma"])
    sw = profile["width"]
    small = cv.resize(frame, (sw, round(H * sw / W)), interpolation=cv.INTER_AREA)
    small += rng.normal(0, profile["noise"], small.shape[:2])[..., None]
    small = np.clip(small, 0, 255).astype("uint8")
    compressed = BytesIO()
    Image.fromarray(small).save(
        compressed, "JPEG", quality=profile["jpeg"], subsampling=2
    )
    crop = Image.open(BytesIO(compressed.getvalue())).resize(
        (W, H), Image.Resampling.BICUBIC
    )
    output = Image.new("RGB", (W, H + 26), "#102531")
    output.paste(crop)
    ImageDraw.Draw(output).text(
        (10, H + 2),
        "SYNTHETIC   /   FICTIONAL RESEARCH SAMPLE",
        font=font(16),
        fill="#c1f6e6",
    )
    return output, mask, totals, lines, corners.round(2).tolist()
