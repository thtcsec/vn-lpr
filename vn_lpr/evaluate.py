"""Local OCR scoring of independently authorized crops. No image or label export."""

from pathlib import Path
import json
import hashlib
from PIL import Image


def edits(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(previous[j] + 1, row[-1] + 1, previous[j - 1] + int(x != y)))
        previous = row
    return previous[-1]


def evaluate(manifest, predictions):
    """Check declared groups, file identities and full held-out prediction coverage."""
    info = json.loads(manifest.read_bytes())
    if (
        info["schema"] != "licensed-crops-v1"
        or info["authorized"] is not True
        or not all(
            isinstance(info[k], str) and info[k].strip()
            for k in ("license", "source", "version")
        )
    ):
        raise ValueError("authorization and provenance required")
    ids, files, owners, refs = set(), set(), {}, {}
    root = manifest.resolve().parent
    for item in info["items"]:
        sid, group, part = item["id"], item["group"], item["partition"]
        if not all(isinstance(x, str) and x.strip() for x in (sid, group)):
            raise ValueError("invalid id or group")
        if sid in ids or part not in ("train", "validation", "test"):
            raise ValueError("duplicate id or invalid partition")
        ids.add(sid)
        if owners.setdefault(group, part) != part:
            raise ValueError("group leakage")
        path = Path(item["image"])
        if path.is_absolute() or path.drive or path.root or ".." in path.parts:
            raise ValueError("expected relative crop path")
        path = (root / path).resolve()
        if not path.is_relative_to(root):
            raise ValueError("image outside dataset root")
        with Image.open(path) as im:
            if im.width * im.height > 4_000_000 or im.format not in ("JPEG", "PNG"):
                raise ValueError("expected small PNG/JPEG crop")
            pixels = im.convert("RGB")
            key = (im.size, hashlib.sha256(pixels.tobytes()).digest())
        if key in files:
            raise ValueError("duplicate decoded crop")
        files.add(key)
        if part == "test":
            ref = item["text"]
            if not isinstance(ref, str) or not 1 <= len(ref) <= 128:
                raise ValueError("invalid reference")
            refs[sid] = ref
    guesses = {}
    for row in json.loads(predictions.read_bytes()):
        sid, text = row["id"], row["text"]
        if sid in guesses or not isinstance(text, str) or len(text) > 128:
            raise ValueError("invalid prediction")
        guesses[sid] = text
    if not refs or guesses.keys() != refs.keys():
        raise ValueError("predictions must cover exactly the held-out set")
    errors = sum(edits(ref, guesses[sid]) for sid, ref in refs.items())
    chars = sum(map(len, refs.values()))
    correct = sum(guesses[sid] == ref for sid, ref in refs.items())
    return dict(
        samples=len(refs),
        characters=chars,
        edits=errors,
        exact_match=correct / len(refs),
        cer=errors / chars,
    )
