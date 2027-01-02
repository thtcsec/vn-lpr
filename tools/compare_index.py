"""Compare exact verification with exhaustive MAE on native-size thumbnails."""

import json
import sys
from time import perf_counter
import tracemalloc
from pathlib import Path
from vn_lpr.groups import np, candidates, thumbnail
from vn_lpr.safety import decode
from vn_lpr.study import inventory, image_size


def compare(items):
    runs = []
    for indexed in (False, True):
        tracemalloc.start()
        t = perf_counter()
        hits = set()
        comparisons = 0
        for i, neighbors in enumerate(candidates(items, indexed)):
            for j in neighbors:
                comparisons += 1
                if np.abs(items[i] - items[j]).mean() <= 5:
                    hits.add((i, j))
        elapsed = perf_counter() - t
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        runs.append(
            dict(
                comparisons=comparisons,
                seconds=elapsed,
                python_peak_bytes=peak,
                matches=len(hits),
            )
        )
        if not indexed:
            reference = hits
    if hits != reference:
        raise ValueError("index differs from exhaustive oracle")
    return dict(
        n=len(items),
        recall=1 if reference else None,
        verified_false_positives=len(hits - reference),
        candidate_false_positives=comparisons - len(hits),
        exhaustive=runs[0],
        indexed=runs[1],
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        folder = Path(sys.argv[1])
        data, _, _ = inventory(folder)
        items = [
            thumbnail(
                decode(
                    folder / "images" / (r["id"] + ".png"),
                    shape=image_size(data["recipe"]),
                )
            )
            for r in data["records"]
        ]
    else:
        rng = np.random.default_rng(808)
        items = []
        for _ in range(128):
            a = rng.integers(0, 120, (22, 32)).astype("f") + int(rng.integers(0, 130))
            items.extend([a, a + 5])
    print(json.dumps(compare(items)))
