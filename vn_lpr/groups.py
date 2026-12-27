"""Assign complete linked components before exposing dataset splits."""

from collections import Counter
from .camera import np, W, H


def thumbnail(photo):
    return np.asarray(photo.crop((0, 0, W, H)).convert("L").resize((32, 22)), dtype="f")


def assign(records, tokens, thumbnails):
    roots = {}
    by_text = {}
    scenes = {}
    hashes = set()
    links = []

    def root(p):
        while roots[p] != p:
            roots[p] = roots[roots[p]]
            p = roots[p]
        return p

    def join(p, q):
        a, b = sorted((root(p), root(q)))
        roots[b] = a

    for i, (rec, token, thumb) in enumerate(
        zip(records, tokens, thumbnails, strict=True)
    ):
        sid, p = rec["id"], rec["parent"]
        value = rec["sha256"][f"images/{sid}.png"]
        if value in hashes:
            raise ValueError("duplicate image")
        hashes.add(value)
        roots.setdefault(p, p)
        join(p, by_text.setdefault(token, p))
        if "lineage" in rec:
            for key in ("scene", "asset_sha256"):
                ref = (key, rec["lineage"][key])
                join(p, scenes.setdefault(ref, p))
        for j in range(i):
            if np.abs(thumb - thumbnails[j]).mean() <= 5:
                join(p, records[j]["parent"])
                links.append([sid, records[j]["id"]])

    counts = Counter(root(p) for p in roots)
    if len(counts) < 3 and scenes:
        for rec in records:
            rec.update(group=root(rec["parent"]), partition="train")
        return links
    if len(counts) < 3:
        raise ValueError("need three independent groups")
    # Weight by number of parents. Reserve at least one component per split.
    order = sorted(counts, key=lambda g: (-counts[g], g))
    weights = {"train": 6, "validation": 1, "test": 1}
    used = Counter()
    mapping = {}
    for i, g in enumerate(order):
        empty = [s for s in weights if used[s] == 0]
        choices = empty if len(order) - i == len(empty) else weights
        choice = max(choices, key=lambda s: weights[s] * len(roots) - 8 * used[s])
        used[choice] += counts[g]
        mapping[g] = choice
    for rec in records:
        rec["group"] = root(rec["parent"])
        rec["partition"] = mapping[rec["group"]]
    return links
