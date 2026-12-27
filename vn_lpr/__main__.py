"""Local dataset commands. No network integration."""

import argparse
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
    cli = argparse.ArgumentParser(prog="vn-lpr")
    commands = cli.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="write a fresh synthetic dataset")
    generate.add_argument("--weights", type=Path, help="gallery JSON weight vectors")
    generate.add_argument("folder", type=Path)
    generate.add_argument("--seed", type=int, default=42173)
    generate.add_argument(
        "--count", type=int, help="native primary image count, one global split"
    )
    preview = commands.add_parser(
        "preview", help="sample a native dataset into a separate directory"
    )
    preview.add_argument("folder", type=Path)
    preview.add_argument("output", type=Path)
    preview.add_argument("--seed", type=int, default=42)
    preview.add_argument("--limit", type=int, default=16)
    preview.add_argument("--format", choices=("html", "sheet", "both"), default="both")
    generate.add_argument("--families", type=int, default=1)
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
    args = cli.parse_args()
    try:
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
