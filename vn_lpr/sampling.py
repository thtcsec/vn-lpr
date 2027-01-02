"""Native schedule. One scene asset is one unmodified cell of an atlas."""

from collections import Counter
from hashlib import sha256
import numpy as np
from .context import atlas, SHEETS
from .formats import design

from .packs import BUILTIN

CORNERS = [r["quad"] for r in BUILTIN]
VIEWS = [r["view"] for r in BUILTIN]
KINDS = [r["composition"] for r in BUILTIN]


def plan(seed, count):
    """Round-robin compatible mounts, reshuffle within each complete library cycle."""
    rng = np.random.default_rng(seed)
    result = []
    for block in range((count + 15) // 16):
        if block % 3 == 0:
            # Spread sheet origins across every cycle without changing physical layout.
            pools = [
                rng.permutation([0, 1, 2, 3, 8, 9, 10, 11, 16, 17, 18, 19]).tolist(),
                rng.permutation([4, 6, 12, 13, 20, 21]).tolist(),
                rng.permutation([5, 7, 14, 15, 22, 23]).tolist(),
            ]
        # The low 63 bits belong to the run. Adjacent run seeds must not
        # reuse each other's next eight transcripts.
        rows = design(seed | (block << 64))
        for slot in (0, 4, 1, 5, 2, 6, 3, 7):
            pool = 0 if slot < 4 else 1 if slot % 2 == 0 else 2
            result.append((rows[slot], slot, pools[pool].pop()))
    return result[: (count + 1) // 2]


def register(p, index, custom=None):
    sheet = "local" if custom else list(SHEETS)[index // 8]
    tile = (0 if p["mount"] == "tail" else 4) if custom else index % 8
    x0, y0 = tile % 2 * 512, tile // 2 * 384
    pixels = None if custom else atlas(sheet)[y0 : y0 + 384, x0 : x0 + 512]
    quad = np.float32(custom["quad"] if custom else CORNERS[index])
    # Frame around the registered mount. Leave context and exclude cell seams.
    w = int(
        np.clip(
            np.ptp(quad[:, 0]) * (1.45 if p["mount"] == "grille" else 2.05), 246, 496
        )
    )
    h = min(366, round(w * 272 / 392))
    x, y = (
        np.clip(np.rint(quad.mean(axis=0) - [w / 2, h / 2]), [8, 8], [504 - w, 376 - h])
        .astype(int)
        .tolist()
    )
    if np.any(quad < [x, y]) or np.any(quad >= [x + w, y + h]):
        raise ValueError("mount outside crop")
    lineage = (
        dict(
            scene=custom["id"],
            asset_sha256=custom["asset_sha256"],
            sheet="local",
            sheet_sha256=custom["sha256"],
            tile=0,
            view=custom["view"],
            composition=custom["composition"],
            source=custom["source"],
            license=custom["license"],
        )
        if custom
        else dict(
            scene=f"vehicle-{index:02}",
            asset_sha256=sha256(pixels.tobytes()).hexdigest(),
            sheet=sheet,
            sheet_sha256=SHEETS[sheet],
            tile=tile,
            view=VIEWS[index],
            composition=KINDS[index],
        )
    )
    p.update(
        sheet=sheet,
        tile=tile,
        lineage=lineage,
        rect=[x, y, x + w, y + h],
        quad=((quad - [x, y]) * [392 / w, 272 / h]).round(3).tolist(),
    )


def integrity(manifest, near):
    from .profiles import FONTS

    records = manifest["records"]
    partitions = {}
    owners = {}
    scenes = set()
    views = Counter()
    compositions = Counter()
    mode = manifest["recipe"].get("typography")
    styles = {}
    for r in records:
        settings = r["settings"]
        eligible = (
            mode
            and r["layout"] == "single"
            and settings.get("category", settings["vehicle"]) == "car"
        )
        if eligible:
            style = settings.get("letter_style")
            if (
                style not in ("standard", "slim")
                or mode not in ("balanced-v1", style + "-v1")
                or settings.get("typeface") not in FONTS
                or styles.setdefault(r["parent"], (style, settings["typeface"]))
                != (style, settings["typeface"])
            ):
                raise ValueError("invalid parent typography")
        elif "letter_style" in settings:
            raise ValueError("unexpected typography")
        group = r["partition"]
        partitions[r["id"]] = group
        line = r["lineage"]
        scenes.add(line["scene"])
        views[line["view"]] += 1
        compositions[line["composition"]] += 1
        spec = r["settings"]["format"]
        token = spec["slot"] + spec["series"] + spec["sequence"]
        for k, v in (
            ("parent", r["parent"]),
            ("scene", line["scene"]),
            ("asset", line["asset_sha256"]),
            ("text", token),
        ):
            if owners.setdefault((k, v), group) != group:
                raise ValueError(f"{k} split leak")
    if near != len(manifest["near_pairs"]) or any(
        partitions[a] != partitions[b] for a, b in manifest["near_pairs"]
    ):
        raise ValueError("candidate link mismatch or leak")
    return dict(
        scenes=len(scenes),
        views=views,
        compositions=compositions,
        parents=len({r["parent"] for r in records}),
        candidate_near_pairs=int(near),
        cross_split_candidates=0,
        lineage_leaks=0,
    )


MOUNTS = ("tail", "grille", "recess")
DEFAULT_PLAN = {
    "mount": [2, 1, 1],
    "difficulty": [1] * 4,
    "font": [1] * 3,
    "lighting": [1, 1],
}


def options(weights):
    if weights is None:
        weights = {}
    if not isinstance(weights, dict) or weights.keys() - DEFAULT_PLAN.keys():
        raise ValueError("unknown sampling dimension")
    result = DEFAULT_PLAN | weights
    for key, values in result.items():
        if (
            not isinstance(values, list)
            or len(values) != len(DEFAULT_PLAN[key])
            or not any(values)
            or any(type(x) is not int or not 0 <= x <= 100 for x in values)
        ):
            raise ValueError(f"invalid {key} weights")
    return result


TYPOGRAPHY = ("balanced-v1", "standard-v1", "slim-v1")


def typography_option(parser):
    parser.add_argument(
        "--typography",
        choices=(*TYPOGRAPHY, "original"),
        help="Single-line passenger cars: balanced-v1 (native default), standard-v1 or slim-v1 (paired study), original (v0.3.0)",
    )


class Lettering:
    """Assign one family and style per eligible parent, independent of render workers."""

    def __init__(self, seed, mode, weights):
        if mode not in TYPOGRAPHY:
            raise ValueError("unsupported typography")
        self.mode = mode
        self.weights = weights
        self.rng = np.random.default_rng([seed, 314])
        self.used = Counter()

    def choose(self, tier, light, scene):
        from .profiles import FONTS

        def pick(weights, strata):
            def score(i):
                return tuple(
                    weights[i] * (1 + self.used[key]) - sum(weights) * self.used[key, i]
                    for key in strata
                ) + (self.rng.random(),)

            i = max((i for i, w in enumerate(weights) if w), key=score)
            for key in strata:
                self.used[key] += 1
                self.used[key, i] += 1
            return i

        face = pick(
            self.weights, [("tier", tier), "all", ("light", light), ("scene", scene)]
        )
        style = pick(
            [1, 1],
            [
                ("joint", tier, face),
                ("style", tier),
                "styles",
                ("family", face),
                ("view", light),
            ],
        )
        return FONTS[face], ("standard", "slim")[
            style
        ] if self.mode == "balanced-v1" else self.mode.split("-")[0]


def slots(weights, rng):
    # Largest cumulative deficit first. Deterministic random ties.
    used = [0] * len(weights)
    order = rng.permutation(len(weights)).tolist()
    while True:
        pick = max(
            order, key=lambda j: weights[j] * (sum(used) + 1) - used[j] * sum(weights)
        )
        used[pick] += 1
        yield pick


def schedule(seed, count, weights=None, additions=()):
    from .profiles import FONTS

    weights = options(weights)

    def rng(key):
        return np.random.default_rng([seed, key])

    mounts = slots(weights["mount"], rng(1))
    faces = slots(weights["font"], rng(2))
    lights = slots(weights["lighting"], rng(3))
    tiers = [slots(weights["difficulty"], rng(10 + i)) for i in range(3)]
    pools = [[] for _ in MOUNTS]
    scenes = BUILTIN + list(additions)
    streams = [rng(20 + i) for i in range(3)]
    # Track per-mount transcript slots separately from geometry and tiers.
    indices = [[0, 1, 2, 3], [4, 6], [5, 7]]
    seen = [0] * 3
    blocks = {}
    jobs = []
    paired = weights["lighting"][0] == weights["lighting"][1]
    for i in range((count + 1) // 2 if paired else count):
        k = next(mounts)
        cycle, j = divmod(seen[k], len(indices[k]))
        if cycle not in blocks:
            blocks[cycle] = design(seed | (cycle << 64))
        slot = indices[k][j]
        seen[k] += 1
        if not pools[k]:
            compatible = [n for n, r in enumerate(scenes) if r["mount"] == MOUNTS[k]]
            pools[k] = streams[k].permutation(compatible).tolist()
        scene = pools[k].pop()
        first = next(lights)
        # Preserve a pair per parent when both lighting conditions are requested.
        pair = [first, 1 - first] if paired else [first]
        jobs.append(
            (blocks[cycle][slot], slot, scene, next(tiers[k]), FONTS[next(faces)], pair)
        )
    return jobs
