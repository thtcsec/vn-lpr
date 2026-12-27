"""Local dataset commands. No network integration."""

import argparse
import csv
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from .study import build, validate, sample_count
from .safety import estimate, preflight, load
import sys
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
    generate.add_argument(
        "--preflight",
        action="store_true",
        help="check resource estimates without writing",
    )
    generate.add_argument(
        "--workers", type=int, choices=[1], default=1, help="fixed single worker"
    )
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
    args = cli.parse_args()
    try:
        if args.command == "generate":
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
                estimate(sample_count(args.families, legacy, args.pilot, args.count)),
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
            )
        elif args.command == "preview":
            from .preview import preview as make_preview

            result = make_preview(
                args.folder, args.output, args.seed, args.limit, args.format
            )
        elif args.command == "validate":
            result = validate(args.folder, args.mode)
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
