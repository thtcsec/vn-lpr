import io
import json
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from vn_lpr.__main__ import main


class FirstRun(unittest.TestCase):
    def cli(self, *args, status=0, terminal=False, answers=()):
        output = io.StringIO()
        with (
            patch.object(sys, "argv", ["vn-lpr", *args]),
            redirect_stdout(output),
            redirect_stderr(io.StringIO()),
            patch.object(sys, "stdin", io.StringIO()),
            patch.object(sys.stdin, "isatty", return_value=terminal),
            patch.object(output, "isatty", return_value=terminal),
            patch("builtins.input", side_effect=answers),
        ):
            try:
                main()
            except SystemExit as e:
                self.assertEqual(status, e.code)
            else:
                self.assertEqual(status, 0)
        return output.getvalue()

    def test_help(self):
        self.assertEqual(self.cli(), self.cli("help"))
        self.assertEqual(self.cli(), self.cli("--help"))
        for command in ("run", "generate", "validate", "preview"):
            self.assertEqual(self.cli("help", command), self.cli(command, "--help"))
        self.assertIn(version("vn-lpr"), self.cli("--version"))

    def test_profiles(self):
        with TemporaryDirectory() as temp:
            args = ("run", "--count", "2", "--output", temp, "--no-preview")
            self.cli(
                *args, "--profile", "stationary", "--resolution", "294x230", status=1
            )
            self.cli(*args, "--vehicles", "0,0,0,0,0", status=1)
            self.cli(*args, "--vehicles", "1,0,0,0,0", "--resolution", "294x230")
            data = json.loads((Path(temp) / "run-001/summary.json").read_bytes())
            self.assertEqual(data["config"]["profile"], "traffic")
            self.cli(*args, "--profile", "stationary")
            self.assertTrue((Path(temp) / "run-002/index.html").exists())

    def test_cancel(self):
        with TemporaryDirectory() as temp:
            dest = Path(temp) / "absent"
            cmd = ("run", "--output", str(dest))
            self.cli(*cmd, "--no-preview", "--open", status=2)
            self.cli(*cmd, "--count", "257", status=1)
            self.cli(*cmd, "--seed", "-1", status=1)
            self.cli(*cmd, "--interactive", status=1)
            for answer, code in (
                ("q", 130),
                (EOFError(), 1),
                (KeyboardInterrupt(), 130),
            ):
                self.cli(
                    *cmd, "--interactive", status=code, terminal=True, answers=[answer]
                )
            self.assertFalse(dest.exists())

    @patch("webbrowser.open", return_value=True)
    def test_repeated(self, browser):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "my runs"
            args = ("run", "--count", "2", "--output", str(root))
            self.cli(*args)
            browser.assert_not_called()
            one = root / "run-001"
            data = json.loads((one / "summary.json").read_bytes())
            self.assertEqual(
                len(json.loads((one / "preview/selection.json").read_bytes())["ids"]), 2
            )
            self.assertEqual(data["quality"]["images"], 2)
            self.assertTrue((one / "preview/gallery.png").is_file())
            self.assertFalse((one / "dataset/preview").exists())
            args += ("--seed", str(data["config"]["seed"]))
            self.cli(*args, "--no-preview")
            two = root / "run-002"
            self.assertFalse((two / "preview").exists())
            self.assertEqual(
                (one / "dataset/manifest.json").read_bytes(),
                (two / "dataset/manifest.json").read_bytes(),
            )
            self.assertNotIn(
                "preview/", (two / "index.html").read_text(encoding="utf8")
            )
            out = self.cli(
                *args,
                "--interactive",
                "--open",
                terminal=True,
                answers=["bad", "", "", "", "", "y"],
            )
            self.assertIn("vn-lpr run", out)
            browser.assert_called_once_with((root / "run-003/index.html").as_uri())
