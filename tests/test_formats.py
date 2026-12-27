"""Negative cases are fixtures only. No malformed crop enters the pilot."""

import json
from pathlib import Path
import tempfile
import unittest

from vn_lpr.formats import describe, design, validate_format
from vn_lpr.study import build, validate


class Pilot(unittest.TestCase):
    def test_negative_only(self):
        spec = describe(4, design(1)[4][0], "a" * 12)
        for delta in (
            dict(slot="87", series="T", sequence="213"),
            dict(sequence="213"),
            dict(sequence="1234"),
            dict(sequence="00000"),
            dict(vehicle="motorcycle"),
            dict(family="ordinary-2020"),
            dict(series="I"),
            dict(series=None),
            dict(region="fiction"),
            dict(version="unknown"),
        ):
            with (
                self.subTest(delta=delta),
                self.assertRaisesRegex(ValueError, "unsupported|malformed"),
            ):
                validate_format(spec | delta, "87T\n213", "87T213")
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            validate_format(spec, "87T\n213", "87T213")

    def test_families(self):
        for seed in range(64):
            self.assertEqual(design(seed), design(seed))
            for i, (token, layout, _) in enumerate(design(seed)):
                spec = describe(i, token, "a" * 12)
                head = token[:2] + ("-" if i < 4 else "") + token[2:-5]
                display = (
                    head
                    + ("\n" if layout == "double" else "-")
                    + token[-5:-2]
                    + "."
                    + token[-2:]
                )
                validate_format(spec, display, token)
                if i < 4:
                    with self.assertRaisesRegex(ValueError, "unsupported"):
                        validate_format(spec | dict(series="A0"), display, token)

    def test_paired(self):
        with tempfile.TemporaryDirectory() as root:
            a, b = [Path(root) / k for k in ("context", "procedural")]
            for d in (a, b):
                report = build(d, pilot=d.name)
                self.assertEqual(report["format_validated"], 16)
                self.assertEqual(report["groups"], 8)
                self.assertEqual(report["exact_duplicates"], 0)
            ra, rb = [
                json.loads((d / "manifest.json").read_bytes())["records"]
                for d in (a, b)
            ]
            cells = set()
            for x, y in zip(ra, rb, strict=True):
                cells.add(
                    (
                        x["settings"]["vehicle"],
                        x["profile"],
                        x["settings"]["difficulty"],
                    )
                )
                for k in ("seed", "parent", "projected_corners", "layout", "id"):
                    self.assertEqual(x[k], y[k])
                for f in x["sha256"]:
                    self.assertEqual(
                        (a / f).read_bytes() == (b / f).read_bytes(),
                        not f.startswith("images/"),
                    )
            self.assertEqual(len(cells), 16)
            path = a / "manifest.json"
            m = json.loads(path.read_bytes())
            m["records"][0]["settings"]["format"]["sequence"] = "213"
            path.write_text(json.dumps(m))
            with self.assertRaises(ValueError):
                validate(a)
