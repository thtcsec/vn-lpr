import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from vn_lpr.evaluate import edits, evaluate
from vn_lpr.groups import assign
from vn_lpr.study import Image, np, payloads


class GroupTests(unittest.TestCase):
    def inputs(self):
        recs = [
            dict(parent=str(i), id=str(i), sha256={f"images/{i}.png": str(i)})
            for i in range(6)
        ]
        return (
            recs,
            list("ABCCEF"),
            [np.array([x], dtype="f") for x in (1, 5, 10, 40, 100, 170)],
        )

    def test_transitive_duplicate_and_text_links(self):
        recs, tokens, images = self.inputs()
        links = assign(recs, tokens, images)
        self.assertEqual(len(links), 2)
        self.assertEqual(len({r["group"] for r in recs[:4]}), 1)
        self.assertEqual(len({r["partition"] for r in recs}), 3)

    def test_insufficient_components(self):
        recs, tokens, images = self.inputs()
        with self.assertRaises(ValueError):
            assign(recs[:4], tokens[:4], images[:4])

    def test_identical_bytes(self):
        recs, tokens, images = self.inputs()
        recs[1]["sha256"]["images/1.png"] = "0"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            assign(recs, tokens, images)

    def test_bad_generation_parameters(self):
        for args in ((False, 1), (-1, 1), (0, 0), (0, 9)):
            with self.assertRaises(ValueError):
                next(payloads(*args))


class ScoreTests(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.items = []
        for i, word in enumerate(["ALPHA", "BETA", "GAMMA"]):
            path = self.root / f"{i}.png"
            Image.new("L", (7, 7), color=i * 80).save(path)
            self.items.append(
                dict(
                    image=path.name,
                    group=str(i),
                    id=str(i),
                    partition="train" if i == 0 else "test",
                    text=word,
                )
            )
        self.data = dict(
            schema="licensed-crops-v1",
            authorized=True,
            source="mock",
            version="1",
            license="test",
            items=self.items,
        )
        self.guesses = [dict(id="1", text="BETA"), dict(id="2", text="GAMA")]

    def score(self):
        ref, out = self.root / "ref.json", self.root / "out.json"
        ref.write_bytes(json.dumps(self.data).encode())
        out.write_bytes(json.dumps(self.guesses).encode())
        return evaluate(ref, out)

    def test_micro_cer(self):
        self.assertEqual(edits("", "ABC"), 3)
        self.assertEqual(edits("AA", "BX"), 2)
        self.assertEqual(
            self.score(),
            dict(samples=2, characters=9, edits=1, exact_match=0.5, cer=1 / 9),
        )

    def test_unauthorized(self):
        self.data["authorized"] = False
        with self.assertRaises(ValueError):
            self.score()

    def test_group_leak(self):
        self.items[1]["group"] = "0"
        with self.assertRaisesRegex(ValueError, "leak"):
            self.score()

    def test_duplicate_pixels(self):
        self.items[1]["image"] = "0.png"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.score()

    def test_missing_prediction(self):
        self.guesses.pop()
        with self.assertRaisesRegex(ValueError, "exactly"):
            self.score()

    def test_external_path(self):
        self.items[1]["image"] = "../bad.png"
        with self.assertRaisesRegex(ValueError, "relative"):
            self.score()
