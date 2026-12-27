import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from vn_lpr import study
from vn_lpr.traffic import CATEGORIES, check_sources, tiers


class Traffic(unittest.TestCase):
    def test_plan(self):
        for seed in (0, 92367, 2**63 - 1):
            plan = tiers(seed)
            self.assertEqual(plan, tiers(seed))
            self.assertEqual(len(set(zip(CATEGORIES, plan))), 18)
            for start in (0, 8, 16):
                self.assertEqual(
                    Counter(plan[start : start + 8]), dict.fromkeys(range(4), 2)
                )
        self.assertNotEqual(tiers(0), tiers(1))

    def test_guard(self):
        for args in (
            dict(count=23),
            dict(count=24, workers=2),
            dict(count=24, sampling={}),
            dict(count=24, pack="x"),
        ):
            with self.assertRaises(ValueError):
                next(study.payloads(traffic=True, **args))

    def test_sources(self):
        with TemporaryDirectory() as root:
            folder = Path(root) / "run"
            result = study.build(folder, seed=92367, count=24, traffic=True)
            self.assertEqual(result["validation"], "replay")
            self.assertEqual(result["groups"], 3)
            self.assertEqual(sorted(result["splits"].values()), [8] * 3)
            for mode in ("quick", "full"):
                self.assertEqual(study.validate(folder, mode)["images"], 24)
            manifest = study.inventory(folder)[0]
            rows = manifest["records"]
            for key in ("jpeg", "sensor_width", "smear"):
                for level in {r["settings"]["difficulty"] for r in rows}:
                    self.assertGreater(
                        len(
                            {
                                r["settings"][key]
                                for r in rows
                                if r["settings"]["difficulty"] == level
                            }
                        ),
                        1,
                    )
            rows[0]["partition"] = rows[8]["partition"]
            with self.assertRaises(ValueError):
                check_sources(manifest)
