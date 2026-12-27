"""Assign complete linked components before exposing dataset splits."""

from collections import Counter
from .camera import np


def thumbnail(photo):
    return np.asarray(photo.crop((0, 0, photo.width, photo.height-26)).convert("L").resize((32, 22)), dtype="f")


def candidates(thumbnails, indexed=True):
    """A global mean difference lower-bounds mean absolute error."""
    buckets = {}
    for i, t in enumerate(thumbnails):
        if not indexed:
            yield range(i)
            continue
        key = int(np.mean(t, dtype=np.float64) // 5)
        yield sorted(j for k in (key - 1, key, key + 1) for j in buckets.get(k, ()))
        buckets.setdefault(key, []).append(i)


def dimensions(r):
    p = r["settings"]
    return {
        "layout": r["layout"],
        "vehicle": p["vehicle"],
        "lighting": r["profile"],
        "difficulty": p["difficulty"],
        "font": p["typeface"],
        "view": r["lineage"]["view"],
        "mount": p["mount"],
    }


def stratify(records, root):
    vectors = {}
    for r in records:
        v = vectors.setdefault(root(r["parent"]), Counter())
        v.update(dimensions(r).items())
        v["size"] += 1
    total = sum(vectors.values(), Counter())
    shares = {"train": 0.75, "validation": 0.125, "test": 0.125}
    bins = {s: Counter() for s in shares}
    order = sorted(vectors, key=lambda g: (-vectors[g]["size"], g))
    mapping = {}
    for i, g in enumerate(order):
        v = vectors[g]
        empty = [s for s in bins if not bins[s]]

        def cost(s):
            # Increment in weighted squared deviation from marginal targets.
            return sum(
                (8 if k == "size" else 1)
                * n
                * (2 * (bins[s][k] - shares[s] * total[k]) + n)
                / total[k]
                for k, n in v.items()
            )

        part = min(empty if len(order) - i == len(empty) else bins, key=cost)
        bins[part].update(v)
        mapping[g] = part

    # Equal-sized exchanges preserve split sizes. Prefer covering every
    # supported mount over a small marginal improvement on other fields.
    def penalty(part, vector):
        score = 0
        for k, n in total.items():
            if k == "size":
                continue
            score += (vector[k] - shares[part] * n) ** 2 / n
            if k[0] == "mount" and vector[k] == 0:
                score += len(records)
        return score

    # Bounded local search, including the training partition as a donor.
    for _ in range(4):
        old = {p: penalty(p, v) for p, v in bins.items()}
        best = None
        for i, a in enumerate(order):
            for b in order[:i]:
                left, right = mapping[a], mapping[b]
                if left == right or vectors[a]["size"] != vectors[b]["size"]:
                    continue
                new_left = bins[left] - vectors[a] + vectors[b]
                new_right = bins[right] - vectors[b] + vectors[a]
                delta = (
                    penalty(left, new_left)
                    + penalty(right, new_right)
                    - old[left]
                    - old[right]
                )
                if delta < -1e-8 and (best is None or delta < best[0]):
                    best = delta, a, b, new_left, new_right
        if best is None:
            break
        _, a, b, new_left, new_right = best
        bins[mapping[a]], bins[mapping[b]] = new_left, new_right
        mapping[a], mapping[b] = mapping[b], mapping[a]
    for r in records:
        g = root(r["parent"])
        r.update(group=g, partition=mapping[g])


def assign(records, tokens, thumbnails, *, modern=False, by_source=False):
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

    neighbors = candidates(thumbnails, modern)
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
            keys = ("scene", "asset_sha256")
            for key in keys + (("sheet_sha256",) if by_source else ()):
                ref = (key, rec["lineage"][key])
                join(p, scenes.setdefault(ref, p))
        for j in next(neighbors):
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
    if modern:
        stratify(records, root)
        return links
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
