import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from vn_lpr.profiles import DEFAULT, PREFIXES, parents, LETTERS
from collections import Counter
from PIL import ImageDraw, ImageStat

from vn_lpr.study import Image, build, validate, digest
from vn_lpr.evaluate import evaluate

ROOT = Path(__file__).resolve().parents[1]

SAMPLES = ROOT / "samples"


class CropStudy(unittest.TestCase):
    def test_replay(self):
        with TemporaryDirectory() as tmp:
            result = build(Path(tmp) / "a")
            self.assertEqual(result, build(Path(tmp) / "b"))
        self.assertEqual((result["images"], result["glyphs"]), (24, 216))
        self.assertEqual(result["partial"], 5)
        self.assertGreater(result["minimum_visible"], 0.5)

    def test_rebuild_and_corruption(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "copy"
            build(dest, seed=113)
            with self.assertRaises(FileExistsError):
                build(dest)
            next((dest / "detection").glob("*.json")).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "replay"):
                validate(dest)

    def test_html_and_marks(self):
        html = (ROOT / "preview.html").read_text(encoding="utf8")
        self.assertEqual(html.count("<rect "), 408)
        self.assertEqual(html.count("<article "), 48)
        marks = set()
        paths = list((ROOT / "docs/images/crops").glob("*.png"))
        self.assertEqual(len(paths), 48)
        for p in paths:
            self.assertIn("docs/images/crops/" + p.name, html)
            with Image.open(p) as im:
                mark = im.crop((0, 272, 392, 298))
                self.assertGreater(len(mark.getcolors(10000)), 1)
                marks.add(digest(mark.tobytes()))
        self.assertEqual(len(marks), 1)

    def test_gallery_alignment(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "gallery"
            report = build(folder, gallery=True)
            self.assertEqual(report["layouts"], {"single": 24, "double": 24})
            self.assertEqual(report["glyphs"], 408)
            records = json.loads((folder / "manifest.json").read_bytes())["records"]
            for row in records:
                ref = json.loads((folder / "ocr" / (row["id"] + ".json")).read_bytes())
                letter = "[ABCDEFGHKLMNPSTUVXYZ]"
                self.assertIn(ref["transcript"][:2], PREFIXES)
                head = "[0-9]{2}" + (
                    "-" + letter + "{2}\n"
                    if row["layout"] == "double"
                    else letter + "-"
                )
                self.assertRegex(ref["display"], head + r"[0-9]{3}\.[0-9]{2}$")
                self.assertGreater(int(ref["transcript"][-5:]), 0)
            self.assertEqual(
                {r["settings"]["difficulty"] for r in records},
                {"easy", "moderate", "hard", "extreme"},
            )
            self.assertEqual(len(report["cells"]), 16)
            self.assertEqual(set(report["cells"].values()), {3})
            self.assertEqual(report["profiles"], {"day": 24, "night": 24})
            self.assertEqual(
                set(k for k, v in report["classes"].items() if v),
                set("0123456789" + LETTERS),
            )
            self.assertEqual(
                sorted(Counter(r["settings"]["typeface"] for r in records).values()),
                [16] * 3,
            )
            for layout, pos in report["positions"].items():
                self.assertEqual(set(pos["1"]), set("01489"))
                for counts in list(pos.values())[-5:]:
                    self.assertEqual(len(counts), 10)
            for i in range(0, 48, 2):
                day, night = records[i : i + 2]
                self.assertEqual(day["seed"], night["seed"])
                self.assertEqual(day["projected_corners"], night["projected_corners"])
                masks = [
                    (folder / "masks" / (r["id"] + ".png")).read_bytes()
                    for r in (day, night)
                ]
                self.assertEqual(*masks)
                luma = []
                for rec in (day, night):
                    with Image.open(folder / "images" / (rec["id"] + ".png")) as photo:
                        scene = photo.crop((0, 0, 392, 272)).convert("L")
                    outside = Image.new("L", scene.size, 255)
                    ImageDraw.Draw(outside).polygon(
                        [tuple(pt) for pt in rec["projected_corners"]], fill=0
                    )
                    luma.append(ImageStat.Stat(scene, outside).mean[0])
                self.assertGreater(luma[0], luma[1])
            self.assertGreater(report["partial"], 0)
            self.assertLess(report["minimum_visible"], 1)
            pred = Path(tmp) / "dummy-predictions.json"
            pred.write_text(
                json.dumps(
                    [
                        {"id": r["id"], "text": ""}
                        for r in records
                        if r["partition"] == "test"
                    ]
                )
            )
            score = evaluate(folder / "manifest.json", pred)
            self.assertTrue(score["synthetic"])
            self.assertEqual(score["cer"], 1.0)
            self.assertTrue(
                all(g["exact_match"] == 0 for g in score["by_difficulty"].values())
            )
            self.assertEqual(
                sum(g["samples"] for g in score["by_condition"].values()),
                score["samples"],
            )

    def test_domain(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "challenge"
            report = build(root, domain=True)
            self.assertEqual(report["vehicles"], {"car": 24, "motorcycle": 24})
            self.assertEqual(report["lengths"], {"6": 2, "7": 4, "8": 24, "9": 18})
            self.assertEqual(report["layouts"], {"single": 16, "double": 32})
            self.assertEqual(report["groups"], 24)
            self.assertEqual(len(report["cells"]), 16)
            self.assertEqual(set(report["cells"].values()), {3})
            self.assertTrue(all(report["classes"][c] for c in LETTERS + "0123456789"))
            records = json.loads((root / "manifest.json").read_bytes())["records"]
            masks = {}
            for r in records:
                stem = r["id"]
                t = json.loads((root / "ocr" / (stem + ".json")).read_bytes())
                self.assertIn(t["transcript"][:2], PREFIXES)
                lines = t["display"].splitlines()
                self.assertEqual(len(lines), 2 if r["layout"] == "double" else 1)
                rows = [
                    i for i, line in enumerate(lines) for ch in line if ch.isalnum()
                ]
                boxes = json.loads(
                    (root / "detection" / (stem + ".json")).read_bytes()
                )["boxes"]
                self.assertEqual(rows, [b["row"] for b in boxes])
                m = (root / "masks" / (stem + ".png")).read_bytes()
                self.assertEqual(masks.setdefault(r["parent"], m), m)

    def test_calibrated_pairs(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "paired"
            report = build(folder, calibrated=True)
            self.assertEqual(report["images"], 48)
            self.assertEqual(report["groups"], 24)
            self.assertEqual(set(report["cells"].values()), {3})
            self.assertEqual(report["lengths"], {"6": 2, "7": 4, "8": 24, "9": 18})
            from vn_lpr.study import payloads

            records = json.loads((folder / "manifest.json").read_bytes())["records"]
            self.assertEqual(
                set(LETTERS + "0123456789"),
                {ch for ch, n in report["classes"].items() if n},
            )
            for r in records:
                display = json.loads(
                    (folder / "ocr" / (r["id"] + ".json")).read_bytes()
                )["display"]
                cfg = r["settings"]
                if cfg["vehicle"] == "motorcycle":
                    self.assertEqual(cfg["mount"], "tail")
                    self.assertRegex(
                        display, r"^\d{2}-[A-Z][A-Z1-9]\n(\d{4}|\d{3}\.\d{2})$"
                    )
                else:
                    self.assertIn(cfg["mount"], ["recess", "grille"])
                    separator = "\n" if r["layout"] == "double" else "-"
                    self.assertRegex(
                        display, r"^\d{2}[A-Z]" + separator + r"(\d{3,4}|\d{3}\.\d{2})$"
                    )
            for name, data in payloads(control=True):
                actual = (folder / name).read_bytes()
                if name == "manifest.json":
                    a, b = json.loads(data), json.loads(actual)
                    for left, right in zip(a["records"], b["records"], strict=True):
                        for field in (
                            "parent",
                            "seed",
                            "projected_corners",
                            "partition",
                        ):
                            self.assertEqual(left[field], right[field])
                elif name.startswith("images/"):
                    self.assertNotEqual(data, actual)
                else:
                    self.assertEqual(data, actual)

    def test_aggregate_regions(self):
        from calibrate import regions, summarize

        with TemporaryDirectory() as tmp:
            table = Path(tmp) / "regions.json"
            image = Image.new("RGB", (50, 40), "red")
            image.paste("gray", (5, 5, 45, 35))
            image.save(table.with_name("scene.png"))
            row = {"file": "scene.png", "roi": [5, 5, 45, 35], "lighting": "day"}
            table.write_text(json.dumps([row] * 5))
            self.assertEqual(
                summarize(regions(table))["day"][1][:5], [40, 30, 128, 0, 0]
            )
            table.write_text(json.dumps([row]))
            with self.assertRaises(ValueError):
                summarize(regions(table))
            table.write_text(json.dumps([dict(row, roi=[1, 1, 51, 40])]))
            with self.assertRaises(ValueError):
                list(regions(table))

    def test_mixed_patterns(self):
        from vn_lpr.profiles import domain_parents

        for seed in range(64):
            rows = domain_parents(parents(seed, DEFAULT), mixed=True, seed=seed)
            for i, (token, layout, _) in enumerate(rows):
                self.assertIn(token[:2], PREFIXES)
                self.assertIn(token[2], LETTERS)
                if i < 12:
                    self.assertEqual(layout, "double")
                    self.assertIn(token[3], LETTERS + "123456789")
                self.assertGreater(int(token[4 if i < 12 else 3 :]), 0)

    def test_sampler(self):
        weighted = dict(DEFAULT, leading=[1, 1, 100, 1, 1])
        rows = parents(123, weighted)
        self.assertEqual(rows, parents(123, weighted))
        self.assertGreater(sum(row[0][0] == "4" for row in rows), 20)
        self.assertNotEqual(rows, parents(124, weighted))
        for bad in [
            None,
            {},
            dict(DEFAULT, letters=[0] * 20),
            dict(DEFAULT, digits=[True] * 10),
        ]:
            with self.assertRaises(ValueError):
                parents(1, bad)

    def test_review_groups(self):
        manifest = json.loads((SAMPLES / "manifest.json").read_bytes())
        groups = {}
        for rec in manifest["records"]:
            self.assertIn(rec["partition"], ("train", "validation", "test"))
            for path, sha in rec["sha256"].items():
                self.assertEqual(digest((SAMPLES / path).read_bytes()), sha)
            text = json.loads((SAMPLES / "ocr" / (rec["id"] + ".json")).read_bytes())[
                "transcript"
            ]
            self.assertRegex(text, r"^(QX|ZY|XK|YQ)[1-9]K[0-9]{5}$")
            groups.setdefault((rec["parent"], text), set()).add(rec["profile"])
        self.assertEqual(len(groups), 4)
        self.assertTrue(all(len(s) == 6 for s in groups.values()))
        self.assertEqual(len(set(r["partition"] for r in manifest["records"])), 3)
        for field in ("parent", "group"):
            split = {}
            for rec in manifest["records"]:
                self.assertEqual(
                    split.setdefault(rec[field], rec["partition"]), rec["partition"]
                )
