import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from vn_lpr.groups import assign
from vn_lpr.sampling import plan, register
from vn_lpr.study import build, validate
from vn_lpr.preview import preview, select


class NativeStudy(unittest.TestCase):
    def test_adjacent_seeds(self):
        first, second = [{r[0][0] for r in plan(seed, 64)} for seed in (813701, 813702)]
        self.assertFalse(first & second)

    def test_schedule(self):
        for n in [1, 3, 16, 64, 256]:
            a = plan(343, n)
            self.assertEqual(len(a), (n + 1) // 2)
            self.assertEqual(a, plan(343, n))
            self.assertEqual(len({x[2] for x in a}), min(24, (n + 1) // 2))
        assets = set()
        for (_, layout, _), slot, index in plan(989, 48):
            self.assertEqual(slot < 4, index % 8 < 4)
            self.assertEqual(layout == "single", index in (4, 6, 12, 13, 20, 21))
            p = {"mount": "grille" if layout == "single" else "tail"}
            register(p, index)
            assets.add(p["lineage"]["asset_sha256"])
        self.assertEqual(len(assets), 24)

    def test_tiny_odd_and_preview(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            rep = build(data, count=3)
            self.assertEqual(rep["splits"], {"train": 3})
            self.assertEqual(rep["files"], 19)
            self.assertEqual(len(list((data / "images").iterdir())), 3)
            self.assertFalse(list(data.glob("*.png")))
            manifest = json.loads((data / "manifest.json").read_bytes())
            rec = manifest["records"][0]
            path = data / "metadata" / (rec["id"] + ".json")
            self.assertEqual(json.loads(path.read_bytes()), rec)
            with self.assertRaises(ValueError):
                preview(data, data / "bad", 5, 2, "both")
            summary = preview(data, root / "outside", 5, 2, "html")
            self.assertEqual(
                summary["ids"], [r["id"] for r in select(manifest["records"], 5, 2)]
            )
            self.assertFalse((root / "outside/gallery.png").exists())
            self.assertTrue((root / "outside/preview.html").is_file())
            self.assertEqual(validate(data), rep)
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "replay"):
                validate(data)

    def test_invalid_modes(self):
        with TemporaryDirectory() as tmp:
            for opts in (
                dict(count=-1),
                dict(count=0),
                dict(count=2, gallery=True),
                dict(count=2, families=3),
                dict(count=2, pilot="procedural"),
            ):
                with self.assertRaises(ValueError):
                    build(Path(tmp) / "bad", **opts)

    def test_transitive_candidates_and_assets(self):
        rows = []
        for i in range(7):
            rows.append(
                dict(
                    parent=str(i),
                    id=str(i),
                    sha256={f"images/{i}.png": str(i)},
                    lineage=dict(scene=str(i), asset_sha256=str(i)),
                )
            )
        rows[1]["lineage"]["scene"] = "0"
        rows[2]["lineage"]["asset_sha256"] = "1"
        thumbs = [
            np.full((22, 32), v, dtype="f") for v in [0, 20, 40, 44, 90, 120, 150]
        ]
        links = assign(rows, list("abcddfg"), thumbs)
        self.assertEqual(links, [["3", "2"]])
        self.assertEqual(len({r["group"] for r in rows[:5]}), 1)
        self.assertEqual(len({r["partition"] for r in rows}), 3)
        rows[1]["sha256"]["images/1.png"] = "0"
        with self.assertRaisesRegex(ValueError, "duplicate image"):
            assign(rows, list("abcddfg"), thumbs)
