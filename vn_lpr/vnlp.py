"""Explicit interchange for authorized, already cropped VNLP exports."""

from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json

from .evaluate import crop_key
from .safety import read, check_path, staged, estimate, MAX_ROWS, MAX_MANIFEST

REQUIRED = {"id", "image", "text", "partition"}
OPTIONAL = {"group", "layout", "condition", "difficulty"}


def convert(table, output, *, source, version, license, authorized=False):
    """Read an operator-created CSV. Never infer labels or capture IDs from paths."""
    if authorized is not True or not all(
        isinstance(s, str) and s.strip() for s in (source, version, license)
    ):
        raise ValueError("authorization and provenance required")
    root = check_path(table).parent.resolve()
    check_path(output)
    if output.parent.resolve() != root or output.suffix.lower() != ".json":
        raise ValueError("write a JSON manifest beside the CSV")
    if output.exists() or output.is_symlink():
        raise FileExistsError("output exists")
    raw = read(table)
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    fields = reader.fieldnames or []
    if not REQUIRED <= set(fields) <= REQUIRED | OPTIONAL or len(fields) != len(
        set(fields)
    ):
        raise ValueError("unsupported CSV header")
    problems = Counter()
    layouts, coverage, parts = Counter(), Counter(), Counter()
    ids, images, owners = set(), set(), {}
    records = []
    widths, heights = [], []
    unknown = 0
    for number, row in enumerate(reader, 1):
        if number > MAX_ROWS:
            raise ValueError("too many CSV rows")
        if any(isinstance(v, str) and len(v) > 1024 for v in row.values()):
            raise ValueError("CSV field too large")
        if None in row or None in row.values():
            problems["ragged_row"] += 1
            continue
        for field in OPTIONAL:
            row[field] = row.get(field, "").strip() or None
        sid, part, group = row["id"], row["partition"], row["group"]
        if len(sid) > 128 or not sid.strip() or sid in ids:
            problems["missing_or_duplicate_id"] += 1
        ids.add(sid)
        if part not in ("train", "validation", "test"):
            problems["invalid_partition"] += 1
        else:
            parts[part] += 1
        if group is None or group.casefold() in {"unknown", "n/a", "null"}:
            row["group"] = None
            unknown += 1
        elif owners.setdefault(group, part) != part:
            problems["group_leakage"] += 1
        if row["layout"] not in (None, "single", "double"):
            problems["invalid_layout"] += 1
        else:
            layouts[row["layout"] or "unknown"] += 1
        if row["difficulty"] not in (None, "easy", "moderate", "hard", "extreme"):
            problems["invalid_difficulty"] += 1
        if row["condition"] and len(row["condition"]) > 40:
            problems["invalid_condition"] += 1
        text = row["text"]
        if (
            not text.strip()
            or len(text) > 128
            or text != text.strip()
            or not text.isprintable()
        ):
            problems["invalid_transcript"] += 1
        else:
            coverage.update(text)
        try:
            key = crop_key(root, row["image"])
        except (OSError, ValueError, RuntimeError):
            problems["invalid_image"] += 1
        else:
            if key in images:
                problems["duplicate_pixels"] += 1
            images.add(key)
            w, h = key[0]
            widths.append(w)
            heights.append(h)
        records.append(row)
    if not parts["test"]:
        problems["no_test_rows"] += 1
    report = dict(
        rows=len(records) + problems["ragged_row"],
        issues=problems,
        unknown_groups=unknown,
        declared_groups=len(owners),
        grouping="incomplete" if unknown else "declared",
        dimensions={
            k: dict(min=min(v), max=max(v))
            for k, v in (("width", widths), ("height", heights))
            if v
        },
        layouts=layouts,
        partitions=parts,
        characters=coverage,
        converted=False,
    )
    if not problems:
        manifest = dict(
            schema="licensed-crops-v1",
            source=source,
            version=version,
            license=license,
            authorized=True,
            items=records,
            input_sha256=sha256(raw).hexdigest(),
            adapter="vnlp-csv-v1",
        )
        data = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
        if len(data) > MAX_MANIFEST:
            raise ValueError("output too large")
        with staged(output, estimate(1), file=True) as stage:
            with stage.open("xb") as out:
                out.write(data)
        report["converted"] = True
    return report
