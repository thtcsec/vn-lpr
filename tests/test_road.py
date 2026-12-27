from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from vn_lpr import road, study, safety
from vn_lpr.preview import preview
from vn_lpr.groups import candidates, np


class Road(unittest.TestCase):
    def test_planner(self):
        config = road.options("all", "2,2,2,1,1", "392x298")[0]
        for seed in (0, 183711, 2**63 - 1):
            a = list(road.schedule(seed, 256, config))
            self.assertEqual(a, list(road.schedule(seed, 256, config)))
            self.assertEqual(Counter(i for i, t, f in a), dict.fromkeys(range(64), 4))
            self.assertEqual(Counter(t for i, t, f in a), dict.fromkeys(range(4), 64))
            self.assertEqual(len({i for i, t, f in a[:64]}), 64)
        for ids, weights, size in [
            ("1,1", "1,2,3,4,5", "392x298"),
            ("8", "1,2,3,4,5", "392x298"),
            ("all", "0,0,0,0,0", "392x298"),
            ("all", "1,2,3,4,5", "4096x9999"),
        ]:
            with self.assertRaises(ValueError):
                road.options(ids, weights, size)
        with self.assertRaises(ValueError):
            safety.estimate(1024)

    def test_workers_and_replay(self):
        with TemporaryDirectory() as tmp:
            config = road.options("0,3,7", "0,0,1,2,3", "294x230")[0]
            folder = Path(tmp) / "study"
            a = study.build(folder, seed=21, road=config, count=9)
            b = study.build(Path(tmp) / "two", seed=21, road=config, count=9, workers=2)
            self.assertEqual(a, b)
            self.assertEqual(a["lineage_leaks"], 0)
            self.assertEqual(
                a["quality"]["partitions"]["all"]["counts"]["category"],
                {"car": 2, "van": 3, "truck": 4},
            )
            for mode in ("quick", "full"):
                self.assertEqual(study.validate(folder, mode)["images"], 9)
            preview(folder, Path(tmp) / "preview", 11, 4, "both")
            manifest = study.inventory(folder)[0]
            manifest["records"][1]["lineage"]["asset_sha256"] = "a" * 64
            with self.assertRaises(ValueError):
                road.check(manifest)

    def test_boundary(self):
        for seed in range(4):
            rng = np.random.default_rng(seed)
            base = rng.integers(0, 245, (22, 32)).astype("f")
            items = [base, base + 5, base + 6, base + 4, base.copy()]

            def matches(indexed):
                return {
                    (i, j)
                    for i, js in enumerate(candidates(items, indexed))
                    for j in js
                    if np.abs(items[i] - items[j]).mean() <= 5
                }

            self.assertEqual(matches(False), matches(True))
            self.assertIn((1, 0), matches(True))
            self.assertNotIn((2, 0), matches(True))
