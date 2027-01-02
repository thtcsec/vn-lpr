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


ALTERNATIVES = {
    "Oswald": "5b38c246e255a12f5712d640d56bcced0472466fc68983d2d0410ec0457c2817",
    "RobotoCondensed": "dace262afcee68a5276f200d8026c57221735c0118ab5fda8c2c0d3dc409a8d0",
}


def research_font(name, slim=False):
    if name == "Barlow":
        return font(200)
    if name not in ALTERNATIVES:
        raise ValueError("Unknown font")
    data = (ROOT / "assets" / (name + ".ttf")).read_bytes()
    if digest(data) != ALTERNATIVES[name]:
        raise ValueError("Unverified font")
    face = ImageFont.truetype(BytesIO(data), 200)
    face.set_variation_by_axes([400 if slim else 600])
    return face


def faces(token, two, rng, road=False, typeface="Barlow", split=None, slim=False):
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
    if road and not two:
        lines = [token[:3] + "-" + token[3:6] + "." + token[6:]]
    if split:
        tail = token[split:]
        if len(tail) == 5:
            tail = tail[:3] + "." + tail[3:]
        head = token[:2] + "-" + token[2:split] if split == 4 else token[:split]
        lines = [head, tail] if two else [head + "-" + tail]
    count = 0
    f = research_font(typeface, slim)
    for line, cy in zip(lines, [109, 291] if two else [113]):
        widths = [
            32 if c == "." else 40 if c == "-" else 76 if two else 70 for c in line
        ]
        gap = 21 if two else 16
        if road:
            widths = [
                21 if c == "." else 32 if c == "-" else 73 if two else 85 for c in line
            ]
            gap = 29 if two else 17
            if split and two and split == 3:
                widths = [23 if c == "." else 83 for c in line]
                gap = 24
            if split and len(line) == 4 and line.isnumeric():
                gap = 47
        x = (w - sum(widths) - gap * (len(line) - 1)) // 2
        for c, width in zip(line, widths):
            stamp = Image.new("L", (240, 280))
            ImageDraw.Draw(stamp).text(
                (5, 0), c, font=f, fill=255, stroke_width=0 if road else 1
            )
            height = 32 if c == "." else 21 if c == "-" else 150
            if road and c.isalnum():
                height = 157 if two else 146
            glyph = np.asarray(
                stamp.crop(stamp.getbbox()).resize(
                    (width, height), Image.Resampling.LANCZOS
                )
            )
            if road and c.isalnum():
                if c == "1":
                    glyph = cv.resize(glyph, (width // 2, height))
                    glyph = cv.copyMakeBorder(
                        glyph,
                        0,
                        0,
                        width // 4,
                        width - width // 2 - width // 4,
                        cv.BORDER_CONSTANT,
                    )
                if slim:
                    # Keep advance, punctuation, and glyph centres fixed.
                    pad = width // 14
                    glyph = np.pad(
                        cv.resize(
                            glyph,
                            (width - 2 * pad, height),
                            interpolation=cv.INTER_AREA,
                        ),
                        ((0, 0), (pad, pad)),
                    )
                kernel = 5 if slim and typeface == "Barlow" else 3
                glyph = cv.erode(glyph, np.ones((kernel, kernel), np.uint8))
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


def vehicle(x, y, two, p, rng):
    """Local coordinates follow the mount. All surfaces are procedural."""
    dark = p["lighting"] == "night"
    grain = texture(rng, H, W, 12)
    wash = texture(rng, H, W, 55)
    style = p["style"]
    paint = np.array(p["surround"], dtype="f") / 85

    def band(t, width):
        return np.exp(-np.square(t / width))

    def rgb(intensity):
        return intensity[..., None]

    if two:
        # Curved mudguard, inset taillight and outboard suspension.
        u = np.abs(x + 0.06 * y)
        radius = u + 0.17 * y**2
        panel = (
            18
            + 11 * wash
            + 5 * grain
            + 78 * band(radius - 0.62, 0.032)
            + 24 * band(radius - 0.52, 0.05)
        )
        side = 22 + 28 * wash + 9 * grain
        coil = (u > 0.60) & (u < 0.78) & (y > -0.34)
        side += (
            coil
            * (35 + 120 * band(np.sin(27 * y + 6 * u), 0.43))
            * band(u - 0.69, 0.08)
        )
        if style in (1, 3):
            side = 14 + 19 * wash + 12 * grain + 79 * band(u - 0.81 + 0.22 * y, 0.055)
            panel *= 0.47
        if style == 2:
            side *= 0.3
            panel *= 0.34
        frame = rgb(np.where(radius < 0.67, panel, side)) * (0.5 + paint)
        ly = y + [0.79, 0.84, 0.94, 0.76][style]
        lens = (x / [0.41, 0.51, 0.26, 0.32][style]) ** 4 + (
            (ly + 0.25 * x * x) / 0.115
        ) ** 2
        glow = np.exp(-lens * 0.21)
        frame += rgb(glow) * [196, 4, 3] + rgb(lens < 1) * [104, 9, 5]
        frame += rgb(band(ly + 0.04 + 0.25 * x * x, 0.022) * band(x, 0.30)) * [
            245,
            132,
            74,
        ]
        frame += rgb(band(y + 0.58, 0.019) * band(x, 0.41)) * [164, 162, 147]
        frame += rgb(band(u - 0.53, 0.019) * band(y, 0.46)) * [97, 97, 94]
    else:
        # Grille slats, narrow chrome reflections and a painted bumper.
        v = y + [0.56, 0.85, 0.17, 1.08][style] * x * x
        z = v + 0.03 * wash
        rib = (z + 0.21) % [0.42, 0.66, 0.35, 0.49][style]
        bumper = 19 + 14 * wash + 5 * grain + 31 * band(z - 0.54, 0.11)
        slat = (
            10
            + 7 * grain
            + 48 * band(rib - 0.12, 0.045)
            + 143 * band(rib - 0.10, 0.013)
        )
        slat *= 0.81 + 0.21 * wash + 0.09 * grain
        if style == 1:
            slat += 129 * band(rib - 0.16, 0.037)
            slat *= 0.54 + 0.46 * (np.cos(x * 53) > 0.1)
        if style == 2:
            slat = (
                19
                + 9 * wash
                + 56 * band(np.sin(12 * z + 20 * x) * np.sin(12 * z - 20 * x), 0.23)
            )
            bumper += 87 * band(z - 0.23, 0.68)
        if style == 3:
            slat = 16 + 10 * grain + 101 * band(np.sin(39 * x + 0.4 * y), 0.24)
        grille = (v < -0.27) & (np.abs(x) < 1.38)
        frame = rgb(np.where(grille, slat, bumper)) * (0.73 + 0.56 * paint)
        frame += rgb(
            (
                148 * band(z + 0.29, 0.025)
                + 74 * band(z - 0.76, 0.028)
                + 128 * band(z - 1.44, 0.024)
            )
            * (0.72 + 0.34 * wash)
        ) * [1, 0.99, 0.97]
        frame *= rgb(np.where((z > 0.8) & (z < 1.38), 0.27, 1.0))
        frame += rgb(band(z - 1.44, 0.075) * band(x - 0.48, 0.035)) * [266, 268, 280]
    if not dark:
        # Diffuse daylight on paint, a reflected sky strip and cast shade.
        tone = np.array(
            [
                [0.77, 0.84, 0.95],
                [0.99, 0.98, 0.91],
                [0.55, 0.75, 0.90],
                [0.98, 0.53, 0.39],
            ]
        )[style]
        sky = band(y + 0.7 + 0.35 * x * x, 0.32)
        ambient = 116 + 26 * wash + 9 * grain + 40 * sky
        if two:
            road = rgb(148 + 30 * wash + 14 * grain + 43 * y) * [1, 0.99, 0.91]
            frame += rgb(ambient * (0.42 + 0.48 * band(radius - 0.54, 0.14))) * tone
            frame = np.where(rgb(u > 0.83 + 0.095 * y + 0.02 * wash), road, frame)
        else:
            frame += rgb(np.where(grille, 43 + 19 * wash + 23 * sky, ambient)) * tone
            frame += rgb(band(z - 0.63, 0.16)) * [26, 34, 40]
            frame = np.where(
                rgb(z > 1.83 + 0.05 * wash),
                rgb(99 + 29 * wash + 11 * grain) * [1, 0.99, 0.93],
                frame,
            )
        frame *= rgb(0.73 + 0.26 * np.clip(0.6 + x - 0.25 * y, 0, 1))
    if dark:
        frame *= 0.24 if two else 0.61
        if two:
            frame += rgb(glow) * [205, 7, 3] + rgb(band(x, 0.14) * band(ly, 0.07)) * [
                330,
                222,
                156,
            ]
    return frame


def scene(token, two, profile, seed, angle):
    rng = np.random.default_rng(seed)
    tag = profile.get("condition", profile["key"])
    night = profile["key"] == "night"
    cfg = profile.get("calibration")
    road = "surround" in profile
    face, ids, alpha, lines = faces(
        token,
        two,
        rng,
        road,
        profile.get("typeface", "Barlow"),
        profile.get("series_end"),
        slim=profile.get("letter_style") == "slim",
    )
    h, w = ids.shape
    pw, ph = (323, 213) if two else (376, 100)
    if road:
        ph = (184 if profile.get("vehicle") == "car" else 222) if two else 79
    scale = profile.get("scale", 1)
    pw, ph = pw * scale, ph * scale
    corners = np.float32([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * (pw / 2, ph / 2)
    if road:
        corners[:2, 0] += pw * profile["yaw"] * (0.55 if two else 0.14)
    corners[:, 1] *= 1 + corners[:, 0] / pw * profile["yaw"]
    a = np.deg2rad(angle + profile["roll"])
    corners = corners @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    corners += [
        W / 2 + profile["shift"],
        H / 2 + (11 if two else 6) + profile.get("vertical", 0),
    ]
    if "quad" in profile:
        corners = np.float32(profile["quad"])
    proj = cv.getPerspectiveTransform(
        np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]),
        corners.astype("f"),
    )

    def project(arr, mode=cv.INTER_LINEAR):
        return cv.warpPerspective(arr, proj, (W, H), flags=mode)

    # Measure visibility against the uncut projected glyphs, including out-of-frame ink.
    padded = np.array([[1.0, 0.0, 100.0], [0.0, 1.0, 100.0], [0.0, 0.0, 1.0]]) @ proj
    full = cv.warpPerspective(ids, padded, (W + 200, H + 200), flags=cv.INTER_NEAREST)
    totals = np.bincount(full.ravel(), minlength=len(token) + 1)
    # A second warp can round the same half-pixel differently at the frame edge.
    mask = full[100 : 100 + H, 100 : 100 + W].copy()
    if road:
        u, v = cv.perspectiveTransform(
            np.stack((X, Y), axis=2), np.linalg.inv(proj)
        ).transpose(2, 0, 1)
        u, v = u / w - 0.5, v / h - 0.5
        if "mount" in profile:
            # Body and plate sit on different planes. Do not extrapolate the plate
            # homography to the entire vehicle, especially near the frame edge.
            theta = np.deg2rad(profile["body_roll"] + 0.55 * angle)
            dx, dy = X - corners[:, 0].mean(), Y - corners[:, 1].mean()
            bx = (np.cos(theta) * dx + np.sin(theta) * dy) / pw
            by = (np.cos(theta) * dy - np.sin(theta) * dx) / ph
            if profile["mount"] == "recess":
                # A smooth trunk panel with a recessed plate and trim.
                z = by + 0.19 * bx**2
                grain = texture(rng, H, W, 48)
                well = np.clip((0.75 - np.abs(bx)) * 15, 0, 1) * np.clip(
                    (0.66 - np.abs(z)) * 13, 0, 1
                )
                paint = np.array(profile["surround"]) * 0.48 + 93
                frame = (0.87 - 0.58 * well + 0.1 * grain - 0.16 * z.clip(-1, 1))[
                    ..., None
                ] * paint
                frame += np.exp(-(((z + 0.7) / 0.033) ** 2))[..., None] * 103
                if cfg:
                    # Paint continues into the recess. Its lip casts a shadow.
                    frame += well[..., None] * paint * 0.33
                    frame += (
                        np.exp(-(((z + 0.79) / 0.09) ** 2))[..., None] * paint * 0.46
                    )
                    frame *= 1 - 0.38 * (z > 0.91)[..., None]
                    # Reflections from the trunk lip and lamps above the mount.
                    frame *= (1 - 0.32 * np.exp(-(((z + 0.55) / 0.19) ** 2)))[..., None]
                    frame += np.exp(-(((z - 0.84) / 0.048) ** 2))[..., None] * 66
                    if night:
                        lamps = np.exp(
                            -(((np.abs(bx) - 0.32) / 0.13) ** 2)
                            - ((by + 0.61) / 0.085) ** 2
                        )
                        frame += lamps[..., None] * 980
                if night:
                    frame *= 0.24
            else:
                frame = vehicle(bx, by, profile["mount"] == "tail", profile, rng)
            if cfg and profile["mount"] == "tail":
                # Wheel below the mudguard and paired spring highlights.
                lateral = np.abs(bx + 0.055 * by)
                tire = (by > 0.55) & (lateral < 0.20 + 0.035 * by)
                grooves = 8 * np.cos(83 * lateral + 2 * np.sin(17 * by))
                frame[tire] = (19 + grooves[tire, None]) * (0.38 if night else 1.0)
                shock = np.exp(
                    -(((lateral - 0.65 + 0.045 * by) / 0.052) ** 2)
                ) * np.clip((by + 0.38) * 3, 0, 1)
                frame += (
                    shock[..., None]
                    * (48 + 36 * np.cos(47 * by + 7 * bx))[..., None]
                    * (0.3 if night else 1.0)
                )
            if not night:
                frame *= profile["shade"]
        else:
            frame = vehicle(u, v, two, profile, rng)
    else:
        bg = 21 + 16 * texture(rng, H, W, 63) + 5 * texture(rng, H, W, 8)
        frame = bg[..., None] * np.array([0.74, 0.97, 1.03])
        lamp_y = (10 if two else 48) + rng.integers(-12, 6)
        lamp_x = 195 + rng.integers(-57, 57)
        strength = rng.uniform(0.4, 1.2) if two else 0.13
        frame += strength * blob(lamp_x, lamp_y, 97, 19)[..., None] * [208, 30, 24]
        frame += strength * blob(lamp_x, lamp_y - 2, 71, 5)[..., None] * [155, 95, 86]
        frame += blob(66, 107, 9, 148)[..., None] * [39, 68, 66]
        frame += blob(354, 170, 5, 93)[..., None] * [59, 74, 62]
    # Switch only the surround after consuming the same procedural RNG stream.
    if profile.get("arm") == "context":
        from .context import backdrop

        frame = backdrop(profile)
    mat = project(alpha) / 255.0
    back = cv.dilate(mat, np.ones((5, 5) if "quad" in profile else (13, 13), np.uint8))
    frame = np.where(back[..., None] > 0, frame * 0.34, frame)
    light = 1.02 - 0.21 * ((X - 190) / 220) ** 2 - 0.08 * ((Y - 154) / 160) ** 2
    light += 0.052 * texture(rng, H, W, 39)
    light += (0.105 if tag in ("wet", "motion") else 0.036) * texture(rng, H, W, 7)
    if tag == "shadow":
        light *= 0.48 + 0.52 * np.clip((X - 0.55 * Y - 35) / 58, 0, 1)
    if night:
        light *= 1.24
    if tag == "edge":
        light *= 0.76
    if road:
        light *= 0.90 + 0.12 * texture(rng, H, W, 64)
        light *= 1 - 0.36 * np.exp(-(((v + 0.46) / 0.067) ** 2))
    if cfg:
        # Vary ink reflectance without changing instance geometry.
        face = face + cfg["ink"] * np.maximum(195 - face, 0)
        if night and profile["mount"] == "recess":
            light += 0.36 * np.exp(
                -(((np.abs(u) - 0.32) / 0.18) ** 2) - ((v + 0.52) / 0.35) ** 2
            )
    panel = project(face) * light
    if road:
        if night and not two:
            panel *= 0.62
        panel += np.maximum(texture(rng, H, W, 18) - 1, 0) * 22
        panel += np.exp(-(((u + 0.33 * v - 0.24) / 0.048) ** 2)) * 12
    if "mount" in profile:
        panel *= (
            (0.70 + 0.32 * profile["shade"])
            if not night
            else (1.21 if profile["mount"] != "tail" else 0.88)
        )
    tint = [1, 0.74, 0.28] if cfg and cfg["amber"] else profile["tint"]
    frame = frame * (1 - mat[..., None]) + (panel * mat)[..., None] * tint
    if tag == "wet":
        for _ in range(140):
            x, y = rng.integers(0, W), rng.integers(0, H)
            cv.line(
                frame, (int(x), int(y)), (int(x - 4), int(y + 11)), (180, 195, 204), 1
            )
        frame += blob(240, 118, 60, 69)[..., None] * 88
        frame = np.minimum(frame * 0.65 + (22 if road and night else 61), 233)
    if night and road:
        frame += cv.GaussianBlur(np.maximum(frame - 174, 0), (0, 0), 4) * 0.62
        if two and profile.get("vehicle") != "car":
            frame += blob(W / 2, 34, 70, 47)[..., None] * [75, 10, 4]
        frame *= np.array(
            [1.05, 0.96, 0.79] if profile["surround"][1] > 42 else [0.87, 0.96, 1.07]
        )
        if profile.get("night_mode") == "mono":
            frame = np.repeat(frame.mean(axis=2, keepdims=True), 3, axis=2)
        elif profile.get("night_mode") == "warm":
            frame *= np.array([1.17, 0.94, 0.74])
        elif profile.get("night_mode") == "cool":
            frame *= np.array([0.81, 0.96, 1.03])
    elif tag == "night":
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
        frame = frame * 0.94 + (3 if road else 19)
    if tag == "edge":
        frame += 9
    if tag == "edge":
        obstruction = (
            X > (344 if two else 378) + 0.081 * (Y - 142) + texture(rng, H, W, 17) * 3
        )
        if road:
            last = np.where(mask == len(token))[1]
            obstruction = X > int(np.quantile(last, 0.73))
        if "obstruction" in profile:
            # Clip a slanted edge while preserving some support for each ordinal.
            side = profile["obstruction"]
            field = (
                Y + 0.09 * X
                if side == "bottom"
                else (-X if side == "left" else X) + 0.08 * Y
            )
            limit = max(
                np.quantile(field[mask == i], 0.67) for i in range(1, len(token) + 1)
            )
            obstruction = field > limit
        frame[obstruction] = (26 + texture(rng, H, W, 8)[obstruction, None] * 9) * [
            0.95,
            1.0,
            1.06,
        ]
        mask[obstruction] = 0
    if cfg:
        from .calibration import transfer

        frame = transfer(frame, cfg)
    frame = np.clip(frame, 0, 255).astype("f")
    k = profile["motion"]
    if k > 1:
        kernel = np.zeros((k, k), np.float32)
        cv.line(kernel, (0, k // 2 - 1), (k - 1, k // 2 + 1), 1, 1)
        frame = cv.filter2D(frame, -1, kernel / kernel.sum())
    frame = cv.GaussianBlur(frame, (0, 0), profile["sigma"])
    sw = profile["width"]
    small = cv.resize(frame, (sw, round(H * sw / W)), interpolation=cv.INTER_AREA)
    if road:
        small += 0.53 * (small - cv.GaussianBlur(small, (0, 0), 1.1))
    small += rng.normal(0, profile["noise"], small.shape[:2])[..., None]
    small = np.clip(small, 0, 255).astype("uint8")
    compressed = BytesIO()
    Image.fromarray(small).save(
        compressed, "JPEG", quality=profile["jpeg"], subsampling=2
    )
    crop = Image.open(BytesIO(compressed.getvalue())).resize(
        (W, H),
        Image.Resampling.BILINEAR
        if profile.get("resample") == "linear"
        else Image.Resampling.BICUBIC,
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
