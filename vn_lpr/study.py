"""Single-worker dataset builder. Writes to a fresh directory only."""

from collections import Counter
from .calibration import settings
from .groups import assign, thumbnail
from .formats import design, validate_format
from .context import profile, ASSET_SHA
from .profiles import vary, parents, DEFAULT, domain_parents, capture
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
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
):
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("seed must be a nonnegative 63-bit integer")
    if type(families) is not int or not 1 <= families <= 8:
        raise ValueError("families must be in [1,8]")
    if count is not None:
        if type(count) is not int or count < 1:
            raise ValueError("count must be a positive integer")
        if pilot not in (None, "context") or weights is not None or families != 1:
            raise ValueError("count requires primary mode, one family and no weights")
        pilot = "context"
    tokens, thumbnails = [], []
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

                schedule = plan(seed, count)
                cfg.update(
                    count=count,
                    recipe="native-v1",
                    parents=[row for row, _, _ in schedule],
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
                prefix + str(rng.integers(1, 10)) + "K" + f"{rng.integers(100000):05d}"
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
        if count is not None and i * 2 + 1 == count:
            views = views[:1]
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
                p = profile(p["key"], slot, token, parent, pilot)
                if count is not None:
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
            image, mask, totals, lines, quad = scene(
                token, layout == "double", p, seed, angle
            )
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
            det = dict(
                schema="visible-ink-v2", id=sid, boxes=boxes, size=list(image.size)
            )
            ocr = dict(
                schema="fiction-ocr-v2",
                id=sid,
                display="\n".join(lines),
                transcript=token,
            )
            if pilot:
                validate_format(p["format"], ocr["display"], token)
            full_mask = np.pad(mask, ((0, image.height - H), (0, 0)))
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
    manifest["near_pairs"] = assign(manifest["records"], tokens, thumbnails)
    if count is not None:
        for rec in manifest["records"]:
            yield f"metadata/{rec['id']}.json", encode(rec)
    yield "manifest.json", encode(manifest)


def validate(folder):
    paths, images, seen = set(), set(), []
    if any(
        (folder / name).is_symlink()
        for name in (
            "manifest.json",
            "images",
            "detection",
            "ocr",
            "masks",
            "yolo",
            "metadata",
        )
    ):
        raise ValueError("linked dataset path")
    recipe = json.loads((folder / "manifest.json").read_bytes())["recipe"]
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
    ):
        if (
            name in paths
            or (folder / name).is_symlink()
            or (folder / name).read_bytes() != expected
        ):
            raise ValueError(f"replay failed: {name}")
        paths.add(name)
    if paths != {
        p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
    }:
        raise ValueError("unexpected file")
    manifest = json.loads((folder / "manifest.json").read_bytes())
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
        with Image.open(im) as photo:
            photo.load()
            thumb = np.asarray(
                photo.crop((0, 0, W, H)).convert("L").resize((32, 22)), dtype="f"
            )
            near += sum(np.abs(thumb - other).mean() <= 5 for other in seen)
            seen.append(thumb)
            size = photo.size
        images.add(digest(im.read_bytes()))
        mask = np.asarray(Image.open(folder / "masks" / (sid + ".png")))
        det = json.loads((folder / "detection" / (sid + ".json")).read_bytes())
        text = json.loads((folder / "ocr" / (sid + ".json")).read_bytes())
        if recipe["recipe"] in ("pilot-v1", "native-v1"):
            spec = rec["settings"]["format"]
            validate_format(spec, text["display"], text["transcript"])
            if (
                spec["layout"] != rec["layout"]
                or spec["vehicle"] != rec["settings"]["vehicle"]
                or spec["research_id"] != "fiction-" + rec["parent"]
            ):
                raise ValueError("format metadata mismatch")
        labels = (folder / "yolo" / (sid + ".txt")).read_text().splitlines()
        if (
            mask.shape != size[::-1]
            or det["size"] != list(size)
            or mask[H:].any()
            or set(np.unique(mask)) != set(range(len(text["transcript"]) + 1))
            or len(text["transcript"])
            != (
                rec["settings"]["series_end"] + rec["settings"]["suffix_length"]
                if recipe["recipe"]
                in ("domain-v1", "calibrated-v1", "control-v1", "pilot-v1", "native-v1")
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
        ):
            lengths[str(len(text["transcript"]))] += 1
            vehicles[rec["settings"]["vehicle"]] += 1
        for box, ch, line in zip(det["boxes"], text["transcript"], labels, strict=True):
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
                box["row"]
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
    extra = {}
    if recipe["recipe"] == "native-v1":
        from .sampling import integrity

        extra = integrity(manifest, near)
    return dict(
        **extra,
        **(dict(vehicles=vehicles, lengths=lengths) if vehicles else {}),
        **(
            dict(format_validated=len(images))
            if recipe["recipe"] in ("pilot-v1", "native-v1")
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
        manifest_sha256=digest((folder / "manifest.json").read_bytes()),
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
):
    if folder.exists() or folder.is_symlink():
        raise FileExistsError(folder)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as temp:
        stage = Path(temp) / "study"
        for name, data in payloads(
            seed, families, gallery, weights, domain, calibrated, control, pilot, count
        ):
            path = stage / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        result = validate(stage)
        stage.rename(folder)
    return result
