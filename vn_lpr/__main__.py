"""Local dataset commands. No network integration."""

import argparse
import sys
import csv
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from .study import build, validate
from .evaluate import evaluate
from .vnlp import convert


def benchmark(calibrated=False):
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
    generate.add_argument("--weights", type=Path, help="gallery JSON weight vectors")
    generate.add_argument("folder", type=Path, help="new dataset directory")
    generate.add_argument(
        "--seed",
        type=int,
        default=42173,
        help="nonnegative 63-bit seed (default 42173)",
    )
    generate.add_argument(
        "--count",
        type=int,
        help="positive native image count (omit for legacy fixture)",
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
        "--limit", type=int, default=16, help="positive sample limit (default 16)"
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
    mode = generate.add_mutually_exclusive_group()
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
    commands.add_parser("validate", help="replay, check and summarize").add_argument(
        "folder", type=Path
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
        if args.command == "generate":
            result = build(
                args.folder,
                args.seed,
                args.families,
                args.gallery,
                json.loads(args.weights.read_bytes()) if args.weights else None,
                domain=args.domain,
                calibrated=args.calibrated,
                control=args.control,
                pilot=args.pilot,
                count=args.count,
            )
        elif args.command == "preview":
            from .preview import preview as make_preview

            result = make_preview(
                args.folder, args.output, args.seed, args.limit, args.format
            )
        elif args.command == "validate":
            result = validate(args.folder)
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
            result = evaluate(args.manifest, args.predictions)
    except EOFError:
        cli.exit(1, "Input closed. Run cancelled.\n")
    except KeyboardInterrupt:
        cli.exit(130, "Cancelled. Incomplete runs have no finished index.\n")
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        IndexError,
        OverflowError,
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
