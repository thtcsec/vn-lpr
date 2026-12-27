"""Closed research grammar. No issuance checks or real locality mapping."""

import re
import numpy as np
from .profiles import LETTERS, draw

VERSION = "vn-research-1"
# Study slots only. No locality is asserted, inferred or returned.
SLOTS = ("02", "05", "08", "10", "42", "45", "46", "91")
RULES = {
    ("car", "single", "civil-2025"): f"[{LETTERS}]",
    ("car", "double", "civil-2025"): f"[{LETTERS}]",
    ("motorcycle", "double", "civil-2025"): f"[{LETTERS}]{{2}}",
    ("motorcycle", "double", "ordinary-2020"): f"[{LETTERS.replace('A', '')}][1-9]",
}
PLAN = [
    ("motorcycle", "double", "civil-2025"),
    ("motorcycle", "double", "ordinary-2020"),
    ("motorcycle", "double", "civil-2025"),
    ("motorcycle", "double", "ordinary-2020"),
    ("car", "single", "civil-2025"),
    ("car", "double", "civil-2025"),
    ("car", "single", "civil-2025"),
    ("car", "double", "civil-2025"),
]


def validate_format(spec, display, transcript):
    """Validate independent fields and compare both rendered and OCR strings."""
    if not isinstance(spec, dict) or any(
        not isinstance(spec.get(k), str)
        for k in ("vehicle", "layout", "family", "series", "sequence", "research_id")
    ):
        raise ValueError("malformed format fields")
    rule = RULES.get((spec.get("vehicle"), spec.get("layout"), spec.get("family")))
    if (
        not rule
        or spec.get("version") != VERSION
        or spec.get("purpose") != "synthetic"
        or "region" not in spec
        or spec["region"] is not None
        or spec.get("slot") not in SLOTS
        or not re.fullmatch(rule, spec.get("series", ""))
        or not re.fullmatch("[0-9]{5}", spec.get("sequence", ""))
        or spec["sequence"] == "00000"
        or not re.fullmatch("fiction-[0-9a-f]{12}", spec.get("research_id", ""))
    ):
        raise ValueError("unsupported research format")
    slot, series, seq = spec["slot"], spec["series"], spec["sequence"]
    head = slot + ("-" if spec["vehicle"] == "motorcycle" else "") + series
    separator = "-" if spec["layout"] == "single" else "\n"
    if (
        display != head + separator + seq[:3] + "." + seq[3:]
        or transcript != slot + series + seq
    ):
        raise ValueError("inconsistent format or transcript")


def design(seed):
    rng = np.random.default_rng(seed)
    slots = rng.permutation(SLOTS).tolist()
    letters = draw(rng, LETTERS, [1] * len(LETTERS), 10)
    columns = [draw(rng, "0123456789", [1] * 10, 8) for _ in range(5)]
    rows = []
    for i, (vehicle, layout, family) in enumerate(PLAN):
        series = letters.pop()
        if family == "ordinary-2020":
            if series == "A":
                series = str(rng.choice(list(LETTERS[1:])))
            series += str(rng.integers(1, 10))
        elif vehicle == "motorcycle":
            series += letters.pop()
        sequence = "".join(column[i] for column in columns)
        if sequence == "00000":
            sequence = "00001"
        rows.append([slots[i] + series + sequence, layout, 0])
    return rows


def describe(i, token, parent):
    vehicle, layout, family = PLAN[i]
    return dict(
        version=VERSION,
        purpose="synthetic",
        research_id="fiction-" + parent,
        vehicle=vehicle,
        layout=layout,
        family=family,
        region=None,
        slot=token[:2],
        series=token[2:-5],
        sequence=token[-5:],
    )
