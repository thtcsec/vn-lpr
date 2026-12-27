"""Properties of the native-v2 planner and the indexed MAE gate."""

from pathlib import Path
from unittest import TestCase
from tempfile import TemporaryDirectory
import json
from hashlib import sha256
from collections import defaultdict
from hypothesis import given, settings, strategies as st
from vn_lpr.study import build, validate
from vn_lpr.groups import candidates, np
from vn_lpr.sampling import schedule, options
from vn_lpr.packs import catalog, BUILTIN
from vn_lpr.doctor import diagnose
from PIL import Image


class Engineering(TestCase):
    @given(st.integers(0, 2**63 - 1), st.integers(1, 256))
    @settings(max_examples=25, deadline=None)
    def test_plan(self, seed, n):
        a = schedule(seed, n)
        b = schedule(seed, n, {"difficulty": [0, 1, 0, 0]})
        self.assertEqual(len(a), (n + 1) // 2)
        self.assertEqual([r[:3] + r[4:] for r in a], [r[:3] + r[4:] for r in b])
        self.assertTrue(all(r[3] == 1 for r in b))
        self.assertEqual(len(set(r[2] for r in a)), min(24, len(a)))
        self.assertEqual(a, schedule(seed, n))

    @given(st.lists(st.integers(0, 255), min_size=2, max_size=40))
    @settings(deadline=None, max_examples=32)
    def test_index(self, values):
        t = [np.full((2, 2), v, dtype="f") for v in values]

        def matches(indexed):
            return {
                (i, j)
                for i, neighbors in enumerate(candidates(t, indexed))
                for j in neighbors
                if np.abs(t[i] - t[j]).mean() <= 5
            }

        self.assertEqual(matches(False), matches(True))

    def test_dimensions(self):
        seen = defaultdict(set)
        for _, _, idx, tier, _, _ in schedule(57, 32):
            seen[BUILTIN[idx]["mount"]].add(tier)
        self.assertEqual([len(s) for s in seen.values()], [4, 4, 4])
        for bad in ({"font": [False, 2, 1]}, {"mount": [0] * 3}, {"unknown": [1]}):
            with self.assertRaises(ValueError):
                options(bad)
        self.assertTrue(diagnose(Path.cwd())["compatible"])

    def test_pack(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "sample.png"
            Image.new("RGB", (512, 384), "black").save(file)
            row = dict(
                BUILTIN[0],
                id="fixture",
                file=file.name,
                sha256=sha256(file.read_bytes()).hexdigest(),
            )
            cfg = dict(
                schema="scene-pack-v1",
                source="fixture",
                license="MIT",
                authorized=True,
                synthetic=True,
                scenes=[row],
            )
            path = root / "pack.json"
            path.write_text(json.dumps(cfg))
            self.assertEqual(len(catalog(path)[0]), 1)
            seed = next(
                i
                for i in range(512)
                if schedule(i, 2, {"mount": [1, 0, 0]}, [row])[0][2] == 24
            )
            target = root / "run"
            report = build(
                target, seed, count=2, sampling={"mount": [1, 0, 0]}, pack=path
            )
            self.assertFalse(report["quality"]["has_three_splits"])
            self.assertEqual(validate(target, pack=path), report)
            with self.assertRaises(ValueError):
                validate(target)
            for bad in [
                dict(cfg, authorized=False),
                dict(cfg, license="unknown"),
                dict(cfg, scenes=[row, dict(row, id="other")]),
                dict(cfg, scenes=[dict(row, file="../sample.png")]),
                dict(cfg, scenes=[dict(row, sha256="0" * 64)]),
            ]:
                path.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    catalog(path)

    def test_workers(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = build(root / "one", seed=707, count=4)
            b = build(root / "two", seed=707, count=4, workers=2)
            self.assertEqual(a, b)
            for f in (root / "one").rglob("*"):
                if f.is_file():
                    self.assertEqual(
                        f.read_bytes(),
                        (root / "two" / f.relative_to(root / "one")).read_bytes(),
                    )

    def test_exchange_covers_compatible_mounts(self):
        from vn_lpr.groups import stratify
        from vn_lpr.profiles import TIERS

        rows = []
        for job, slot, scene, tier, font, lights in schedule(914602, 256):
            item = BUILTIN[scene]
            for light in lights:
                rows.append(
                    dict(
                        parent=str(scene),
                        layout=job[1],
                        profile=("day", "night")[light],
                        lineage=item,
                        settings=dict(
                            mount=item["mount"],
                            typeface=font,
                            difficulty=TIERS[tier],
                            vehicle="motorcycle" if slot < 4 else "car",
                        ),
                    )
                )
        stratify(rows, str)
        for part in ("train", "validation", "test"):
            self.assertEqual(
                {r["settings"]["mount"] for r in rows if r["partition"] == part},
                {"tail", "recess", "grille"},
            )
        self.assertEqual(len({(r["parent"], r["partition"]) for r in rows}), 24)
