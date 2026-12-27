"""Invented crops and predictions. No VNLP data or provider format assumptions."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from vn_lpr.vnlp import convert
from vn_lpr.evaluate import evaluate


class AdapterTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.table = self.root / "fixture.csv"
        self.out = self.root / "refs.json"
        self.pred = self.root / "pred.json"
        self.pred.write_text('[{"id":"a","text":"ALPHA"},{"id":"b","text":"BET"}]')
        self.rows = [
            ["a", "a.png", "ALPHA", "test", "g1", "single", "day", "easy"],
            ["b", "b.png", "BETA", "test", "", "double", "night", "hard"],
            ["c", "c.png", "GAMMA", "train", "g3", "", "", ""],
        ]
        for i, row in enumerate(self.rows):
            Image.new("RGB", (10 + i, 8 + i), (0, 40 * i, 0)).save(self.root / row[1])

    def run_adapter(self, authorized=True):
        with self.table.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                "id image text partition group layout condition difficulty".split()
            )
            writer.writerows(self.rows)
        return convert(
            self.table,
            self.out,
            source="fictional fixture",
            version="demo-1",
            license="original fixture",
            authorized=authorized,
        )

    def test_audit_score_and_provenance(self):
        stats = self.run_adapter()
        self.assertTrue(stats["converted"])
        self.assertEqual(stats["unknown_groups"], 1)
        self.assertEqual(stats["layouts"]["unknown"], 1)
        self.assertEqual(stats["dimensions"]["width"], {"min": 10, "max": 12})
        self.assertEqual(stats["characters"]["A"], 5)
        info = json.loads(self.out.read_bytes())
        self.assertIsNone(info["items"][1]["group"])
        self.assertEqual(info["version"], "demo-1")
        self.assertEqual(info["source"], "fictional fixture")
        self.assertEqual(info["license"], "original fixture")
        result = evaluate(self.out, self.pred)
        self.assertEqual(result["group_check"], "incomplete")
        self.assertEqual(result["cer"], 1 / 9)
        self.assertEqual(result["by_layout"]["single"]["exact_match"], 1)
        self.assertEqual(result["by_condition"]["night"]["cer"], 1 / 4)
        self.assertEqual(result["by_difficulty"]["hard"]["samples"], 1)
        with self.assertRaises(FileExistsError):
            self.run_adapter()

    def test_missing_group_sentinel(self):
        self.rows[0][4] = "unknown"
        self.rows[2][4] = "UNKNOWN"
        self.assertEqual(self.run_adapter()["unknown_groups"], 3)

    def test_unauthorized(self):
        with self.assertRaises(ValueError):
            self.run_adapter(False)
        self.assertFalse(self.out.exists())

    def test_leak_and_bad_images(self):
        self.rows[2][4] = "g1"
        self.rows[2][1] = "a.png"
        self.rows[1][1] = "../outside.png"
        stats = self.run_adapter()
        self.assertEqual(
            stats["issues"], dict(group_leakage=1, duplicate_pixels=1, invalid_image=1)
        )
        self.assertFalse(self.out.exists())

    def test_malformed_rows(self):
        self.rows[1][2] = " "
        self.rows[2][5] = "invalid"
        self.rows.append(["broken"])
        stats = self.run_adapter()
        self.assertEqual(
            stats["issues"], dict(invalid_transcript=1, ragged_row=1, invalid_layout=1)
        )
        self.assertFalse(stats["converted"])

    def test_unrecognized_format(self):
        self.table.write_text("filename,characters\nnever,read\n")
        with self.assertRaisesRegex(ValueError, "header"):
            convert(
                self.table,
                self.out,
                source="mock",
                license="fixture",
                version="v",
                authorized=True,
            )

    def test_no_guessed_strata(self):
        for row in self.rows:
            row[-3:] = ["", "", ""]
        self.run_adapter()
        result = evaluate(self.out, self.pred)
        self.assertFalse(any(k.startswith("by_") for k in result))
