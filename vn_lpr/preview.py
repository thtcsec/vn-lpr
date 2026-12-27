"""Optional native review artifacts. Never change the dataset."""

import base64
import json
from collections import defaultdict
from random import Random
from PIL import Image, ImageDraw
from .camera import font
from .study import validate, encode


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
    if limit < 1 or seed < 0 or output.resolve().is_relative_to(folder.resolve()):
        raise ValueError(
            "use a positive limit, nonnegative seed and a separate preview directory"
        )
    if output.exists():
        raise FileExistsError(output)
    validate(folder)
    return _render(folder, output, seed, limit, mode)


def _render(folder, output, seed, limit, mode):
    data = json.loads((folder / "manifest.json").read_bytes())
    if data["recipe"]["recipe"] != "native-v1":
        raise ValueError("preview requires a --count dataset")
    rows = select(data["records"], seed, limit)
    output.mkdir(parents=True)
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
        if sheet:
            x, y = 18 + i % cols * 338, 66 + i // cols * 292
            with Image.open(path) as im:
                sheet.paste(im.resize((320, 243), Image.Resampling.LANCZOS), (x, y))
            pen.text((x, y + 245), label, font=font(18), fill="white")
        if mode != "sheet":
            src = base64.b64encode(path.read_bytes()).decode()
            boxes = []
            for b in json.loads((folder / "detection" / (sid + ".json")).read_bytes())[
                "boxes"
            ]:
                x, y, u, v = b["xyxy"]
                color = "orange" if b["visible"] < b["total"] else "cyan"
                boxes.append(
                    f'<rect x="{x}" y="{y}" width="{u - x}" height="{v - y}" stroke="{color}"/>'
                )
            cards.append(
                f'<article>{label}<svg viewBox="0 0 392 298"><image width="392" height="298" href="data:image/png;base64,{src}"/>{"".join(boxes)}</svg><small>{sid}</small></article>'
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
