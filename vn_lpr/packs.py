"""Trusted built-in atlas metadata and explicit local synthetic additions."""

from hashlib import sha256
from pathlib import Path
import re
import numpy as np
from .safety import read, relative, parse, decode, MAX_IMAGE

CATALOG = Path(__file__).with_name("scenes.json")


def pixel_data(path, row):
    file = relative(path.parent, row["file"])
    data = read(file, MAX_IMAGE)
    if sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("scene file hash mismatch")
    return np.asarray(decode(file, shape=(512, 384), raw=data).convert("RGB"))


def catalog(path=None):
    local = path is not None
    raw = read(path) if local else CATALOG.read_bytes()
    obj = parse(raw)
    if (
        obj["schema"] != "scene-pack-v1"
        or obj["authorized"] is not True
        or obj["synthetic"] is not True
        or obj["license"] not in ("MIT", "CC0-1.0")
        or not re.fullmatch("[a-z0-9-]{3,64}", obj["source"])
    ):
        raise ValueError(
            "require authorized synthetic MIT or CC0 pack with source slug"
        )
    rows = obj["scenes"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 104:
        raise ValueError("expected 1 to 104 scenes")
    ids = set()
    hashes = set()
    for r in rows:
        if (
            set(r)
            != {"id", "file", "sha256", "tile", "mount", "quad", "view", "composition"}
            or not re.fullmatch("[a-z0-9-]{1,36}", r["id"])
            or r["id"] in ids
            or not re.fullmatch("[a-z0-9-]{1,36}", r["composition"])
            or r["view"] not in ("low", "straight", "elevated", "oblique")
            or r["mount"] not in ("tail", "grille", "recess")
            or not re.fullmatch("[a-f0-9]{64}", r["sha256"])
            or not re.fullmatch("[a-zA-Z0-9_-]{1,64}[.]png", r["file"])
            or type(r["tile"]) is not int
            or not 0 <= r["tile"] < 8
        ):
            raise ValueError("invalid scene metadata")
        ids.add(r["id"])
        q = np.asarray(r["quad"])
        if (
            q.shape != (4, 2)
            or q.dtype.kind not in "iu"
            or (q < 0).any()
            or (q >= [512, 384]).any()
        ):
            raise ValueError("invalid mount coordinates")
        a = np.roll(q, -1, axis=0) - q
        b = np.roll(a, -1, axis=0)
        if np.any(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0] <= 100):
            raise ValueError("need convex clockwise mount")
        if local:
            if r["id"].startswith("vehicle-") or r["tile"] != 0:
                raise ValueError("use distinct local scene IDs and tile 0")
            key = sha256(pixel_data(path, r).tobytes()).hexdigest()
            if key in hashes:
                raise ValueError("duplicate local pixels")
            hashes.add(key)
            r.update(asset_sha256=key, source=obj["source"], license=obj["license"])
    return rows, sha256(raw).hexdigest()


BUILTIN, PACK_SHA = catalog()
