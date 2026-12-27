"""Native schedule. One scene asset is one unmodified cell of an atlas."""

from collections import Counter
from hashlib import sha256
import numpy as np
from .context import atlas, MOUNTS, SHEETS
from .formats import design

# Local coordinates in each 512 x 384 cell. Long cars precede short cars on new sheets.
CORNERS = MOUNTS + [
    [(206, 210), (329, 187), (350, 291), (225, 315)],
    [(174, 184), (292, 169), (274, 295), (149, 298)],
    [(139, 166), (254, 154), (248, 279), (127, 280)],
    [(186, 185), (324, 184), (327, 299), (184, 301)],
    [(238, 220), (435, 212), (431, 260), (234, 281)],
    [(155, 214), (364, 214), (364, 265), (155, 265)],
    [(234, 202), (357, 182), (364, 254), (242, 287)],
    [(190, 179), (330, 179), (330, 254), (190, 254)],
    [(220, 145), (338, 142), (342, 244), (221, 246)],
    [(191, 239), (320, 239), (317, 345), (191, 345)],
    [(160, 165), (273, 159), (265, 262), (151, 261)],
    [(147, 160), (252, 159), (240, 259), (133, 254)],
    [(170, 212), (421, 180), (415, 236), (170, 289)],
    [(141, 224), (383, 224), (378, 269), (144, 269)],
    [(265, 169), (384, 166), (391, 222), (273, 235)],
    [(249, 151), (371, 149), (373, 209), (251, 221)],
]
VIEWS = (
    "straight oblique elevated oblique straight straight oblique straight "
    "elevated low oblique straight oblique straight oblique straight "
    "low elevated low oblique oblique elevated oblique oblique"
).split()
KINDS = (
    "twin-shock commuter scooter moped grille hatch grille tailgate "
    "maxi cargo vintage commuter pickup sedan hatch van "
    "tourer retro sport moped compact crossover suv truck"
).split()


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


def register(p, index):
    sheet = list(SHEETS)[index // 8]
    tile = index % 8
    x0, y0 = tile % 2 * 512, tile // 2 * 384
    pixels = atlas(sheet)[y0 : y0 + 384, x0 : x0 + 512]
    quad = np.float32(CORNERS[index])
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
    lineage = dict(
        scene=f"vehicle-{index:02}",
        asset_sha256=sha256(pixels.tobytes()).hexdigest(),
        sheet=sheet,
        sheet_sha256=SHEETS[sheet],
        tile=tile,
        view=VIEWS[index],
        composition=KINDS[index],
    )
    p.update(
        sheet=sheet,
        tile=tile,
        lineage=lineage,
        rect=[x, y, x + w, y + h],
        quad=((quad - [x, y]) * [392 / w, 272 / h]).round(3).tolist(),
    )


def integrity(manifest, near):
    records = manifest["records"]
    partitions = {}
    owners = {}
    scenes = set()
    views = Counter()
    compositions = Counter()
    for r in records:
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
