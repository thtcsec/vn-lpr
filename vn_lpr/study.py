"""One-worker review fixture. Writes to a fresh directory only."""

from collections import Counter
from .groups import assign, thumbnail
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from .camera import ROOT, CLASSES, FONT_SHA, W, H, Image, np, digest, scene


def encode(value):
    return (
        json.dumps(value, sort_keys=True, allow_nan=False, indent=2) + "\n"
    ).encode()


def png(image):
    buf = BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def payloads(seed=42173, families=1):
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("seed must be a nonnegative 63-bit integer")
    if type(families) is not int or not 1 <= families <= 8:
        raise ValueError("families must be in [1,8]")
    tokens, thumbnails = [], []
    cfg = json.loads((ROOT / "recipe.json").read_bytes())
    cfg.update(seed=seed, families=families)
    manifest = dict(
        schema="vn-lpr-v1",
        synthetic=True,
        recipe=cfg,
        font_sha256=FONT_SHA,
        classes=list(CLASSES),
        records=[],
    )
    for i, (prefix, layout, angle) in enumerate(cfg["parents"] * families):
        family = i // len(cfg["parents"])
        rng = np.random.default_rng(cfg["seed"] + i)
        token = prefix + str(rng.integers(1, 10)) + "K" + f"{rng.integers(100000):05d}"
        if prefix not in {"QX", "ZY", "XK", "YQ"} or layout not in {"single", "double"}:
            raise ValueError("unsupported fictional layout")
        for base in cfg["profiles"]:
            p = dict(base)
            if family:
                p["jpeg"] += int(rng.integers(-6, 7))
                p["width"] += int(rng.integers(-7, 8))
                p["sigma"] = round(p["sigma"] * float(rng.uniform(0.88, 1.12)), 3)
                p["noise"] += int(rng.integers(-1, 2))
            parent = digest(
                encode([cfg["seed"], prefix, layout] + ([family] if family else []))
            )[:12]
            sid = "syn-" + parent + "-" + p["key"]
            seed = int(digest(sid.encode())[:8], 16)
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
                cid = CLASSES.index(ch)
                boxes.append(
                    dict(
                        class_id=cid,
                        ordinal=pos,
                        xyxy=[left, t, r, b],
                        row=int(layout == "double" and pos > 4),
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
            yield from files.items()
    manifest["near_pairs"] = assign(manifest["records"], tokens, thumbnails)
    yield "manifest.json", encode(manifest)


def validate(folder):
    paths, images, seen = set(), set(), []
    if any(
        (folder / name).is_symlink()
        for name in ("manifest.json", "images", "detection", "ocr", "masks", "yolo")
    ):
        raise ValueError("linked dataset path")
    recipe = json.loads((folder / "manifest.json").read_bytes())["recipe"]
    for name, expected in payloads(recipe["seed"], recipe["families"]):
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
        labels = (folder / "yolo" / (sid + ".txt")).read_text().splitlines()
        if (
            mask.shape != size[::-1]
            or det["size"] != list(size)
            or mask[H:].any()
            or set(np.unique(mask)) != set(range(10))
            or len(text["transcript"]) != 9
            or "".join(c for c in text["display"] if c.isalnum()) != text["transcript"]
        ):
            raise ValueError(f"schema mismatch: {sid}")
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
                int(cid) != box["class_id"]
                or CLASSES.index(ch) != int(cid)
                or box["visible"] != len(x)
                or bounds != box["xyxy"]
                or not np.allclose(bounds, reconstructed, atol=1e-6, rtol=0)
            ):
                raise ValueError(f"bad label: {sid}")
            hist[ch] += 1
            fractions.append(len(x) / box["total"])
    if len(images) != len(manifest["records"]):
        raise ValueError("duplicate image")
    return dict(
        images=len(images),
        splits=splits,
        groups=len(groups),
        layouts=layouts,
        profiles=profiles,
        classes={c: hist[c] for c in CLASSES},
        files=len(paths),
        glyphs=len(fractions),
        partial=sum(f < 1 for f in fractions),
        minimum_visible=min(fractions),
        exact_duplicates=0,
        near_pairs_mae5=int(near),
        manifest_sha256=digest((folder / "manifest.json").read_bytes()),
    )


def build(folder, seed=42173, families=1):
    if folder.exists() or folder.is_symlink():
        raise FileExistsError(folder)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as temp:
        stage = Path(temp) / "study"
        for name, data in payloads(seed, families):
            path = stage / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        result = validate(stage)
        stage.rename(folder)
    return result
