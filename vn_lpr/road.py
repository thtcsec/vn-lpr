"""Offline traffic-v3 planner. Atlas ids, not filenames, cross the CLI boundary."""

from collections import Counter
from functools import lru_cache
import numpy as np
from . import study as s, traffic as t, sampling
from .formats import PLAN, design, describe
from .profiles import TIERS, FONTS

VEHICLES = ("scooter", "motorcycle", "car", "van", "truck")
SIZES = {"392x298": (392, 298), "343x264": (343, 264), "294x230": (294, 230)}


def options(sources, weights, size):
    if not all(isinstance(x, str) and len(x) <= 32 for x in (sources, weights, size)):
        raise ValueError("invalid traffic profile")
    ids = list(range(8)) if sources == "all" else [int(k) for k in sources.split(",")]
    ratios = [int(k) for k in weights.split(",")]
    if (
        not ids
        or sorted(set(ids)) != ids
        or min(ids) < 0
        or max(ids) > 7
        or size not in SIZES
    ):
        raise ValueError(
            "use all or ascending source ids 0..7 and supported resolution"
        )
    if len(ratios) != 5 or not any(ratios) or not all(0 <= n <= 100 for n in ratios):
        raise ValueError("provide five 0..100 weights, at least one positive")
    return dict(sources=sources, weights=weights, size=size), ids, ratios


def schedule(seed, count, config):
    _, ids, ratios = options(**config)
    pools = [
        [i for i, c in enumerate(CATS) if c == cat and i // 8 in ids]
        for cat in VEHICLES
    ]

    def rng(k):
        return np.random.default_rng([seed, k])

    pick = sampling.slots(ratios, rng(31))
    repeats = Counter()
    strata = Counter()
    used = Counter()
    random = rng(32)
    fonts = sampling.slots([1] * 3, rng(33))
    for j in range(count):
        cat = next(pick)
        i = min(pools[cat], key=lambda i: (repeats[i], used[i // 8], random.random()))
        repeats[i] += 1
        used[i // 8] += 1
        axes = (
            ("vehicle", cat),
            ("layout", PLAN[TYPES[i]][1]),
            ("mode", MODES[i]),
            ("source", i // 8),
            ("view", VIEWS[i]),
        )
        tier = min(
            range(4),
            key=lambda k: (strata[k], sum(strata[a, k] for a in axes), random.random()),
        )
        strata[tier] += 1
        for a in axes:
            strata[a, tier] += 1
        yield i, tier, FONTS[next(fonts)]


def tile(sheet, i):
    x, y = i % 2 * 512, i % 8 // 2 * 384
    return sheet[y : y + 384, x : x + 512]


@lru_cache(maxsize=8)
def load(name, checksum):
    return t.atlas(name, checksum)


def render(args):
    i, token, layout, p, seed, size = args
    pixels = tile(load(*SHEETS[i // 8]), i)
    quad = np.float32(QUADS[i])
    obs = t.observe(
        pixels, quad, token, layout == "double", p, seed, "mono" in MODES[i]
    )
    result = t.crop(obs, quad, p, size[0], size[1] - 26)
    p["lineage"]["asset_sha256"] = s.digest(pixels.tobytes())
    return result, p


def jobs(seed, count, config, typography=None):
    letters = sampling.Lettering(seed, typography, [1] * 3) if typography else None
    for j, (i, tier, font) in enumerate(schedule(seed, count, config)):
        slot = TYPES[i]
        token, layout, _ = design(seed | ((j + 1) << 64))[slot]
        parent = s.digest(s.encode(["traffic-v3", seed, j, i, token]))[:12]
        key = MODES[i].split("-")[0]
        sid = f"syn-{parent}-{key}"
        frame_seed = int(parent[:8], 16)
        rng = np.random.default_rng([seed, j, 43])
        name, checksum = SHEETS[i // 8]
        p = dict(
            key=key,
            vehicle=PLAN[slot][0],
            mount="tail" if slot < 4 else "grille" if layout == "single" else "recess",
            lighting=key,
            typeface=font,
            format=describe(slot, token, parent),
            series_end=len(token) - 5,
            suffix_length=5,
            difficulty=TIERS[tier],
            jpeg=int(rng.integers(46 - tier * 4, 91 - tier * 4)),
            sensor_width=4 * int(rng.integers(88 - 5 * tier, 129 - 5 * tier)),
            smear=round(float(rng.uniform(0.16 * tier, 1.1 + 0.29 * tier)), 3),
            zoom=float(rng.uniform(1.65, 2.98)),
            shift=rng.uniform(-0.11, 0.11, 2).tolist(),
            clipped=bool(rng.random() < [0.01, 0.07, 0.17, 0.31][tier]),
            mode=MODES[i],
            category=CATS[i],
            aspect=ASPECTS[i],
            weather=MODES[i].split("-")[-1],
            lineage=dict(
                sheet=name,
                sheet_sha256=checksum,
                tile=i % 8,
                scene=f"road-{i:02}",
                view=VIEWS[i],
                composition=CATS[i],
            ),
        )
        if letters and layout == "single" and CATS[i] == "car":
            p["typeface"], p["letter_style"] = letters.choose(tier, key, i)
        yield (
            sid,
            parent,
            layout,
            0,
            p,
            frame_seed,
            token,
            (i, token, layout, p, frame_seed, SIZES[config["size"]]),
        )


def frames(seed, count, config, workers, typography):
    for job, (result, p) in s._ordered(
        jobs(seed, count, config, typography), workers, render
    ):
        yield (*job[:4], p, *job[5:]), result


def payload(seed, count, config, workers, progress, typography=None):
    _, ids, weights = options(**config)
    cfg = dict(
        recipe="native-v2",
        backend="traffic-v3",
        seed=seed,
        families=1,
        count=count,
        road=config,
        local_pack=None,
        sampling=sampling.options(None),
        font_hashes={"Barlow": s.FONT_SHA, **s.ALTERNATIVES},
    )
    if typography:
        cfg["typography"] = typography
    manifest = dict(
        schema="vn-lpr-v1",
        synthetic=True,
        recipe=cfg,
        font_sha256=s.FONT_SHA,
        classes=list(s.CLASSES + "ABCDEFGHLMNPSTUV"),
        records=[],
        runtime=s.runtime(),
    )
    try:
        yield from s._annotate(
            manifest, frames(seed, count, config, workers, typography), progress
        )
    finally:
        load.cache_clear()


def check(manifest):
    cfg = manifest["recipe"]
    owners = {}
    hashes = {}
    for b in options(**cfg["road"])[1]:
        sheet = t.atlas(*SHEETS[b])
        for i in range(b * 8, b * 8 + 8):
            hashes[i] = s.digest(tile(sheet, i).tobytes())
    for r, job in zip(
        manifest["records"],
        jobs(cfg["seed"], cfg["count"], cfg["road"], cfg.get("typography")),
        strict=True,
    ):
        p = job[4]
        line = p.pop("lineage")
        line["asset_sha256"] = hashes[job[-1][0]]
        if (
            line != r["lineage"]
            or r["id"] != job[0]
            or r["layout"] != job[2]
            or r["seed"] != job[5]
            or any(r["settings"].get(k) != v for k, v in p.items())
            or owners.setdefault(line["sheet_sha256"], r["partition"]) != r["partition"]
        ):
            raise ValueError("traffic planning or source mismatch")


SHEETS = t.SHEETS + [
    ("source3.png", "49673ddacc36cf257c73002ee5bbfd0011c95e317d279037ab7d17e8be8b6e80"),
    ("source4.png", "5f9b91623339b801e6a03f03f04b0e5fda2fbf484073e1eb7f51611345be87f0"),
    ("source5.png", "89a588287e83937e0702640985d219ec60a09c12304f48e3e06a7e0d8a025d4d"),
    ("source6.png", "8a96254d9fc4f4b9335e9df6cfbd397dad00754226c2f8c07d33c171e16bad7a"),
    ("source7.png", "5599960c8e48fe683c04f3e5e9c52d3a7668eeef173e880f8841169c2985a8ca"),
]
QUADS = t.QUADS + [
    [[274, 213], [354, 205], [362, 273], [281, 281]],
    [[290, 195], [373, 194], [382, 264], [299, 266]],
    [[301, 179], [386, 172], [394, 247], [308, 253]],
    [[316, 167], [397, 163], [410, 242], [327, 247]],
    [[218, 194], [377, 181], [378, 222], [218, 234]],
    [[307, 152], [390, 151], [393, 210], [308, 211]],
    [[187, 192], [397, 178], [398, 223], [188, 237]],
    [[261, 229], [340, 229], [340, 286], [261, 287]],
    [[233, 217], [329, 203], [338, 273], [242, 286]],
    [[276, 173], [367, 171], [371, 240], [279, 242]],
    [[263, 174], [369, 163], [375, 228], [270, 240]],
    [[304, 130], [396, 128], [404, 202], [311, 204]],
    [[222, 179], [376, 161], [378, 207], [224, 224]],
    [[364, 119], [472, 120], [476, 189], [366, 189]],
    [[168, 191], [320, 177], [321, 219], [169, 234]],
    [[271, 191], [341, 190], [342, 234], [272, 235]],
    [[170, 249], [258, 259], [251, 317], [164, 307]],
    [[155, 209], [234, 210], [226, 270], [147, 268]],
    [[158, 211], [243, 226], [230, 295], [146, 280]],
    [[156, 168], [231, 170], [222, 234], [146, 231]],
    [[171, 164], [316, 191], [310, 226], [167, 201]],
    [[172, 120], [261, 123], [258, 182], [169, 179]],
    [[150, 187], [325, 206], [322, 245], [149, 226]],
    [[177, 189], [245, 193], [241, 244], [174, 239]],
    [[248, 256], [287, 256], [286, 293], [246, 292]],
    [[219, 251], [259, 252], [257, 289], [217, 288]],
    [[230, 250], [272, 250], [271, 292], [230, 292]],
    [[204, 258], [242, 262], [234, 300], [196, 296]],
    [[206, 236], [331, 236], [331, 264], [206, 264]],
    [[248, 164], [300, 165], [298, 204], [246, 202]],
    [[197, 218], [305, 218], [305, 246], [197, 246]],
    [[216, 276], [275, 277], [275, 317], [216, 317]],
    [[223, 258], [268, 256], [273, 297], [229, 299]],
    [[219, 250], [263, 246], [269, 285], [224, 289]],
    [[255, 243], [293, 242], [299, 278], [260, 280]],
    [[244, 276], [284, 273], [290, 312], [250, 315]],
    [[199, 226], [299, 221], [299, 250], [199, 254]],
    [[227, 157], [290, 156], [292, 185], [228, 186]],
    [[211, 237], [329, 233], [329, 261], [211, 265]],
    [[265, 271], [316, 270], [317, 298], [265, 299]],
]
CATS = t.CATEGORIES + list(t.CATEGORIES[:8]) * 3 + t.CATEGORIES[8:16] + t.CATEGORIES[:8]
TYPES = t.SLOTS + list(range(8)) * 4 + [0, 1, 2, 3, 4, 6, 4, 7]
VIEWS = t.VIEWS + ["elevated", "roadside"] * 12 + ["roadside"] * 8 + ["elevated"] * 8
ASPECTS = (
    t.ASPECTS + ["rear"] * 24 + (["rear"] * 4 + ["front", "rear", "rear", "front"]) * 2
)
MODES = (
    t.MODES
    + ["day-dry"] * 8
    + ["night-wet"] * 8
    + ["night-mono-unknown"] * 8
    + [
        m
        for m in (
            "night-wet",
            "night-mono-dry",
            "night-wet",
            "day-mono-dry",
            "day-mono-dry",
            "night-wet",
            "night-mono-dry",
            "night-wet",
        )
        for _ in range(2)
    ]
)
