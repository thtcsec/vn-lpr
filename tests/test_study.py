import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from vn_lpr.study import Image, build, validate, digest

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
        self.assertEqual(html.count("<rect "), 216)
        self.assertEqual(html.count("<article "), 24)
        marks = set()
        for p in (SAMPLES / "images").glob("*.png"):
            self.assertIn("samples/images/" + p.name, html)
            with Image.open(p) as im:
                mark = im.crop((0, 272, 392, 298))
                self.assertGreater(len(mark.getcolors(10000)), 1)
                marks.add(digest(mark.tobytes()))
        self.assertEqual(len(marks), 1)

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
