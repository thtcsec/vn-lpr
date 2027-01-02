"""Single-worker dataset builder. Writes to a fresh directory only."""

from collections import Counter
from .groups import assign, thumbnail
from .calibration import settings
from .formats import design, validate_format
from .context import profile, ASSET_SHA
from .profiles import vary, parents, DEFAULT, domain_parents, capture
from io import BytesIO
from . import __version__
from .safety import (
    MAX_MANIFEST,
    read,
    parse,
    check_path,
    decode,
    bounded,
    estimate,
    staged,
)
import os
import platform
import re
from importlib.metadata import version
import json

from .camera import (
    ALTERNATIVES,
    ROOT,
    CLASSES,
    FONT_SHA,
    W,
    H,
    Image,
    np,
    digest,
    scene,
)


def encode(value):
    return (
        json.dumps(value, sort_keys=True, allow_nan=False, indent=2) + "\n"
    ).encode()


def png(image):
    buf = BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def _draw(args):
    token, two, p, seed, angle, local = args
    if local:
        from .packs import pixel_data

        p = dict(p, _local=pixel_data(*local))
    return scene(token, two, p, seed, angle)


def _ordered(jobs, workers, draw=_draw):
    if workers == 1:
        for job in jobs:
            yield job, draw(job[-1])
    else:
        from concurrent.futures import ProcessPoolExecutor
        from multiprocessing import get_context
        from itertools import islice

        with ProcessPoolExecutor(
            max_workers=2, mp_context=get_context("spawn")
        ) as pool:
            while batch := list(islice(jobs, 2)):
                pending = [pool.submit(draw, j[-1]) for j in batch]
                for j, f in zip(batch, pending):
                    yield j, f.result()


def payloads(
    seed=42173,
    families=1,
    gallery=False,
    weights=None,
    domain=False,
    calibrated=False,
    control=False,
    pilot=None,
    count=None,
    *,
    workers=1,
    sampling=None,
    pack=None,
    progress=None,
    traffic=False,
    road=None,
    typography=None,
):
    modern = count is not None and sampling is not False
    if typography is not None and (not modern or traffic):
        raise ValueError("typography requires native --count")
    additions = []
    if count is not None:
        bounded(count)
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("seed must be a nonnegative 63-bit integer")
    if type(families) is not int or not 1 <= families <= 8:
        raise ValueError("families must be in [1,8]")
    if road is not None:
        if (
            not count
            or any(
                (
                    traffic,
                    pack,
                    sampling is not None,
                    weights is not None,
                    domain,
                    calibrated,
                    control,
                    pilot,
                    gallery,
                    families != 1,
                )
            )
            or workers not in (1, 2)
        ):
            raise ValueError("road requires native count and bundled settings")
        from .road import payload

        yield from payload(seed, count, road, workers, progress, typography)
        return
    if traffic:
        if (
            count != 24
            or workers != 1
            or pack
            or sampling is not None
            or any(
                (
                    gallery,
                    weights is not None,
                    domain,
                    calibrated,
                    control,
                    pilot,
                    families != 1,
                )
            )
        ):
            raise ValueError("traffic pilot requires fixed 24-image settings")
        from .traffic import payload

        yield from payload(seed, progress)
        return
    if count is not None:
        if type(count) is not int or count < 1:
            raise ValueError("count must be a positive integer")
        if pilot not in (None, "context") or weights is not None or families != 1:
            raise ValueError("count requires primary mode, one family and no weights")
        pilot = "context"
    cfg = json.loads((ROOT / "recipe.json").read_bytes())
    cfg.update(seed=seed, families=families)
    if pilot and (gallery or domain or calibrated or control):
        raise ValueError("pilot cannot use legacy modes")
    domain = domain or calibrated or control or bool(pilot)
    gallery = gallery or domain
    if weights is not None and not gallery:
        raise ValueError("weights require --gallery")
    if gallery:
        if families != 1:
            raise ValueError("gallery requires one balanced family")
        cfg["font_hashes"] = {"Barlow": FONT_SHA, **ALTERNATIVES}
        cfg["weights"] = DEFAULT if weights is None else weights
        cfg["recipe"] = "gallery-v3"
        if pilot:
            if pilot not in ("procedural", "context") or weights is not None:
                raise ValueError("unsupported pilot options")
            cfg.update(
                recipe="pilot-v1",
                arm=pilot,
                parents=design(seed),
                atlas_sha256=ASSET_SHA,
            )
            del cfg["weights"]
            if count is not None:
                from .sampling import plan, register

                if modern:
                    from .sampling import schedule as planner, options
                    from .packs import PACK_SHA, catalog

                    pack_sha = None
                    if pack is not None:
                        additions, pack_sha = catalog(pack)
                        from .packs import BUILTIN

                        existing = set()
                        for j, r in enumerate(BUILTIN):
                            temp = {"mount": r["mount"]}
                            register(temp, j)
                            existing.add(temp["lineage"]["asset_sha256"])
                        for row in additions:
                            if row["asset_sha256"] in existing:
                                raise ValueError("local scene repeats bundled artwork")
                            register({"mount": row["mount"]}, 0, row)
                    cfg.update(
                        sampling=options(sampling),
                        scene_pack=PACK_SHA,
                        local_pack=pack_sha,
                    )
                    if typography:
                        from .sampling import Lettering

                        cfg["typography"] = typography
                        letters = Lettering(seed, typography, cfg["sampling"]["font"])
                    schedule = planner(seed, count, cfg["sampling"], additions)
                else:
                    schedule = plan(seed, count)
                cfg.update(
                    count=count,
                    recipe="native-v2" if modern else "native-v1",
                    parents=[entry[0] for entry in schedule],
                )
                del cfg["atlas_sha256"]
        else:
            cfg["parents"] = parents(seed, cfg["weights"])
        if domain and not pilot:
            cfg["recipe"] = (
                "calibrated-v1"
                if calibrated
                else "control-v1"
                if control
                else "domain-v1"
            )
            cfg["parents"] = domain_parents(
                cfg["parents"], mixed=calibrated or control, seed=seed
            )
        cfg["profiles"] = [{"key": k} for k in ("day", "night")]
    classes = CLASSES + "ABCDEFGHLMNPSTUV" if gallery else CLASSES
    manifest = dict(
        schema="vn-lpr-v1",
        synthetic=True,
        recipe=cfg,
        font_sha256=FONT_SHA,
        classes=list(classes),
        records=[],
    )
    manifest["runtime"] = runtime()

    def jobs():
        for i, (prefix, layout, angle) in enumerate(cfg["parents"] * families):
            family = i // len(cfg["parents"])
            rng = np.random.default_rng(cfg["seed"] + i)
            if gallery:
                token = prefix
            else:
                if prefix not in {"QX", "ZY", "XK", "YQ"} or layout not in {
                    "single",
                    "double",
                }:
                    raise ValueError("unsupported fictional layout")
                token = (
                    prefix
                    + str(rng.integers(1, 10))
                    + "K"
                    + f"{rng.integers(100000):05d}"
                )
            identity = (
                [
                    "domain-v1" if domain and not pilot else cfg["recipe"],
                    cfg["seed"],
                    i,
                    prefix,
                    layout,
                ]
                if gallery
                else [cfg["seed"], prefix, layout] + ([family] if family else [])
            )
            parent = digest(encode(identity))[:12]
            views = cfg["profiles"]
            if modern:
                views = [views[k] for k in schedule[i][5]]
            if count is not None and i * 2 + 1 == count and len(views) == 2:
                views = views[:1]
            lettering = None
            if typography and layout == "single":
                lettering = letters.choose(
                    schedule[i][3],
                    "paired" if len(views) == 2 else views[0]["key"],
                    schedule[i][2],
                )
            for base in views:
                p = dict(base)
                if family:
                    p["jpeg"] += int(rng.integers(-6, 7))
                    p["width"] += int(rng.integers(-7, 8))
                    p["sigma"] = round(p["sigma"] * float(rng.uniform(0.88, 1.12)), 3)
                    p["noise"] += int(rng.integers(-1, 2))
                sid = "syn-" + parent + "-" + p["key"]
                if pilot:
                    slot = i if count is None else schedule[i][1]
                    p = profile(
                        p["key"],
                        slot,
                        token,
                        parent,
                        pilot,
                        schedule[i][3] if modern else None,
                    )
                    if modern:
                        idx = schedule[i][2]
                        p["typeface"] = schedule[i][4]
                        if lettering:
                            p["typeface"], p["letter_style"] = lettering
                        local = additions[idx - 24] if idx >= 24 else None
                        register(p, idx, local)
                    elif count is not None:
                        register(p, schedule[i][2])
                elif gallery:
                    p = vary(p["key"], parent, i)
                    if domain:
                        p = capture(p, i, token, layout)
                        if calibrated or control:
                            series = (
                                "letter"
                                if i >= 12
                                else "letter-digit"
                                if token[3].isdigit()
                                else "two-letters"
                            )
                            p["format"] = (
                                f"{p['vehicle']}-{layout}-{series}-{p['suffix_length']}"
                            )
                        if calibrated:
                            p["calibration"] = settings(p["key"], i)
                seed = int(digest(sid.encode())[:8], 16)
                if gallery and p["key"] in ("day", "night"):
                    seed = int(parent[:8], 16)
                source = (pack, local) if modern and local else None
                yield (
                    sid,
                    parent,
                    layout,
                    family,
                    p,
                    seed,
                    token,
                    (token, layout == "double", p, seed, angle, source),
                )

    yield from _annotate(manifest, _ordered(jobs(), workers), progress)


def _annotate(manifest, frames, progress=None):
    """Share mask-derived exports and global grouping with local experiments."""
    cfg = manifest["recipe"]
    modern = cfg["recipe"] == "native-v2"
    count = cfg.get("count")
    pilot = cfg["recipe"] in ("pilot-v1", "native-v1", "native-v2")
    classes = manifest["classes"]
    tokens, thumbnails = [], []
    for job, rendered in frames:
        sid, parent, layout, family, p, seed, token, _ = job
        image, mask, totals, lines, quad = rendered
        tokens.append(token)
        thumbnails.append(thumbnail(image))
        boxes, yolo = [], []
        for pos, ch in enumerate(token, 1):
            y, x = np.where(mask == pos)
            if not len(x) or len(x) > totals[pos]:
                raise ValueError(f"{sid} glyph {pos}: invalid visibility")
            left, t, r, b = map(int, (x.min(), y.min(), x.max() + 1, y.max() + 1))
            cid = classes.index(ch)
            boxes.append(
                dict(
                    class_id=cid,
                    ordinal=pos,
                    xyxy=[left, t, r, b],
                    row=int(layout == "double" and pos > p.get("series_end", 4)),
                    visible=len(x),
                    total=int(totals[pos]),
                )
            )
            yolo.append(
                f"{cid} {(left + r) / (2 * image.width):.9f} {(t + b) / (2 * image.height):.9f} "
                f"{(r - left) / image.width:.9f} {(b - t) / image.height:.9f}\n"
            )
        det = dict(schema="visible-ink-v2", id=sid, boxes=boxes, size=list(image.size))
        ocr = dict(
            schema="fiction-ocr-v2",
            id=sid,
            display="\n".join(lines),
            transcript=token,
        )
        if pilot:
            validate_format(p["format"], ocr["display"], token)
        full_mask = np.pad(mask, ((0, image.height - mask.shape[0]), (0, 0)))
        files = {
            f"images/{sid}.png": png(image),
            f"masks/{sid}.png": png(Image.fromarray(full_mask)),
            f"detection/{sid}.json": encode(det),
            f"ocr/{sid}.json": encode(ocr),
            f"yolo/{sid}.txt": "".join(yolo).encode(),
        }
        manifest["records"].append(
            dict(
                id=sid,
                parent=parent,
                layout=layout,
                profile=p["key"],
                seed=seed,
                projected_corners=quad,
                family=family,
                settings=p,
                sha256={name: digest(data) for name, data in files.items()},
            )
        )
        if count is not None:
            manifest["records"][-1]["lineage"] = p.pop("lineage")
        yield from files.items()
        if progress:
            progress(len(tokens))
    manifest["near_pairs"] = assign(
        manifest["records"],
        tokens,
        thumbnails,
        modern=modern,
        by_source="backend" in cfg,
    )
    if count is not None:
        for rec in manifest["records"]:
            yield f"metadata/{rec['id']}.json", encode(rec)
    yield "manifest.json", encode(manifest)


def runtime():
    return dict(
        generator=__version__,
        recipe_revision="safety-v1",
        python=platform.python_version(),
        system=platform.system(),
        machine=platform.machine(),
        dependencies={
            k: version(k) for k in ("numpy", "Pillow", "opencv-python-headless")
        },
        assets={
            p.name: digest(p.read_bytes())
            for p in sorted((ROOT / "assets").iterdir())
            if p.suffix in (".ttf", ".png")
        },
    )


def sample_count(families, gallery, pilot, count):
    if type(families) is not int or not 1 <= families <= 8:
        raise ValueError("families must be in [1,8]")
    return bounded(
        count
        if count is not None
        else 16
        if pilot
        else 48
        if gallery
        else 24 * families
    )


def verified(folder, rec, rel):
    raw = read(folder / rel, 512 * 1024 if rel.endswith(".png") else 16384)
    if digest(raw) != rec["sha256"][rel]:
        raise ValueError("input changed during use")
    return raw


def unchanged(folder, checksum):
    if inventory(folder)[2] != checksum:
        raise ValueError("dataset changed during use")


def image_size(recipe):
    if recipe.get("backend") == "traffic-v3":
        from .road import SIZES

        return SIZES[recipe["road"]["size"]]
    return W, H + 26


def inventory(folder):
    raw = read(folder / "manifest.json", MAX_MANIFEST)
    m = parse(raw)
    if (
        not isinstance(m, dict)
        or m.get("synthetic") is not True
        or m.get("schema") != "vn-lpr-v1"
    ):
        raise ValueError("invalid synthetic manifest")
    cfg = m["recipe"]
    kind = cfg["recipe"]
    if "typography" in cfg:
        from .sampling import TYPOGRAPHY

        if (
            kind != "native-v2"
            or cfg.get("backend") == "traffic-v2"
            or cfg["typography"] not in TYPOGRAPHY
        ):
            raise ValueError("unsupported typography")
    if cfg.get("backend") == "traffic-v3" and kind == "native-v2":
        from .road import options

        options(**cfg["road"])
    elif "backend" in cfg and (
        cfg["backend"] != "traffic-v2" or kind != "native-v2" or cfg.get("count") != 24
    ):
        raise ValueError("unsupported backend")
    if kind not in (
        "native-v1",
        "native-v2",
        "pilot-v1",
        "gallery-v3",
        "domain-v1",
        "calibrated-v1",
        "control-v1",
        "crop-study-v2",
    ):
        raise ValueError("unsupported recipe")
    native = kind in ("native-v1", "native-v2")
    count = cfg.get("count")
    if (
        native != (count is not None)
        or type(cfg["seed"]) is not int
        or not 0 <= cfg["seed"] < 2**63
    ):
        raise ValueError("invalid recipe count or seed")
    expected = sample_count(
        cfg["families"], kind != "crop-study-v2", kind == "pilot-v1", count
    )
    records = m["records"]
    if (
        not isinstance(records, list)
        or len(records) != expected
        or not isinstance(m["near_pairs"], list)
    ):
        raise ValueError("invalid record count")
    if m["classes"] != list(
        CLASSES + ("" if kind == "crop-study-v2" else "ABCDEFGHLMNPSTUV")
    ):
        raise ValueError("invalid class map")
    dirs = {"images", "detection", "masks", "ocr", "yolo"}
    if native:
        dirs.add("metadata")
    for entry in os.scandir(folder):
        path = folder / entry.name
        if path.name != "manifest.json" and (
            path.name not in dirs or not check_path(path).is_dir()
        ):
            raise ValueError("unexpected dataset entry")
    paths = {"manifest.json"}
    for rec in records:
        sid = rec["id"]
        if (
            not re.fullmatch(
                r"syn-[0-9a-f]{12}-(day|night|motion|wet|shadow|edge)", sid
            )
            or sid != "syn-" + rec["parent"] + "-" + rec["profile"]
            or rec["layout"] not in ("single", "double")
            or rec["partition"] not in ("train", "validation", "test")
            or not re.fullmatch("[0-9a-f]{12}", rec["group"])
            or not isinstance(rec["settings"], dict)
            or type(rec["seed"]) is not int
        ):
            raise ValueError("invalid record")
        files = {
            f"{d}/{sid}."
            + ("png" if d in ("masks", "images") else "txt" if d == "yolo" else "json")
            for d in dirs
            if d != "metadata"
        }
        if (
            not isinstance(rec["sha256"], dict)
            or set(rec["sha256"]) != files
            or paths & files
        ):
            raise ValueError("duplicate ID or invalid file inventory")
        for f in files:
            data = read(folder / f, 512 * 1024 if f.endswith(".png") else 16384)
            if digest(data) != rec["sha256"][f]:
                raise ValueError(f"checksum mismatch before replay: {f}")
            if f.endswith(".json"):
                item = parse(data)
                if item["id"] != sid or item["schema"] != (
                    "fiction-ocr-v2" if f.startswith("ocr/") else "visible-ink-v2"
                ):
                    raise ValueError("invalid annotation header")
                if f.startswith("ocr/"):
                    if any(
                        not isinstance(item[k], str) or not 1 <= len(item[k]) <= 32
                        for k in ("transcript", "display")
                    ):
                        raise ValueError("invalid OCR schema")
                elif (
                    not isinstance(item["boxes"], list)
                    or len(item["boxes"]) > 32
                    or not all(
                        isinstance(b, dict)
                        and isinstance(b.get("xyxy"), list)
                        and len(b["xyxy"]) == 4
                        for b in item["boxes"]
                    )
                ):
                    raise ValueError("invalid detection schema")
        paths.update(files)
        if native:
            name = f"metadata/{sid}.json"
            if read(folder / name, 32768) != encode(rec):
                raise ValueError("metadata mismatch before replay")
            paths.add(name)
    for d in dirs:
        for child in os.scandir(folder / d):
            if f"{d}/{child.name}" not in paths:
                raise ValueError("unexpected file")
    if read(folder / "manifest.json", MAX_MANIFEST) != raw:
        raise ValueError("manifest changed during inventory")
    return m, paths, digest(raw)


def validate(folder, mode="replay", *, pack=None, workers=1):
    if mode not in ("quick", "full", "replay"):
        raise ValueError("invalid validation mode")
    manifest, paths, manifest_hash = inventory(folder)
    recipe = manifest["recipe"]
    if mode == "quick":
        return dict(
            validation=mode,
            images=len(manifest["records"]),
            files=len(paths),
            manifest_sha256=manifest_hash,
        )
    traffic = recipe.get("backend") == "traffic-v2"
    road = recipe.get("road") if recipe.get("backend") == "traffic-v3" else None
    if road:
        from .road import check

        check(manifest)
    if traffic:
        from .traffic import check_sources

        check_sources(manifest)
    modern = recipe["recipe"] == "native-v2"
    if mode == "replay" and modern and bool(pack) != bool(recipe["local_pack"]):
        raise ValueError(
            "supply the matching --pack only for a dataset with local scenes"
        )
    if mode == "replay":
        replayed = set()
        for name, expected in payloads(
            recipe["seed"],
            recipe["families"],
            recipe["recipe"] == "gallery-v3",
            recipe.get("weights"),
            recipe["recipe"] == "domain-v1",
            recipe["recipe"] == "calibrated-v1",
            recipe["recipe"] == "control-v1",
            recipe.get("arm"),
            recipe.get("count"),
            sampling=None
            if traffic or road
            else recipe["sampling"]
            if modern
            else False,
            traffic=traffic,
            road=road,
            typography=recipe.get("typography"),
            pack=pack,
            workers=workers,
        ):
            if (
                name == "manifest.json"
                and "typography" not in recipe
                and manifest.get("runtime", {}).get("generator")
                in (["0.3.0a0"] if modern else ["0.2.1a0", "0.3.0a0"])
            ):
                original = parse(expected)
                original["runtime"]["generator"] = manifest["runtime"]["generator"]
                expected = encode(original)
            if name == "manifest.json" and "runtime" not in manifest:
                original = parse(expected)
                del original["runtime"]
                expected = encode(original)
            if name not in paths or read(folder / name, MAX_MANIFEST) != expected:
                raise ValueError(f"replay failed: {name}")
            replayed.add(name)
        if replayed != paths:
            raise ValueError("incomplete replay")
    seen, images = [], set()
    tokens = []
    positions = {}
    cells = Counter()
    lengths = Counter()
    vehicles = Counter()
    fractions = []
    near = 0
    hist, splits, groups, layouts, profiles = (
        Counter(),
        Counter(),
        {},
        Counter(),
        Counter(),
    )
    for rec in manifest["records"]:
        sid = rec["id"]
        splits[rec["partition"]] += 1
        layouts[rec["layout"]] += 1
        profiles[rec["profile"]] += 1
        if recipe["recipe"] in (
            "gallery-v3",
            "domain-v1",
            "calibrated-v1",
            "control-v1",
            "pilot-v1",
            "native-v1",
            "native-v2",
        ):
            cells[
                "/".join(
                    [
                        rec["settings"].get("vehicle", rec["layout"]),
                        rec["profile"],
                        rec["settings"]["difficulty"],
                    ]
                )
            ] += 1
        if groups.setdefault(rec["group"], rec["partition"]) != rec["partition"]:
            raise ValueError("group leak")
        im = folder / "images" / (sid + ".png")

        def verified(f, rec=rec):
            data = read(folder / f, 512 * 1024 if f.endswith(".png") else 16384)
            if digest(data) != rec["sha256"][f]:
                raise ValueError("input changed during validation")
            return data

        size = image_size(recipe)
        raw = verified(f"images/{sid}.png")
        photo = decode(im, shape=size, raw=raw)
        seen.append(thumbnail(photo))
        images.add(digest(raw))
        mask_im = decode(
            folder / "masks" / (sid + ".png"),
            shape=size,
            raw=verified(f"masks/{sid}.png"),
        )
        if mask_im.mode != "L" or photo.mode != "RGB":
            raise ValueError("invalid color mode")
        mask = np.asarray(mask_im)
        det = parse(verified(f"detection/{sid}.json"))
        text = parse(verified(f"ocr/{sid}.json"))
        tokens.append(text["transcript"])
        if recipe["recipe"] in ("pilot-v1", "native-v1", "native-v2"):
            spec = rec["settings"]["format"]
            validate_format(spec, text["display"], text["transcript"])
            if (
                spec["layout"] != rec["layout"]
                or spec["vehicle"] != rec["settings"]["vehicle"]
                or spec["research_id"] != "fiction-" + rec["parent"]
            ):
                raise ValueError("format metadata mismatch")
        labels = verified(f"yolo/{sid}.txt").decode("ascii").splitlines()
        if (
            mask.shape != size[::-1]
            or det["size"] != list(size)
            or mask[size[1] - 26 :].any()
            or set(np.unique(mask)) != set(range(len(text["transcript"]) + 1))
            or len(text["transcript"])
            != (
                rec["settings"]["series_end"] + rec["settings"]["suffix_length"]
                if recipe["recipe"]
                in (
                    "domain-v1",
                    "calibrated-v1",
                    "control-v1",
                    "pilot-v1",
                    "native-v1",
                    "native-v2",
                )
                else 8
                if recipe["recipe"] == "gallery-v3" and rec["layout"] == "single"
                else 9
            )
            or "".join(c for c in text["display"] if c.isalnum()) != text["transcript"]
        ):
            raise ValueError(f"schema mismatch: {sid}")
        if recipe["recipe"] in (
            "domain-v1",
            "calibrated-v1",
            "control-v1",
            "pilot-v1",
            "native-v1",
            "native-v2",
        ):
            lengths[str(len(text["transcript"]))] += 1
            vehicles[rec["settings"]["vehicle"]] += 1
        for ordinal, (box, ch, line) in enumerate(
            zip(det["boxes"], text["transcript"], labels, strict=True), 1
        ):
            if (
                box["ordinal"] != ordinal
                or any(
                    type(v) is not int
                    for v in [
                        box["total"],
                        box["visible"],
                        box["ordinal"],
                        box["row"],
                        box["class_id"],
                        *box["xyxy"],
                    ]
                )
                or not 0 < box["visible"] <= box["total"] <= 400000
            ):
                raise ValueError("invalid ordinal or visibility")
            cid, *norm = line.split()
            cx, cy, bw, bh = map(float, norm)
            y, x = np.where(mask == box["ordinal"])
            bounds = [x.min(), y.min(), x.max() + 1, y.max() + 1]
            reconstructed = [
                (cx - bw / 2) * size[0],
                (cy - bh / 2) * size[1],
                (cx + bw / 2) * size[0],
                (cy + bh / 2) * size[1],
            ]
            if (
                not np.isfinite([cx, cy, bw, bh]).all()
                or box["row"]
                != int(
                    rec["layout"] == "double"
                    and box["ordinal"] > rec["settings"].get("series_end", 4)
                )
                or int(cid) != box["class_id"]
                or manifest["classes"].index(ch) != int(cid)
                or box["visible"] != len(x)
                or bounds != box["xyxy"]
                or not np.allclose(bounds, reconstructed, atol=1e-6, rtol=0)
            ):
                raise ValueError(f"bad label: {sid}")
            positions.setdefault(rec["layout"], {}).setdefault(
                str(box["ordinal"]), Counter()
            )[ch] += 1
            hist[ch] += 1
            fractions.append(len(x) / box["total"])
    if len(images) != len(manifest["records"]):
        raise ValueError("duplicate image")
    records = manifest["records"]
    copies = [dict(r) for r in records]
    links = assign(copies, tokens, seen, modern=modern, by_source=bool(traffic or road))
    near = len(links)
    if (
        links != manifest["near_pairs"]
        or copies != records
        or digest(read(folder / "manifest.json", MAX_MANIFEST)) != manifest_hash
    ):
        raise ValueError("invalid grouping or changed manifest")
    unchanged(folder, manifest_hash)
    extra = {"validation": mode}
    if recipe["recipe"] in ("native-v1", "native-v2"):
        from .sampling import integrity

        extra.update(integrity(manifest, near))
        if modern:
            from .quality import quality

            extra["quality"] = quality(records, recipe)
    return dict(
        **extra,
        **(dict(vehicles=vehicles, lengths=lengths) if vehicles else {}),
        **(
            dict(format_validated=len(images))
            if recipe["recipe"] in ("pilot-v1", "native-v1", "native-v2")
            else {}
        ),
        positions=positions,
        cells=cells,
        images=len(images),
        splits=splits,
        groups=len(groups),
        layouts=layouts,
        profiles=profiles,
        classes={c: hist[c] for c in manifest["classes"]},
        files=len(paths),
        glyphs=len(fractions),
        partial=sum(f < 1 for f in fractions),
        minimum_visible=min(fractions),
        exact_duplicates=0,
        near_pairs_mae5=int(near),
        manifest_sha256=manifest_hash,
    )


def build(
    folder,
    seed=42173,
    families=1,
    gallery=False,
    weights=None,
    domain=False,
    calibrated=False,
    control=False,
    pilot=None,
    count=None,
    *,
    workers=1,
    sampling=None,
    pack=None,
    progress=None,
    traffic=False,
    road=None,
    typography=None,
):
    n = sample_count(families, gallery or domain or calibrated or control, pilot, count)
    if count is None and (sampling is not None or pack or workers != 1):
        raise ValueError("use --count for planner options")
    with staged(folder, estimate(n, workers=workers)) as stage:
        for name, data in payloads(
            seed,
            families,
            gallery,
            weights,
            domain,
            calibrated,
            control,
            pilot,
            count,
            workers=workers,
            sampling=sampling,
            pack=pack,
            progress=progress,
            traffic=traffic,
            road=road,
            typography=typography,
        ):
            path = stage / name
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as fh:
                fh.write(data)
        result = validate(stage, pack=pack, workers=workers)
    return result
