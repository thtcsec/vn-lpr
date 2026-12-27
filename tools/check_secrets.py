"""Triage only findings that match public fixtures or packaged file digests."""

import hashlib
import json
from pathlib import Path
import sys


def fingerprint(value):
    # Match detect-secrets' report format. No authentication use.
    return hashlib.sha1(value.encode(), usedforsecurity=False).hexdigest()


assets = {
    fingerprint(hashlib.sha256(p.read_bytes()).hexdigest())
    for p in Path("vn_lpr/assets").iterdir()
    if p.suffix in (".ttf", ".png")
}
fixtures = {
    fingerprint(hashlib.sha256(p.read_bytes()).hexdigest())
    for p in Path("samples").glob("*/*")
    if p.is_file()
}
records = json.loads(Path("samples/manifest.json").read_bytes())["records"]
fixtures.update(
    fingerprint(r["parent"])
    for r in records
    if r["id"].startswith("syn-" + r["parent"] + "-") and len(r["parent"]) == 12
)


# Only the SHA-256 of a matching local traffic atlas in its owning module.
def traffic_pins(indices):
    return {
        fingerprint(
            hashlib.sha256(
                (Path("vn_lpr/assets/traffic") / f"source{i}.png").read_bytes()
            ).hexdigest()
        )
        for i in indices
    }


known = {
    "vn_lpr/traffic.py": traffic_pins(range(3)),
    "vn_lpr/road.py": traffic_pins(range(3, 8)),
    "samples/manifest.json": fixtures | assets,
    "vn_lpr/camera.py": assets,
    "vn_lpr/context.py": assets,
    "vn_lpr/scenes.json": assets,
}
unresolved = reviewed = 0
for name, hits in json.load(sys.stdin)["results"].items():
    for hit in hits:
        if hit["type"] == "Hex High Entropy String" and hit[
            "hashed_secret"
        ] in known.get(Path(name).as_posix(), set()):
            reviewed += 1
        else:
            print(name, hit["line_number"], hit["type"])
            unresolved += 1
print(f"{reviewed} matching public fingerprints, {unresolved} unresolved")
sys.exit(bool(unresolved))
