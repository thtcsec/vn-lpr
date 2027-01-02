"""Benign synthetic negative fixtures only."""

import json
from pathlib import Path
import tempfile
from unittest import TestCase, mock

from PIL import Image
from vn_lpr import safety as safe
from vn_lpr.study import build, validate, encode, digest
from vn_lpr.preview import preview
from vn_lpr.evaluate import crop_key, evaluate
from vn_lpr.vnlp import convert


class Safety(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "data"

    def test_handle_and_path_clocks(self):
        path = self.root / "clock.txt"
        path.write_bytes(b"test")
        original = safe.os.fstat

        def snapshot(fd, offset):
            info = original(fd)
            return mock.Mock(st_size=info.st_size, st_mtime_ns=info.st_mtime_ns,
                             st_ctime_ns=info.st_ctime_ns + offset,
                             st_dev=info.st_dev, st_ino=info.st_ino)

        with mock.patch.object(safe.os, "fstat", side_effect=lambda fd: snapshot(fd, 10)):
            self.assertEqual(safe.read(path), b"test")
        offsets = iter([10, 11])
        with mock.patch.object(safe.os, "fstat", side_effect=lambda fd: snapshot(fd, next(offsets))):
            with self.assertRaisesRegex(ValueError, "changed"):
                safe.read(path)

    def test_capacity_and_interruption(self):
        with mock.patch("vn_lpr.study.scene") as render:
            for n in (257, 2**63, True):
                with self.assertRaises(ValueError):
                    build(self.data, count=n)
            with mock.patch("shutil.disk_usage", return_value=mock.Mock(free=0)):
                with self.assertRaises(OSError):
                    build(self.data, count=8)
            with mock.patch("vn_lpr.safety.available_memory", return_value=0):
                with self.assertRaises(ValueError):
                    build(self.data, count=1)
            render.assert_not_called()
            render.side_effect = KeyboardInterrupt()
            with self.assertRaises(KeyboardInterrupt):
                build(self.data, count=2)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_no_replace(self):
        with self.assertRaises(OSError):
            with safe.staged(self.data, safe.estimate(1)) as stage:
                (stage / "new").write_text("new")
                self.data.mkdir()
        self.assertEqual(list(self.data.iterdir()), [])
        with mock.patch("vn_lpr.safety.publish", side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                build(self.root / "denied", count=1)
        self.assertFalse((self.root / "denied").exists())

    def test_links(self):
        self.data.mkdir()
        link = self.root / "link"
        try:
            link.symlink_to(self.data, target_is_directory=True)
        except OSError:
            self.skipTest("symlink privilege unavailable")
        with self.assertRaises(ValueError):
            build(link / "unsafe", count=1)
        self.assertEqual(list(self.data.iterdir()), [])

    def test_reparse_flag(self):
        info = mock.Mock(st_mode=0, st_file_attributes=1024)
        with (
            mock.patch.object(Path, "lstat", return_value=info),
            self.assertRaises(ValueError),
        ):
            safe.check_path(self.data)

    def test_bounds(self):
        for raw in (
            b'{"x":1,"x":2}',
            b"NaN",
            b"1e309",
            b"[" * 1500 + b"]" * 1500,
            b"{",
        ):
            with self.assertRaises(ValueError):
                safe.parse(raw)
        for path in (
            "../file.png",
            "/tmp/file.png",
            "C:/x.png",
            "x:ads",
            "sub\\bad",
            "con.png",
        ):
            with self.assertRaises(ValueError):
                safe.relative(self.root, path)
        f = self.root / "img.png"
        Image.new("L", (10, 10)).save(f, format="JPEG")
        with self.assertRaises(ValueError):
            crop_key(self.root, "img.png")
        Image.new("L", (4097, 2)).save(f)
        with self.assertRaises(ValueError):
            safe.decode(f)
        Image.new("L", (16, 16)).save(f)
        with (
            mock.patch.object(Image, "MAX_IMAGE_PIXELS", 32),
            self.assertRaises(ValueError),
        ):
            safe.decode(f)
        with self.assertRaises(ValueError):
            safe.rows([{}] * (safe.MAX_ROWS + 1))
        with self.assertRaises(ValueError):
            preview(self.data, self.root / "p", 1, 65, "both")

    def test_external_bounds(self):
        self.data.write_bytes(b"{}")
        guesses = self.root / "pred.json"
        guesses.write_bytes(b" " * (safe.MAX_TEXT + 1))
        with self.assertRaisesRegex(ValueError, "regular input"):
            evaluate(self.data, guesses)
        table = self.root / "table.csv"
        table.write_text("id,image,text,partition\n" + '1,"unterminated')
        import csv

        with self.assertRaises(csv.Error):
            convert(
                table,
                self.root / "out.json",
                source="local",
                version="1",
                license="fixture",
                authorized=True,
            )
        self.assertFalse((self.root / "out.json").exists())

    def test_modes(self):
        build(self.data, count=5)
        with mock.patch(
            "vn_lpr.study.scene", side_effect=AssertionError("unexpected replay")
        ):
            for mode in ("quick", "full"):
                self.assertEqual(validate(self.data, mode)["validation"], mode)
            preview(self.data, self.root / "preview", 1, 1, "both")
        with self.assertRaises(ValueError):
            validate(self.data, "unknown")
        path = self.data / "manifest.json"
        m = json.loads(path.read_bytes())
        rec = m["records"][0]
        rel = f"yolo/{rec['id']}.txt"
        bad = b"0 nan 0 0 0\n"
        (self.data / rel).write_bytes(bad)
        with self.assertRaises(ValueError):
            validate(self.data, "quick")
        rec["sha256"][rel] = digest(bad)
        (self.data / "metadata" / (rec["id"] + ".json")).write_bytes(encode(rec))
        path.write_bytes(encode(m))
        validate(self.data, "quick")
        for mode in ("full", "replay"):
            with self.assertRaises(ValueError):
                validate(self.data, mode)

    def test_escaped_preview_and_group(self):
        build(self.data, count=6)
        path = self.data / "manifest.json"
        m = json.loads(path.read_bytes())
        r = m["records"][0]
        r["lineage"]["scene"] = "<script>"
        r["partition"] = "test" if r["partition"] != "test" else "train"
        (self.data / "metadata" / (r["id"] + ".json")).write_bytes(encode(r))
        path.write_bytes(encode(m))
        preview(self.data, self.root / "view", 1, 6, "html")
        self.assertNotIn(
            "<script>", (self.root / "view/preview.html").read_text(encoding="utf8")
        )
        with self.assertRaises(ValueError):
            validate(self.data, "full")

    def test_runtime_and_preview_cap(self):
        with self.assertRaises(ValueError):
            preview(self.data, self.root / "output", 1, 65, "html")
        build(self.data, count=1)
        meta = safe.load(self.data / "manifest.json")["runtime"]
        self.assertEqual(len(meta["assets"]), 6)
        self.assertEqual(meta["recipe_revision"], "safety-v1")
        self.assertEqual(meta["dependencies"]["Pillow"], "13.1.0")
        self.assertTrue(meta["system"])

    def test_changed_after_inventory(self):
        build(self.data, count=2)
        import vn_lpr.preview as module

        original = module.select

        def mutate(records, seed, limit):
            path = next((self.data / "detection").glob("*.json"))
            path.write_bytes(b'{"boxes":[]}')
            return original(records, seed, limit)

        with (
            mock.patch.object(module, "select", mutate),
            self.assertRaisesRegex(ValueError, "changed"),
        ):
            preview(self.data, self.root / "stale", 1, 2, "html")
        self.assertFalse((self.root / "stale").exists())

    def test_changed_before_full_returns(self):
        build(self.data, count=1)
        from vn_lpr.groups import assign

        def mutate(*args, **kwargs):
            next((self.data / "metadata").glob("*.json")).write_bytes(b"{}")
            return assign(*args, **kwargs)

        with (
            mock.patch("vn_lpr.study.assign", mutate),
            self.assertRaisesRegex(ValueError, "metadata"),
        ):
            validate(self.data, "full")
