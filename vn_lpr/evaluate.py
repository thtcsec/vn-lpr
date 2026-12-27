"""Local OCR scoring of independently authorized crops. No image or label export."""

from pathlib import Path
import json
import hashlib
from PIL import Image
from collections import defaultdict


def crop_key(root, image):
    path = Path(image)
    if path.is_absolute() or path.drive or path.root or ".." in path.parts:
        raise ValueError("expected relative crop path")
    path = (root / path).resolve()
    if not path.is_relative_to(root):
        raise ValueError("image outside dataset root")
    with Image.open(path) as im:
        if im.width * im.height > 4_000_000 or im.format not in ("JPEG", "PNG"):
            raise ValueError("expected small PNG/JPEG crop")
        return (im.size, hashlib.sha256(im.convert("RGB").tobytes()).digest())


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
    synthetic = info["schema"] == "vn-lpr-v1" and info.get("synthetic") is True
    if synthetic:
        from .study import validate

        if manifest.name != "manifest.json" or manifest.is_symlink():
            raise ValueError("expected a generated manifest")
        validate(manifest.parent)
        items = []
        for rec in info["records"]:
            sid = rec["id"]
            text = json.loads((manifest.parent / "ocr" / (sid + ".json")).read_bytes())[
                "transcript"
            ]
            items.append(
                dict(
                    id=sid,
                    group=rec["group"],
                    partition=rec["partition"],
                    image=f"images/{sid}.png",
                    text=text,
                    layout=rec["layout"],
                    condition=rec["profile"],
                    difficulty=rec["settings"].get("difficulty"),
                )
            )
    else:
        items = info["items"]
    if not synthetic and (
        info["schema"] != "licensed-crops-v1"
        or info["authorized"] is not True
        or not all(
            isinstance(info[k], str) and info[k].strip()
            for k in ("license", "source", "version")
        )
    ):
        raise ValueError("authorization and provenance required")
    ids, files, owners, refs = set(), set(), {}, {}
    buckets = {k: defaultdict(list) for k in ("layout", "condition", "difficulty")}
    unknown = 0
    root = manifest.resolve().parent
    for item in items:
        sid, group, part = item["id"], item.get("group"), item["partition"]
        if not isinstance(sid, str) or not sid.strip():
            raise ValueError("invalid id or group")
        if sid in ids or part not in ("train", "validation", "test"):
            raise ValueError("duplicate id or invalid partition")
        ids.add(sid)
        if group is None or (
            isinstance(group, str)
            and group.strip().casefold() in {"unknown", "n/a", "null", ""}
        ):
            unknown += 1
        elif not isinstance(group, str) or not group.strip():
            raise ValueError("invalid group")
        elif owners.setdefault(group, part) != part:
            raise ValueError("group leakage")
        key = crop_key(root, item["image"])
        if key in files:
            raise ValueError("duplicate decoded crop")
        files.add(key)
        if part == "test":
            ref = item["text"]
            if not isinstance(ref, str) or not 1 <= len(ref) <= 128:
                raise ValueError("invalid reference")
            refs[sid] = ref
            for field in buckets:
                value = item.get(field) or "unknown"
                if not isinstance(value, str) or not value.strip() or len(value) > 40:
                    raise ValueError("invalid stratum")
                buckets[field][value].append(sid)
    guesses = {}
    for row in json.loads(predictions.read_bytes()):
        sid, text = row["id"], row["text"]
        if sid in guesses or not isinstance(text, str) or len(text) > 128:
            raise ValueError("invalid prediction")
        guesses[sid] = text
    if not refs or guesses.keys() != refs.keys():
        raise ValueError("predictions must cover exactly the held-out set")
    scores = {sid: (len(ref), edits(ref, guesses[sid])) for sid, ref in refs.items()}

    def summarize(keys):
        chars = sum(scores[k][0] for k in keys)
        errors = sum(scores[k][1] for k in keys)
        return dict(
            samples=len(keys),
            characters=chars,
            edits=errors,
            exact_match=sum(scores[k][1] == 0 for k in keys) / len(keys),
            cer=errors / chars,
        )

    result = summarize(refs)
    if synthetic:
        result["synthetic"] = True
    for field, groups in buckets.items():
        if set(groups) != {"unknown"}:
            result["by_" + field] = {v: summarize(keys) for v, keys in groups.items()}
    if unknown:
        result.update(unknown_group_items=unknown, group_check="incomplete")
    return result
