import unittest
from collections import Counter
from tempfile import TemporaryDirectory
from pathlib import Path
import json

from vn_lpr import road, sampling, study


class Typography(unittest.TestCase):
    def test_joint_coverage(self):
        for seed in range(16):
            planner = sampling.Lettering(seed, "balanced-v1", [1, 1, 1])
            cells = [Counter() for _ in range(4)]
            for j in range(96):
                cells[j % 4][planner.choose(j % 4, j % 2, j % 6)] += 1
            for cell in cells:
                self.assertEqual(len(cell), 6)
                self.assertEqual(set(cell.values()), {4})

    def test_traffic_pairs(self):
        cfg = road.options("all", "2,2,2,1,1", "392x298")[0]
        streams = [
            road.jobs(1249, 64, cfg, m)
            for m in (None, "standard-v1", "slim-v1", "balanced-v1")
        ]
        hits = 0
        for a, b, c, d in zip(*streams, strict=True):
            self.assertEqual(a[:4], d[:4])
            if a[2] == "single" and a[4]["category"] == "car":
                hits += 1
                self.assertEqual(b[4] | {"letter_style": "slim"}, c[4])
                self.assertEqual(d[4]["typeface"], b[4]["typeface"])
                self.assertEqual(
                    a[4] | {"letter_style": "slim", "typeface": c[4]["typeface"]}, c[4]
                )
            else:
                self.assertEqual(a, d)
        self.assertGreater(hits, 0)

    def test_stationary_weights(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "study"
            study.build(
                folder,
                seed=910,
                count=4,
                sampling={"mount": [0, 1, 0], "font": [0, 1, 0]},
                typography="balanced-v1",
            )
            manifest = json.loads((folder / "manifest.json").read_bytes())
            rows = [r["settings"] for r in manifest["records"]]
            self.assertEqual({p["typeface"] for p in rows}, {"Oswald"})
            self.assertEqual(
                [p["letter_style"] for p in rows[::2]],
                [p["letter_style"] for p in rows[1::2]],
            )
            rows[0]["letter_style"] = "unknown"
            with self.assertRaisesRegex(ValueError, "typography"):
                sampling.integrity(manifest, 0)
