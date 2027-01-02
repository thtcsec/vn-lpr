from collections import Counter

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw

from vn_lpr import camera, sampling
from vn_lpr import study as s
from vn_lpr.formats import PLAN, describe, design
from vn_lpr.profiles import FONTS, TIERS

W, H = 392, 272


def observe(tile, quad, token, two, p, seed, mono):
    face, ids, alpha, lines = camera.faces(
        token,
        two,
        np.random.default_rng(seed),
        True,
        p["typeface"],
        len(token) - 5,
        slim=p.get("letter_style") == "slim",
    )
    h, w = ids.shape
    M = cv.getPerspectiveTransform(
        np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]), quad
    )
    # Retain the blank mount's own shading and local colour cast.
    blank = cv.warpPerspective(
        tile, M, (w, h), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP
    )
    field = cv.resize(cv.resize(blank, (7, 4), interpolation=cv.INTER_AREA), (w, h))
    level = np.clip(field.astype("f") * 0.75 + 53, 85, 255)
    painted = level * (face[..., None] / 220)
    scale = np.diag([2.0, 2.0, 1.0])
    canvas = cv.resize(tile, (1024, 768), interpolation=cv.INTER_CUBIC)

    def project(a):
        return cv.warpPerspective(a, scale @ M, (1024, 768))

    opacity = project(alpha)[..., None].astype("f") / 255
    scene = canvas * (1 - opacity) + project(painted) * opacity
    width = p["sensor_width"]
    height = width * 3 // 4
    scene = cv.resize(scene, (width, height), interpolation=cv.INTER_AREA)
    if p["smear"]:
        # Short shutter integration along the projected road axis.
        dx = np.clip((quad[1, 1] - quad[0, 1]) / (quad[1, 0] - quad[0, 0]), -0.55, 0.55)
        offsets = np.linspace(-1, 1, 5) * p["smear"]
        scene = (
            sum(
                cv.warpAffine(
                    scene,
                    np.float32([[1, 0, -d * dx], [0, 1, d]]),
                    (width, height),
                    borderMode=cv.BORDER_REPLICATE,
                )
                for d in offsets
            )
            / 5
        )
    if mono:
        scene = cv.cvtColor(scene, cv.COLOR_RGB2GRAY)
    else:
        scene = scene[:, :, ::-1]
    ok, data = cv.imencode(
        ".jpg",
        np.clip(scene, 0, 255).astype("uint8"),
        [cv.IMWRITE_JPEG_QUALITY, p["jpeg"]],
    )
    if not ok:
        raise ValueError("camera encoding failed")
    sensor = cv.imdecode(data, cv.IMREAD_COLOR)[:, :, ::-1]
    return sensor, M, ids, lines


def crop(observation, quad, p, W=W, H=H):
    sensor, M, ids, lines = observation
    factor = sensor.shape[1] / 512
    center = quad.mean(axis=0)
    span = max(np.ptp(quad[:, 0]), np.ptp(quad[:, 1]) * W / H)
    width = int(np.clip(span * p["zoom"], 126, 468))
    cw = round(width * factor)
    ch = round(cw * H / W)
    offset = np.array(p["shift"])
    x, y = np.clip(
        np.rint(center * factor + ([cw, ch] * (offset - 0.5))),
        [5, 5],
        [sensor.shape[1] - cw - 5, sensor.shape[0] - ch - 5],
    ).astype(int)
    if p["clipped"]:
        # Partial at the boundary, no painted occluder.
        edge = cv.perspectiveTransform(
            np.float32([[[u, v] for v, u in zip(*np.where(ids > 0))]]), M
        )[0]
        x = min(
            round((edge[:, 0].min() + 0.015 * span) * factor), sensor.shape[1] - cw - 5
        )
    x, y = int(x), int(y)
    region = sensor[y : y + ch, x : x + cw]
    output = Image.new("RGB", (W, H + 26), "#102531")
    output.paste(
        Image.fromarray(cv.resize(region, (W, H), interpolation=cv.INTER_LINEAR))
    )
    ImageDraw.Draw(output).text(
        (10, H + 2),
        "SYNTHETIC   /   FICTIONAL RESEARCH SAMPLE",
        font=camera.font(16 if W==392 else 13),
        fill="#c1f6e6",
    )
    a, b = W / cw, H / ch
    transform = np.array(
        [
            [factor * a, 0, (factor * 0.5 - x) * a - 0.5],
            [0, factor * b, (factor * 0.5 - y) * b - 0.5],
            [0, 0, 1.0],
        ]
    )
    pad = 256
    full = cv.warpPerspective(
        ids,
        np.array([[1, 0, pad], [0, 1, pad], [0, 0, 1]]) @ transform @ M,
        (W + 2 * pad, H + 2 * pad),
        flags=cv.INTER_NEAREST,
    )
    mask = full[pad : pad + H, pad : pad + W]
    corners = cv.perspectiveTransform(quad[None], transform)[0].round(2).tolist()
    p.update(
        sensor=[sensor.shape[1], sensor.shape[0]],
        crop_xywh=[x, y, cw, ch],
        source_quad=quad.tolist(),
        quad=corners,
        width=cw,
    )
    return output, mask, np.bincount(full.ravel()), lines, corners


SHEETS = [
    ("source0.png", "4aa84e35859a625f80d469cddfc8adf225092ce0cb5990ef9f3a593aaa5597db"),
    ("source1.png", "2327167529ebf8f003409f938675615d8d388bf8048f8247a86f7b2616aeb843"),
    ("source2.png", "fc120fff4c24b9a8e4bfddc3991b3daf4d093e810b85d26ea812783df2a89502"),
]

QUADS = [
    [[247, 262], [299, 262], [299, 309], [247, 309]],
    [[322, 249], [382, 249], [385, 304], [327, 304]],
    [[246, 240], [295, 240], [295, 287], [246, 287]],
    [[331, 227], [400, 225], [408, 283], [341, 286]],
    [[216, 261], [334, 262], [334, 292], [216, 291]],
    [[251, 205], [353, 205], [353, 241], [251, 241]],
    [[210, 247], [348, 247], [348, 280], [210, 280]],
    [[257, 267], [320, 267], [319, 318], [256, 318]],
    [[249, 239], [290, 239], [290, 277], [249, 277]],
    [[319, 260], [363, 259], [369, 302], [325, 303]],
    [[232, 238], [271, 239], [270, 275], [232, 274]],
    [[191, 217], [236, 220], [229, 260], [184, 257]],
    [[209, 273], [325, 273], [325, 301], [209, 301]],
    [[295, 218], [371, 215], [374, 248], [298, 253]],
    [[233, 301], [331, 301], [331, 326], [233, 326]],
    [[297, 237], [345, 236], [346, 278], [297, 279]],
    [[259, 230], [298, 230], [298, 264], [259, 264]],
    [[307, 256], [348, 256], [353, 294], [311, 295]],
    [[243, 241], [287, 241], [287, 281], [243, 281]],
    [[298, 225], [347, 227], [346, 271], [298, 268]],
    [[230, 216], [320, 216], [320, 242], [230, 242]],
    [[274, 185], [350, 185], [350, 213], [274, 213]],
    [[237, 239], [346, 239], [346, 264], [237, 264]],
    [[279, 200], [328, 199], [328, 238], [279, 239]],
]
SLOTS = [0, 1, 2, 3, 4, 6, 4, 7] + [0, 1, 2, 3, 4, 5, 6, 7] + [0, 1, 2, 3, 4, 6, 4, 7]
CATEGORIES = [
    "scooter",
    "scooter",
    "motorcycle",
    "motorcycle",
    "car",
    "car",
    "van",
    "truck",
] * 3
CATEGORIES[14:16] = ["truck", "van"]
ASPECTS = (
    ["rear"] * 4
    + ["front", "rear", "rear", "front"]
    + (["rear"] * 4 + ["front", "rear", "front", "rear"]) * 2
)
VIEWS = ["elevated", "roadside"] * 12
LIGHTS = ["day-dry", "day-wet", "night-dry", "night-mono-wet"]
MODES = [LIGHTS[(i // 8 + i % 8 // 2) % 4] for i in range(24)]


def tiers(seed):
    # Two of each tier per source. Score joint coverage before sampling optics.
    rng = np.random.default_rng([seed, 40])

    def penalty(values):
        return sum(
            sum(v * v for v in Counter(zip(axis, values)).values())
            for axis in (CATEGORIES, MODES, SLOTS, [PLAN[k][1] for k in SLOTS])
        )

    def candidate():
        return [int(v) for _ in SHEETS for half in range(2) for v in rng.permutation(4)]

    # Each six-sample category can cover all four tiers, each small one three.
    # Include a feasible permuted design even if random search misses it.
    base = [0, 1, 2, 3, 0, 1, 2, 3, 2, 3, 0, 1, 2, 3, 0, 1, 1, 2, 3, 0, 0, 1, 3, 2]
    # Source 1 has the opposite order for truck and van.
    perm = rng.permutation(4)
    best = [int(perm[t]) for t in base]
    for _ in range(512):
        values = candidate()
        if len(set(zip(CATEGORIES, values))) == 18 and penalty(values) < penalty(best):
            best = values
    return best


def atlas(name, checksum):
    raw = s.read(camera.ROOT / "assets" / "traffic" / name, 8 * 1024**2)
    if s.digest(raw) != checksum:
        raise ValueError("traffic asset hash mismatch")
    sheet = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)[:, :, ::-1]
    if sheet.shape != (1536, 1024, 3):
        raise ValueError("invalid atlas")
    return sheet


def frames(seed):
    fonts = np.random.default_rng([seed, 41]).permutation(FONTS * 8)
    levels = tiers(seed)
    for block, (name, checksum) in enumerate(SHEETS):
        sheet = atlas(name, checksum)
        rows = design(seed | (block << 64))
        for k in range(8):
            i = block * 8 + k
            slot = SLOTS[i]
            token, layout, angle = (
                design(seed | ((block + 3) << 64))[slot] if k == 6 else rows[slot]
            )
            parent = s.digest(s.encode(["traffic-v2", seed, i, token]))[:12]
            frame_seed = int(parent[:8], 16)
            key = MODES[i].split("-")[0]
            sid = "syn-" + parent + "-" + key
            tier = levels[i]
            rng = np.random.default_rng([seed, i, 42])
            x, y = k % 2 * 512, k // 2 * 384
            tile = sheet[y : y + 384, x : x + 512]
            quad = np.float32(QUADS[i])
            p = dict(
                key=key,
                vehicle=PLAN[slot][0],
                mount="tail"
                if slot < 4
                else "grille"
                if layout == "single"
                else "recess",
                lighting=key,
                typeface=str(fonts[i]),
                format=describe(slot, token, parent),
                series_end=len(token) - 5,
                suffix_length=5,
                difficulty=TIERS[tier],
                jpeg=int(rng.integers(47 - 5 * tier, 91 - 5 * tier)),
                sensor_width=4 * int(rng.integers(87 - 6 * tier, 129 - 6 * tier)),
                smear=round(float(rng.uniform(0.18 * tier, 1.03 + 0.32 * tier)), 3),
                zoom=float(rng.uniform(1.65, 2.95)),
                shift=rng.uniform(-0.11, 0.11, 2).tolist(),
                clipped=bool(rng.random() < [0.02, 0.09, 0.19, 0.35][tier]),
                mode=MODES[i],
                category=CATEGORIES[i],
                aspect=ASPECTS[i],
                lineage=dict(
                    sheet=name,
                    sheet_sha256=checksum,
                    tile=k,
                    scene=f"traffic02-{i:02}",
                    asset_sha256=s.digest(tile.tobytes()),
                    view=VIEWS[i],
                    composition=CATEGORIES[i],
                ),
            )
            obs = observe(
                tile, quad, token, layout == "double", p, frame_seed, "mono" in MODES[i]
            )
            out = crop(obs, quad, p)
            yield (sid, parent, layout, 0, p, frame_seed, token, None), out


def payload(seed, progress):
    cfg = dict(
        recipe="native-v2",
        backend="traffic-v2",
        seed=seed,
        families=1,
        count=24,
        local_pack=None,
        sampling=sampling.options({"mount": [12, 8, 4]}),
        font_hashes={"Barlow": s.FONT_SHA, **s.ALTERNATIVES},
    )
    manifest = dict(
        schema="vn-lpr-v1",
        synthetic=True,
        recipe=cfg,
        font_sha256=s.FONT_SHA,
        classes=list(s.CLASSES + "ABCDEFGHLMNPSTUV"),
        records=[],
        runtime=s.runtime(),
    )
    yield from s._annotate(manifest, frames(seed), progress)


def check_sources(manifest):
    owners = {}
    for i, r in enumerate(manifest["records"]):
        line = r["lineage"]
        name, sha = SHEETS[i // 8]
        if (line["sheet"], line["sheet_sha256"], line["tile"], line["scene"]) != (
            name,
            sha,
            i % 8,
            f"traffic02-{i:02}",
        ) or owners.setdefault(sha, r["partition"]) != r["partition"]:
            raise ValueError("invalid traffic source or atlas leak")
        if i % 8 == 0:
            sheet = atlas(name, sha)
        x, y = (i % 2) * 512, (i % 8 // 2) * 384
        p = r["settings"]
        if line["asset_sha256"] != s.digest(
            sheet[y : y + 384, x : x + 512].tobytes()
        ) or (p["category"], p["mode"], p["aspect"], r["layout"], r["profile"]) != (
            CATEGORIES[i],
            MODES[i],
            ASPECTS[i],
            PLAN[SLOTS[i]][1],
            MODES[i].split("-")[0],
        ):
            raise ValueError("traffic asset or scene mismatch")
