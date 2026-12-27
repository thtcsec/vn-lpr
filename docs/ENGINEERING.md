# Native-v2 developer notes

Use a clean environment following the README. Development tests additionally need the complete hash-locked dev environment. For example, run from the checkout with new destinations.

    python -m pip install --only-binary=:all: --require-hashes -r locks/dev.txt
    vn-lpr doctor .
    vn-lpr generate runs/new --count 64 --seed 914601 --workers 1 --preflight
    vn-lpr generate runs/new --count 64 --seed 914601 --workers 1 --progress
    vn-lpr validate runs/new --mode full
    vn-lpr report runs/new
    vn-lpr preview runs/new runs/gallery --limit 16 --seed 99017

The generate command validates by replay and prints machine-readable JSON. Redirect stdout outside the dataset to save it. The report command prints a human-readable summary after full checks. Progress is on stderr. Ctrl+C requests cancellation. A running pair can finish before cleanup. Existing outputs are never resumed or merged. Resume would need a verified partial inventory, exact planner and environment and complete regrouping before publication. This alpha always restarts with a fresh path.

## Sampling

Supply --sampling design.json with any subset of the following keys. Omitted keys use these defaults.

    {"mount":[2,1,1],"difficulty":[1,1,1,1],"font":[1,1,1],"lighting":[1,1]}

Orders are motorcycle double, car single, car double for mount, easy through extreme for difficulty, Barlow, Oswald and Roboto Condensed for font, day then night for lighting. Integer weights from 0 to 100 with a positive sum in each dimension. No motorcycle single mounts. Incompatible entries are rejected. These are research quotas, unrelated to national registration frequencies.

The largest cumulative deficit selects each next category with independent seeded tie orders. A difficulty stream per compatible mount breaks the former slot modulo four coupling. Equal lighting weights use a pair per parent except an odd last sample. Unequal weights use one exposure per parent. Within each mount class, draw scenes without replacement until its pool is exhausted. Transcript blocks reuse the existing closed fictional grammar with systematic character draws. The planner can still exhibit periodic correlations, especially in small runs. Check actual_minus_target, counts and missing categories in quality. Inspect positions in validation JSON for character coverage. Zero leakage and nonempty splits alone do not establish representative evaluation.

The run remains limited to 256 images at 392 by 298, two vehicle categories, three fonts and four viewpoint labels. Use --workers 2 only if preflight permits. The coordinator schedules at most two render jobs with preassigned seeds. Only it writes results and it consumes them in planned order. Neither worker count nor timing enters the manifest. Validation outside generation uses one worker. Legacy native-v1 replay uses the original planner and exhaustive matching, with a compatibility adjustment only for the known 0.2.1 generator label. All other provenance must match.

## Local scene packs

The bundled catalog vn_lpr/scenes.json contains the same 24 distinct atlas cells. A local extension is a separate JSON object with 1 to 104 original synthetic blank-mount PNGs. Use --pack path/to/pack.json on generation, replay and synthetic scoring. No automatic search, installation or download. Keep local assets private. Example structure with placeholders to replace using your own reviewed work follows.

    {"schema":"scene-pack-v1","source":"local-study","license":"MIT","authorized":true,"synthetic":true,
     "scenes":[{"id":"custom-one","file":"blank.png","sha256":"REPLACE_WITH_FILE_DIGEST","tile":0,
     "mount":"tail","quad":[[160,131],[384,131],[386,288],[159,289]],"view":"straight","composition":"commuter"}]}

Use a stable source slug, a unique ID outside the vehicle- namespace and a separate provenance record with authorship and permission. Accepted declarations are MIT and CC0-1.0. A declaration cannot establish ownership. Supply only independently authored 512 by 384 RGB artwork, without real identifiers, people, operational metadata, private imagery or security devices. Files are adjacent to the JSON. Use clockwise integer corners starting top left. Mount is tail, grille or recess. View is straight, oblique, low or elevated. Composition is a descriptive slug. File hashes, pack bytes and decoded asset lineage bind the replay. Exact repeated pixels are rejected. Do not list variants of one scene as independent. Human review is required to catch transformations, misleading declarations or unmarked content. The target of 64 to 128 independent scenes is pending rights and visual review.

## Matching, grouping and measurement

For 32 by 22 grayscale thumbnails, absolute mean difference cannot exceed mean absolute pixel error. Bucket by floor(mean / 5). Only the same and adjacent buckets can contain MAE at most 5. Verify every candidate with the old MAE predicate in original order. Compare with tools/compare_index.py using a synthetic directory or its default positive-control fixture. Run tools/measure.py on a native-v2 directory for planning and grouping times and a 4096-image metadata-only planning exercise. Run tools as modules from the checkout, for example python -m tools.compare_index runs/new and python -m tools.measure runs/new. The latter assumes the default pack. Timings and Python allocation peaks are separate from reproducible data.

For n records, d pixels per thumbnail and c retrieved pairs, verification takes O((n+c)d) plus candidate ordering at most O(c log n). In a single brightness band c can be quadratic. Live storage includes O(nd) thumbnails and O(n + links) grouping data. SHA-256 exact duplicates fail. Union-Find links parent, transcript, scene, decoded asset and verified near pairs transitively. The largest groups are placed first to minimize incremental weighted squared deviation from split sizes and marginal vehicle, mount, layout, lighting, difficulty, font and view targets. Reserve a group for every split where feasible. Up to four equal-size whole-group exchanges then reduce marginal errors, penalizing missing mount types. The exchange stage costs O(g squared times k) for g independent groups and k marginal categories. It cannot recover unavailable categories or guarantee optimal joint balance. Fewer than three independent components means train only. Never combine independently split runs without global regrouping.
