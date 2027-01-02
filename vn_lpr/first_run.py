"""First-run orchestration. The native builder owns validation."""

import json
import secrets
import shlex
import sys
import webbrowser
from html import escape
from itertools import count
from pathlib import Path
from time import perf_counter
from .safety import check_path


def configure(commands):
    run = commands.add_parser(
        "run",
        help="generate, validate and inspect a dataset",
        description="Build and replay a synthetic dataset. Defaults: traffic, one CPU worker, 392x298 images.",
        epilog='Example: vn-lpr run --count 16 --seed 42 --output "my studies"',
    )
    from .sampling import typography_option

    typography_option(run)
    run.add_argument(
        "--count", type=int, default=64, help="images, 1..256 (default 64)"
    )
    run.add_argument(
        "--seed", type=int, help="0..9223372036854775807 (default random, recorded)"
    )
    run.add_argument(
        "--output",
        type=Path,
        default=Path("outputs"),
        help="parent of a new run-NNN (default ./outputs)",
    )
    run.add_argument(
        "--interactive", action="store_true", help="confirm settings in a terminal"
    )
    run.add_argument(
        "--workers", type=int, choices=[1, 2], default=1, help="CPU workers (default 1)"
    )
    run.add_argument(
        "--profile",
        choices=["traffic", "stationary"],
        default="traffic",
        help="scene library (default traffic)",
    )
    run.add_argument(
        "--resolution",
        choices=["392x298", "343x264", "294x230"],
        help="traffic only (default 392x298)",
    )
    run.add_argument(
        "--vehicles",
        help="traffic weights 0..100, scooter,motorcycle,car,van,truck (default 2,2,2,1,1)",
    )
    view = run.add_mutually_exclusive_group()
    view.add_argument(
        "--open",
        action="store_true",
        help="open index.html after success (default off)",
    )
    view.add_argument(
        "--no-preview",
        action="store_true",
        help="skip the gallery (default up to 16 images)",
    )


def choose(label, default, options):
    while True:
        for i, option in enumerate(options, 1):
            print(f"  {i}. {option}")
        answer = input(
            f"{label} [{default}] (Enter keeps current, q cancels): "
        ).strip()
        if not answer:
            return default
        if answer.lower() == "q":
            raise KeyboardInterrupt
        for i, option in enumerate(options, 1):
            if answer == str(i):
                return option
        print("Enter a listed number.")


def settings(args):
    if not 1 <= args.count <= 256:
        raise ValueError("--count must be 1..256")
    if args.seed is None:
        args.seed = secrets.randbits(63)
    if not 0 <= args.seed < 2**63:
        raise ValueError("--seed must be a nonnegative 63-bit integer")
    if args.interactive:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise ValueError(
                "--interactive requires a terminal. Use --count and --seed instead."
            )
        args.count = choose("Images", args.count, [16, 64, 128, 256])
        current = "skip" if args.no_preview else "open" if args.open else "save"
        view = choose("Gallery", current, ["save", "open", "skip"])
        args.no_preview, args.open = view == "skip", view == "open"
        args.profile = choose("Scenes", args.profile, ["traffic", "stationary"])
        args.workers = choose("Workers", args.workers, [1, 2])
    if args.profile == "stationary" and (
        args.vehicles is not None or args.resolution is not None
    ):
        raise ValueError("--vehicles and --resolution require --profile traffic")
    config = dict(
        count=args.count,
        seed=args.seed,
        workers=args.workers,
        profile=args.profile,
        typography=args.typography or "balanced-v1",
        resolution=args.resolution or "392x298",
        preview_limit=0 if args.no_preview else min(16, args.count),
    )
    if args.profile == "traffic":
        from .road import options

        config["vehicles"] = "2,2,2,1,1" if args.vehicles is None else args.vehicles
        config["road"] = options("all", config["vehicles"], config["resolution"])[0]
    print("Settings:", json.dumps(config), flush=True)
    if args.interactive:
        cmd = [
            "vn-lpr",
            "run",
            "--count",
            str(args.count),
            "--seed",
            str(args.seed),
            "--output=" + str(args.output),
        ]
        cmd.extend(["--typography", config["typography"]])
        cmd.extend(["--profile", args.profile, "--workers", str(args.workers)])
        if args.profile == "traffic":
            cmd.extend(
                ["--resolution", config["resolution"], "--vehicles", config["vehicles"]]
            )
        if args.open or args.no_preview:
            cmd.append("--open" if args.open else "--no-preview")
        print("Repeat (sh):", shlex.join(cmd))
        if input("Generate now? [Y/n] ").strip().lower() not in ("", "y", "yes"):
            raise KeyboardInterrupt
    return config


def reserve(root):
    if ".." in root.parts:
        raise ValueError("use an output path without '..'")
    check_path(root)
    root = root.absolute()
    check_path(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    for number in count(1):
        folder = root / f"run-{number:03d}"
        try:
            folder.mkdir(mode=0o700)
        except FileExistsError:
            continue
        check_path(folder)
        return folder


def write(folder, name, text):
    check_path(folder)
    with (folder / name).open("x", encoding="utf-8") as out:
        out.write(text)


def report(folder, config, quality):
    links = ["summary.json", "dataset/manifest.json"] + [
        f"dataset/{part}/"
        for part in ("images", "masks", "ocr", "detection", "yolo", "metadata")
    ]
    gallery = ""
    if config["preview_limit"]:
        links += [
            "preview/preview.html",
            "preview/gallery.png",
            "preview/selection.json",
        ]
        gallery = '<a href="preview/preview.html">Inspect character boxes<img src="preview/gallery.png" alt="Synthetic sample gallery"></a>'
    nav = " ".join(f'<a href="{link}">{link}</a>' for link in links)
    text = json.dumps(
        dict(validation="passed", config=config, quality=quality),
        indent=2,
        sort_keys=True,
    )
    write(folder, "summary.json", text + "\n")
    stats = {
        key: quality[key]
        for key in (
            "splits",
            "layouts",
            "profiles",
            "glyphs",
            "partial",
            "exact_duplicates",
        )
        if key in quality
    }
    write(
        folder,
        "index.html",
        f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>VN-LPR research run</title>
<style>body{{font:16px system-ui;margin:3vw auto;max-width:1050px;padding:1em;color:#123}}
a{{color:#066;display:inline-block;margin:0 1em .6em 0}}img{{display:block;width:100%;margin-top:1em}}
pre{{white-space:pre-wrap;background:#eef5f5;padding:1em}}</style>
<h1>VN-LPR · {quality["images"]} synthetic images</h1>
<p>Replay validation passed · Seed {config["seed"]} · {escape(config["profile"])} · {escape(config["resolution"])}</p>
<nav>{nav}</nav>{gallery}<h2>Dataset statistics</h2><pre>{escape(json.dumps(stats, indent=2))}</pre>""",
    )


def execute(args):
    from .study import build
    from .preview import preview

    config = settings(args)
    folder = reserve(args.output)
    dataset = folder / "dataset"
    start = perf_counter()

    def stage(message):
        print(f"[{perf_counter() - start:.1f}s] {message}", flush=True)

    stage(f"Generating and replay-validating in {folder}")
    quality = build(
        dataset,
        seed=args.seed,
        count=args.count,
        workers=args.workers,
        road=config.get("road"),
        typography=None if config["typography"] == "original" else config["typography"],
    )
    stage("Validation passed")
    if config["preview_limit"]:
        stage("Creating preview")
        preview(dataset, folder / "preview", args.seed, config["preview_limit"], "both")
    from .study import unchanged

    unchanged(dataset, quality["manifest_sha256"])
    report(folder, config, quality)
    index = folder / "index.html"
    stage(
        f"Generated {quality['images']} images | seed {args.seed} | validation passed"
    )
    print(f"Output: {folder}\nImages: {dataset / 'images'}\nIndex: {index}")
    if args.open:
        try:
            if webbrowser.open(index.as_uri()):
                return
        except (webbrowser.Error, OSError):
            pass
        print("Browser unavailable. Open the index above manually.", file=sys.stderr)
