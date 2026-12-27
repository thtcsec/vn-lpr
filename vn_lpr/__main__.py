"""Local dataset commands. No network integration."""

import argparse
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from .study import build, validate
from .evaluate import evaluate


def benchmark():
    reference = None
    times = []
    with TemporaryDirectory() as temp:
        for i in range(3):
            start = perf_counter()
            result = build(Path(temp) / str(i))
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
    generate.add_argument("folder", type=Path)
    generate.add_argument("--seed", type=int, default=42173)
    generate.add_argument("--families", type=int, default=1)
    commands.add_parser("validate", help="replay, check and summarize").add_argument(
        "folder", type=Path
    )
    commands.add_parser("benchmark", help="three local CPU trials")
    score = commands.add_parser(
        "score", help="score local licensed references and predictions"
    )
    score.add_argument("manifest", type=Path)
    score.add_argument("predictions", type=Path)
    args = cli.parse_args()
    try:
        if args.command == "generate":
            result = build(args.folder, args.seed, args.families)
        elif args.command == "validate":
            result = validate(args.folder)
        elif args.command == "benchmark":
            result = benchmark()
        else:
            result = evaluate(args.manifest, args.predictions)
    except (ValueError, OSError, KeyError, TypeError, IndexError, OverflowError) as exc:
        if args.command == "score":
            cli.exit(
                1,
                "Invalid external dataset, authorization or predictions. Check docs/SCHEMAS.md.\n",
            )
        cli.exit(1, f"Dataset error: {exc}\n")
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
