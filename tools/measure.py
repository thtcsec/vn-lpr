"""Time planning, thumbnail grouping and metadata stress independently of rendering."""

import json
from pathlib import Path
from time import perf_counter
from tracemalloc import start, stop, get_traced_memory
import sys
from vn_lpr.groups import assign, thumbnail
from vn_lpr.sampling import schedule
from vn_lpr.safety import decode, load
from vn_lpr.study import inventory


def measure(func):
    start()
    t = perf_counter()
    func()
    stats = {"seconds": perf_counter() - t, "python_peak_bytes": get_traced_memory()[1]}
    stop()
    return stats


def report(folder):
    manifest, _, _ = inventory(folder)
    recipe = manifest["recipe"]
    rows = manifest["records"]
    tokens = [load(folder / "ocr" / (r["id"] + ".json"))["transcript"] for r in rows]
    thumbs = [
        thumbnail(decode(folder / "images" / (r["id"] + ".png"), shape=(392, 298)))
        for r in rows
    ]
    return dict(
        count=len(rows),
        disk_bytes=sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()),
        planning=measure(
            lambda: schedule(recipe["seed"], len(rows), recipe["sampling"])
        ),
        grouping=measure(lambda: assign(rows, tokens, thumbs, modern=True)),
        metadata_only_4096=measure(lambda: schedule(recipe["seed"], 4096)),
    )


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1]))))
