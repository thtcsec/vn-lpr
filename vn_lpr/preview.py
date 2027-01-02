"""Optional native review artifacts. Never change the dataset."""

import base64
from html import escape
from .safety import decode, parse, staged, estimate, check_path
from collections import defaultdict
from random import Random
from PIL import Image, ImageDraw
from .camera import font
from .study import encode, verified, unchanged


def select(records, seed, limit):
    cells = defaultdict(list)
    rng = Random(seed)
    for r in records:
        p = r["settings"]
        cells[p["difficulty"], p["vehicle"], r["profile"]].append(r)
    for bucket in cells.values():
        rng.shuffle(bucket)
    result = []
    keys = list(cells)
    while keys and len(result) < limit:
        if limit - len(result) < len(keys):
            rng.shuffle(keys)
        for k in keys:
            result.append(cells[k].pop())
            if len(result) == limit:
                break
        keys = [k for k in keys if cells[k]]
    return result


def preview(folder, output, seed, limit, mode):
    plan = estimate(limit, True)
    check_path(folder)
    check_path(output)
    if (
        mode not in ("sheet", "html", "both")
        or limit < 1
        or seed < 0
        or output.resolve().is_relative_to(folder.resolve())
    ):
        raise ValueError(
            "use a positive limit, nonnegative seed and a separate preview directory"
        )
    if output.exists():
        raise FileExistsError(output)
    from .study import inventory, image_size

    data, _, checksum = inventory(folder)
    if data["recipe"]["recipe"] not in ("native-v1", "native-v2"):
        raise ValueError("preview requires a --count dataset")
    rows = select(data["records"], seed, limit)
    with staged(output, plan) as stage:
        result = render(folder, stage, seed, mode, rows, image_size(data["recipe"]))
        unchanged(folder, checksum)
        return result


def render(folder, output, seed, mode, rows, size=(392, 298)):
    w, h = size
    cols = min(4, len(rows))
    sheet = None
    if mode != "html":
        sheet = Image.new(
            "RGB",
            (cols * 338 + 18, 80 + ((len(rows) + cols - 1) // cols) * 292),
            "#102531",
        )
        pen = ImageDraw.Draw(sheet)
        pen.text(
            (18, 14),
            f"VN-LPR  /  {len(rows)} synthetic views",
            font=font(28),
            fill="#b4f8e8",
        )
    cards = []
    for i, r in enumerate(rows):
        sid = r["id"]
        p = r["settings"]
        path = folder / "images" / (sid + ".png")
        label = f"{r['lineage']['scene']}   /   {r['profile']}   /   {p['difficulty']}   /   {r['partition']}"
        if len(label) > 128:
            raise ValueError("oversized preview label")
        raw = verified(folder, r, f"images/{sid}.png")
        im = decode(path, shape=size, raw=raw)
        if sheet:
            x, y = 18 + i % cols * 338, 66 + i // cols * 292
            sheet.paste(im.resize((320, 243), Image.Resampling.LANCZOS), (x, y))
            pen.text((x, y + 245), label, font=font(18), fill="white")
        if mode != "sheet":
            src = base64.b64encode(raw).decode()
            boxes = []
            for b in parse(verified(folder, r, f"detection/{sid}.json"))["boxes"]:
                x, y, u, v = b["xyxy"]
                if any(type(n) is not int for n in (x, y, u, v)) or not (
                    0 <= x < u <= w and 0 <= y < v <= h - 26
                ):
                    raise ValueError("invalid preview coordinates")
                color = "orange" if b["visible"] < b["total"] else "cyan"
                boxes.append(
                    f'<rect x="{x}" y="{y}" width="{u - x}" height="{v - y}" stroke="{color}"/>'
                )
            cards.append(
                f'<article>{escape(label)}<svg viewBox="0 0 {w} {h}"><image width="{w}" height="{h}" href="data:image/png;base64,{src}"/>{"".join(boxes)}</svg><small>{escape(sid)}</small></article>'
            )
    if sheet:
        sheet.save(output / "gallery.png")
    if cards:
        head = """<!doctype html><meta charset=utf-8><title>VN-LPR | Synthetic views</title>
<style>body{background:#102531;color:#adf5e4;font:17px system-ui;padding:2vw}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(330px,100%),1fr));gap:2rem;margin-top:2rem}
svg{display:block;width:100%}rect{fill:none;stroke-width:2}input:not(:checked)~main rect{display:none}</style>
<h1>VN-LPR / Synthetic views</h1><input id="show" type="checkbox"><label for="show">Character boxes (orange for partial ink)</label><main>"""
        (output / "preview.html").write_text(
            head + "".join(cards) + "</main>", encoding="utf8"
        )
    summary = dict(seed=seed, ids=[r["id"] for r in rows])
    (output / "selection.json").write_bytes(encode(summary))
    return summary
