"""Local dataset commands. No network integration."""

import argparse
import csv
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter


import sys


def benchmark(calibrated=False):
    from .study import build

    reference = None
    times = []
    with TemporaryDirectory() as temp:
        for i in range(3):
            start = perf_counter()
            result = build(Path(temp) / str(i), calibrated=calibrated)
            times.append(perf_counter() - start)
            if i and result != reference:
                raise ValueError("replay mismatch")
            reference = result
    return dict(
        seconds=times,
        samples_per_run=result["images"],
        median_samples_per_second=result["images"] / median(times),
        manifest_sha256=result["manifest_sha256"],
    )


def main():
    from importlib.metadata import PackageNotFoundError, version
    from .first_run import configure, execute

    try:
        installed = version("vn-lpr")
    except PackageNotFoundError:
        from . import __version__ as installed
    cli = argparse.ArgumentParser(
        prog="vn-lpr",
        description="Generate and validate fictional Vietnamese plate research crops offline.",
        epilog="Start with vn-lpr run. For command help use vn-lpr help run.",
    )
    cli.add_argument("--version", action="version", version=f"vn-lpr {installed}")
    commands = cli.add_subparsers(dest="command", required=True)
    configure(commands)
    generate = commands.add_parser("generate", help="write a fresh synthetic dataset")
    generate.add_argument(
        "--preflight",
        action="store_true",
        help="check resource estimates without writing",
    )
    generate.add_argument(
        "--workers",
        type=int,
        choices=[1, 2],
        default=1,
        help="native render workers (default 1)",
    )
    generate.add_argument("--weights", type=Path, help="gallery JSON weight vectors")
    generate.add_argument("folder", type=Path, help="new dataset directory")
    generate.add_argument(
        "--seed",
        type=int,
        default=42173,
        help="nonnegative 63-bit seed (default 42173)",
    )
    generate.add_argument(
        "--count", type=int, help="native image count 1..256 (omit for legacy fixture)"
    )
    preview = commands.add_parser(
        "preview", help="sample a native dataset into a separate directory"
    )
    preview.add_argument("folder", type=Path)
    preview.add_argument("output", type=Path)
    preview.add_argument(
        "--seed", type=int, default=42, help="nonnegative sample seed (default 42)"
    )
    preview.add_argument(
        "--limit", type=int, default=16, help="sample limit 1..64 (default 16)"
    )
    preview.add_argument(
        "--format",
        choices=("html", "sheet", "both"),
        default="both",
        help="preview files (default both)",
    )
    generate.add_argument(
        "--families", type=int, default=1, help="fixture families 1..8 (default 1)"
    )
    generate.add_argument(
        "--vehicles", help="relative weights for scooter,motorcycle,car,van,truck"
    )
    generate.add_argument("--resolution", choices=["392x298", "343x264", "294x230"])
    mode = generate.add_mutually_exclusive_group()
    mode.add_argument(
        "--traffic-set",
        metavar="IDS",
        help="traffic-v3: all or comma-separated atlas ids 0..7, requires --count",
    )
    mode.add_argument(
        "--primary",
        dest="pilot",
        action="store_const",
        const="context",
        help="16 structurally checked synthetic vehicle crops",
    )
    mode.add_argument(
        "--primary-control",
        dest="pilot",
        action="store_const",
        const="procedural",
        help="paired procedural background control",
    )
    mode.add_argument(
        "--control", action="store_true", help="same parents without calibration"
    )
    mode.add_argument(
        "--calibrated",
        action="store_true",
        help="48 locally calibrated synthetic crops",
    )
    mode.add_argument(
        "--domain",
        action="store_true",
        help="48 paired vehicle and transcript stress cases",
    )
    mode.add_argument(
        "--gallery",
        action="store_true",
        help="48 paired crops at four difficulty levels",
    )
    mode.add_argument(
        "--traffic",
        action="store_true",
        help="experimental 24-image traffic pilot (one worker)",
    )
    validation = commands.add_parser("validate", help="check a dataset, default replay")
    validation.add_argument("folder", type=Path)
    validation.add_argument(
        "--mode", choices=["quick", "full", "replay"], default="replay"
    )
    commands.add_parser("benchmark", help="three local CPU trials").add_argument(
        "--calibrated", action="store_true"
    )
    score = commands.add_parser(
        "score",
        help="score synthetic or independently licensed references and predictions",
    )
    score.add_argument("manifest", type=Path)
    score.add_argument("predictions", type=Path)
    adapter = commands.add_parser(
        "vnlp", help="audit and convert an authorized local crop CSV"
    )
    adapter.add_argument("table", type=Path)
    adapter.add_argument("output", type=Path)
    for field in ("source", "version", "license"):
        adapter.add_argument("--" + field, required=True)
    adapter.add_argument("--authorized", action="store_true", required=True)
    commands.add_parser("doctor", help="check installed environment").add_argument(
        "folder", nargs="?", type=Path, default=Path.cwd()
    )
    commands.add_parser(
        "report", help="summarize fully checked native-v2 data"
    ).add_argument("folder", type=Path)
    from .sampling import typography_option

    typography_option(generate)
    generate.add_argument("--sampling", type=Path, help="JSON research weights")
    generate.add_argument("--progress", action="store_true")
    for command in (generate, validation, score):
        command.add_argument(
            "--pack", type=Path, help="authorized local synthetic scene pack"
        )
    generate.epilog = "Example: vn-lpr generate study --count 16 --seed 42"
    preview.epilog = "Example: vn-lpr preview study gallery --limit 8"
    commands.choices["validate"].epilog = "Example: vn-lpr validate study"
    argv = sys.argv[1:]
    if not argv or argv == ["help"]:
        cli.print_help()
        return
    if argv[0] == "help":
        if len(argv) != 2 or argv[1] not in commands.choices:
            cli.error("use help followed by one command name")
        commands.choices[argv[1]].print_help()
        return
    args = cli.parse_args(argv)
    try:
        if args.command == "run":
            execute(args)
            return
        if args.command == "doctor":
            from .doctor import diagnose

            info = diagnose(args.folder)
            print(json.dumps(info, indent=2))
            cli.exit(0 if info["compatible"] else 1)
        from .study import build, validate, sample_count
        from .safety import estimate, preflight, load
        from .evaluate import evaluate
        from .vnlp import convert

        if args.command == "report":
            from .quality import summary

            data = validate(args.folder, "full")
            if "quality" not in data:
                raise ValueError("report requires native-v2")
            print(summary(data))
            return
        if args.command == "generate":
            mode = args.typography
            if args.count is None or args.traffic:
                if mode:
                    raise ValueError("--typography requires native --count")
            elif mode is None:
                mode = "balanced-v1"
            road = None
            if args.traffic_set is not None:
                from .road import options as road_options

                if args.count is None or args.pack or args.sampling:
                    raise ValueError(
                        "use --traffic-set with --count and bundled packs only"
                    )
                road = road_options(
                    args.traffic_set,
                    "2,2,2,1,1" if args.vehicles is None else args.vehicles,
                    args.resolution or "392x298",
                )[0]
            elif args.vehicles is not None or args.resolution:
                raise ValueError("use --traffic-set for vehicle weights or resolution")
            if args.traffic:
                if (
                    args.count not in (None, 24)
                    or args.pack
                    or args.sampling
                    or args.workers != 1
                ):
                    raise ValueError(
                        "--traffic requires 24 images, one worker and bundled settings"
                    )
                args.count = 24
            if args.count is None and (args.workers != 1 or args.pack or args.sampling):
                raise ValueError("use --count with --workers, --pack or --sampling")
            opts = None
            if args.sampling:
                from .sampling import options

                opts = options(load(args.sampling, 16384))
            legacy = args.gallery or args.domain or args.calibrated or args.control
            if args.count is not None and (
                legacy
                or args.pilot == "procedural"
                or args.weights
                or args.families != 1
            ):
                raise ValueError(
                    "--count requires primary rendering with one family and no weights"
                )
            if not 0 <= args.seed < 2**63 or (
                args.families != 1 and (legacy or args.pilot)
            ):
                raise ValueError("check seed and family count")
            plan = preflight(
                args.folder,
                estimate(
                    sample_count(args.families, legacy, args.pilot, args.count),
                    workers=args.workers,
                ),
            )
            if args.preflight:
                print(json.dumps(plan))
                return
            print(f"Preflight {plan}. Reduce --count if needed.", file=sys.stderr)
            result = build(
                args.folder,
                args.seed,
                args.families,
                args.gallery,
                load(args.weights, 16384) if args.weights else None,
                domain=args.domain,
                calibrated=args.calibrated,
                control=args.control,
                pilot=args.pilot,
                count=args.count,
                traffic=args.traffic,
                road=road,
                typography=None if mode == "original" else mode,
                pack=args.pack,
                sampling=opts,
                workers=args.workers,
                progress=(
                    lambda i: print(
                        f"Rendered {i}/{plan['images']}", file=sys.stderr, flush=True
                    )
                )
                if args.progress
                else None,
            )
        elif args.command == "preview":
            from .preview import preview as make_preview

            result = make_preview(
                args.folder, args.output, args.seed, args.limit, args.format
            )
        elif args.command == "validate":
            result = validate(args.folder, args.mode, pack=args.pack)
        elif args.command == "benchmark":
            result = benchmark(args.calibrated)
        elif args.command == "vnlp":
            result = convert(
                args.table,
                args.output,
                source=args.source,
                version=args.version,
                license=args.license,
                authorized=args.authorized,
            )
        else:
            result = evaluate(args.manifest, args.predictions, pack=args.pack)
    except EOFError:
        cli.exit(1, "Input closed. Run cancelled.\n")
    except KeyboardInterrupt:
        cli.exit(130, "Interrupted. Inspect the destination before retrying.\n")
    except MemoryError:
        cli.exit(1, "Insufficient memory. Reduce the workload.\n")
    except (
        AttributeError,
        ArithmeticError,
        RuntimeError,
        ValueError,
        OSError,
        KeyError,
        TypeError,
        IndexError,
        csv.Error,
    ) as exc:
        if args.command in ("score", "vnlp"):
            cli.exit(
                1,
                "Invalid external dataset, authorization or predictions. Check docs/SCHEMAS.md.\n",
            )
        cli.exit(1, f"Dataset error: {exc}\n")
    print(json.dumps(result, sort_keys=True, indent=2))
    if result.get("converted") is False:
        cli.exit(1, "Conversion blocked. Resolve reported issues.\n")


if __name__ == "__main__":
    main()
