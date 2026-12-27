"""Render the published gallery from a verified synthetic gallery run."""

import argparse
from pathlib import Path
import json
from html import escape
from vn_lpr.safety import parse, decode

from vn_lpr.camera import Image, ImageDraw, font
from vn_lpr.study import validate, verified, unchanged
from vn_lpr.camera import scene
from vn_lpr.profiles import FONTS, DEFAULT

ROOT = Path(__file__).resolve().parent

NAVY = "#102436"
MINT = "#61eed2"
PAPER = "#eff4f4"
PALETTE = {
    "easy": "#81ebcf",
    "moderate": "#a5d4ff",
    "hard": "#ffd493",
    "extreme": "#ff9a87",
}
TITLES = {
    "day": "Daylight",
    "night": "Night bloom",
    "motion": "Motion blur",
    "wet": "Rain + glare",
    "shadow": "Cast shadow",
    "edge": "Edge obstruction",
}


def panel(title, subtitle, cols, rows, width=326):
    cell = width + 18
    height = round(width * 298 / 392)
    dst = Image.new("RGB", (cols * cell + 46, 150 + rows * (height + 62)), NAVY)
    d = ImageDraw.Draw(dst)
    d.text(
        (32, 17),
        "VN-LPR    /    0.2   +   SYNTHETIC RESEARCH",
        font=font(20),
        fill=MINT,
    )
    d.text((32, 43), title, font=font(45), fill=PAPER)
    d.text((33, 99), subtitle, font=font(21), fill="#b9cbd9")

    def put(i, image, label, tag="", color=MINT):
        x = 32 + i % cols * cell
        y = 144 + i // cols * (height + 62)
        dst.paste(image.resize((width, height), Image.Resampling.LANCZOS), (x, y))
        d.text((x, y + height + 6), label, font=font(20), fill=PAPER)
        d.text((x + width, y + height + 6), tag, font=font(18), fill=color, anchor="ra")

    return dst, put


def make(data, destination=None):
    from vn_lpr.safety import staged, estimate

    if not destination or destination.resolve().is_relative_to(data.resolve()):
        raise ValueError("provide --out with a fresh separate directory")
    with staged(destination, estimate(64, True)) as stage:
        result = validate(data)
        render(data, stage, result)
        unchanged(data, result["manifest_sha256"])


def render(data, destination, checked):
    from vn_lpr.study import inventory

    manifest, _, checksum = inventory(data)
    if checksum != checked["manifest_sha256"]:
        raise ValueError("manifest changed")
    domain = manifest["recipe"]["recipe"] in (
        "domain-v1",
        "calibrated-v1",
        "control-v1",
        "pilot-v1",
    )
    if domain and not destination:
        raise ValueError("domain review requires --out with a new directory")
    if (
        manifest["recipe"]["recipe"]
        not in ("gallery-v3", "domain-v1", "calibrated-v1", "control-v1", "pilot-v1")
        or manifest["recipe"]["seed"] != 42173
        or manifest["recipe"].get("weights", DEFAULT) != DEFAULT
    ):
        raise ValueError("use the default --gallery recipe")
    output = destination
    out = output / "docs/images"
    (out / "crops").mkdir(parents=True, exist_ok=True)
    images = {}
    cards = []
    for i, r in enumerate(manifest["records"]):
        sid = r["id"]
        settings = r["settings"]
        tag = r["profile"]
        level = settings["difficulty"]
        path = data / "images" / (sid + ".png")
        raw = verified(data, r, f"images/{sid}.png")
        rgb = decode(path, shape=(392, 298), raw=raw).convert("RGB")
        (out / "crops" / path.name).write_bytes(raw)
        det = parse(verified(data, r, f"detection/{sid}.json"))
        ocr = parse(verified(data, r, f"ocr/{sid}.json"))
        yolo = verified(data, r, f"yolo/{sid}.txt").decode("ascii")
        mask = decode(
            data / "masks" / (sid + ".png"),
            shape=(392, 298),
            raw=verified(data, r, f"masks/{sid}.png"),
        )
        colored = Image.new("RGB", mask.size, "#182f40")
        colors = [
            "#5beac2",
            "#ff9991",
            "#9cbefb",
            "#efd06f",
            "#e1a2f3",
            "#76d9fb",
            "#feae6b",
            "#78e8a1",
            "#f799c1",
        ]
        overlay = rgb.copy()
        pen = ImageDraw.Draw(overlay)
        rect = []
        for b, ch in zip(det["boxes"], ocr["transcript"], strict=True):
            colored.paste(
                colors[b["ordinal"] - 1],
                mask=mask.point(lambda v: 255 if v == b["ordinal"] else 0),
            )
            x, y, u, v = b["xyxy"]
            col = "#ffc055" if b["visible"] < b["total"] else "#03ffc1"
            pen.rectangle((x, y, u - 1, v - 1), outline=col, width=2)
            rect.append(
                f'<rect x="{x}" y="{y}" width="{u - x}" height="{v - y}" stroke="{col}"><title>{escape(ch)} · {b["visible"] / b["total"]:.1%} visible ink</title></rect>'
            )
        parent = i // 2 + 1
        images[parent, tag] = (rgb, colored, overlay, r, ocr, det)
        info = escape(json.dumps([ocr, det, r], indent=2))
        attrs = (
            f'data-vehicle="{escape(str(settings["vehicle"]))}" data-length="{len(ocr["transcript"])}" '
            if domain
            else ""
        )
        cards.append(f"""<article {attrs}data-font="{escape(str(settings["typeface"]))}" data-effect="{escape(str(settings["condition"]))}" data-layout="{escape(str(r["layout"]))}" data-kind="{escape(str(tag))}" data-tier="{escape(str(level))}" data-parent="{parent}">
        <header><b>P{parent:02} · {TITLES[tag]}</b><small>{escape(str(level.upper()))}</small></header>
        <svg role="img" aria-label="Synthetic {escape(str(tag))} sample" viewBox="0 0 392 298">
        <image href="docs/images/crops/{sid}.png" width="392" height="298"/>{"".join(rect)}</svg>
        <header><code>{escape(ocr["transcript"])}</code><span>{escape(str(settings["typeface"]))} · {escape(str(settings["width"]))} px · JPEG {escape(str(settings["jpeg"]))}</span></header>
        <details><summary>OCR, YOLO and geometry</summary><pre>{escape(yolo)}\n{info}</pre></details></article>""")
    lights = ["day", "night"]

    def sheet(filename, title, subtitle, keys, cols, width):
        grid, put = panel(title, subtitle, cols, len(keys) // cols, width)
        for i, (n, light) in enumerate(keys):
            im, _, _, r, _, _ = images[n, light]
            tier = r["settings"]["difficulty"]
            put(
                i,
                im,
                f"P{n:02}   {light.title()}  /  {r['settings']['condition']}",
                tier.upper(),
                PALETTE[tier],
            )
        grid.save(out / filename)

    if manifest["recipe"]["recipe"] == "pilot-v1":
        keys = [
            (i + offset, k) for i in range(1, 5) for offset in (0, 4) for k in lights
        ]
        for filename, layer, title in [
            ("gallery.png", 0, "Vehicle context"),
            ("annotations.png", 2, "Visible ink boxes"),
        ]:
            grid, put = panel(
                title + "  /  " + manifest["recipe"]["arm"],
                "Motorcycle day and night    /    Car day and night     -     Same parent within each pair. Amber boxes indicate partial support.",
                4,
                4,
                300,
            )
            for j, key in enumerate(keys):
                row = images[key]
                tier = row[3]["settings"]["difficulty"]
                put(
                    j,
                    row[layer],
                    f"P{key[0]:02}   {key[1]}   /   {row[3]['layout']}",
                    tier.upper(),
                    PALETTE[tier],
                )
            grid.save(out / filename)
        html = (ROOT / "docs/gallery-template.html").read_text(encoding="utf8")
        html = html.replace("48 samples", "16 samples").replace("48 crops", "16 crops")
        (output / "preview.html").write_bytes(
            html.replace("<!--CARDS-->", "\n".join(cards)).encode()
        )
        return

    sheet(
        "gallery.png",
        "Two layouts, four stress levels",
        "Each row pairs daylight and night for a motorcycle and a car. From easy to extreme.",
        [(p, k) for i in [1, 5, 9, 10] for p in (i, i + 12) for k in lights],
        4,
        312,
    )
    for light in lights:
        sheet(
            light + "time.png",
            light.title() + "  /  all 24 crops",
            "Motorcycles on the left, cars on the right. Rows progress from clear to partially occluded.",
            [(i + j, light) for i in (1, 4, 7, 10) for j in (0, 1, 2, 12, 13, 14)],
            6,
            279,
        )
    sheet(
        "hard-cases.png",
        "Motion, glare and obstruction",
        "All hard and extreme samples. Each row shows three consecutive day and night pairs.",
        [(i, k) for i in [*range(7, 13), *range(19, 25)] for k in lights],
        6,
        279,
    )
    sheet(
        "day-night.png",
        "Lighting pairs",
        "Same transcript, pose, typeface and camera settings.",
        [(i, k) for i in [1, 14] for k in lights],
        2,
        472,
    )
    grid, put = panel(
        "Typeface comparison",
        "Three independent renders per scene. Same geometry and imaging settings. These controls are outside the 48 samples.",
        3,
        4,
        372,
    )
    for row, (n, k) in enumerate(
        [(1, "day"), (14, "day"), (8, "night"), (21, "night")]
    ):
        _, _, _, r, ocr, _ = images[n, k]
        for j, face in enumerate(FONTS):
            im, *_ = scene(
                ocr["transcript"],
                r["layout"] == "double",
                dict(r["settings"], typeface=face),
                r["seed"],
                manifest["recipe"]["parents"][n - 1][2],
            )
            put(3 * row + j, im, face, f"P{n:02} / {k}")
    grid.save(out / "fonts.png")
    grid, put = panel(
        "From pixels to labels",
        "Color marks instance order. Amber boxes contain partially visible glyphs. The footer is outside the target.",
        2,
        2,
        466,
    )
    rgb, mask, overlay, r, ocr, det = images[11, "day"]
    labels = Image.new("RGB", rgb.size, "#183348")
    draw = ImageDraw.Draw(labels)
    draw.text((16, 12), "OCR    /    " + ocr["transcript"], font=font(25), fill=PAPER)
    draw.text(
        (16, 53),
        "GLYPH        CLASS        VISIBLE         XYXY",
        font=font(15),
        fill=MINT,
    )
    for i, b in enumerate(det["boxes"]):
        for x, val in zip(
            (16, 97, 171, 254),
            (
                ocr["transcript"][i],
                b["class_id"],
                f"{b['visible'] / b['total']:.0%}",
                ", ".join(map(str, b["xyxy"])),
            ),
        ):
            draw.text(
                (x, 78 + i * 23),
                str(val),
                font=font(17),
                fill=colors[i] if x == 16 else PAPER,
            )
    for i, (im, label) in enumerate(
        zip(
            [rgb, mask, overlay, labels],
            [
                "01   Image",
                "02   Ordinal mask",
                "03   Visible bounds",
                "04   Transcript and detections",
            ],
        )
    ):
        put(i, im, label)
    grid.save(out / "annotation-pipeline.png")
    html = (ROOT / "docs/gallery-template.html").read_text(encoding="utf8")
    if domain:
        html = html.replace(
            "<nav>",
            '<nav><select id="vehicle" aria-label="Vehicle"><option value="">All vehicles</option></select><select id="length" aria-label="Length"><option value="">Any length</option></select>',
        )
        keys = [(i, k) for i in range(1, 25) for k in lights]
        for filename, layer, title in [
            ("all.png", 0, "48 views  /  24 matched pairs"),
            ("annotations.png", 2, "Character boxes  /  48 views"),
        ]:
            grid, put = panel(
                title,
                "Motorcycles first, then cars. Adjacent day and night views share a parent. Amber marks partial geometric support.",
                6,
                8,
                229,
            )
            for i, key in enumerate(keys):
                row = images[key]
                put(
                    i,
                    row[layer],
                    f"P{key[0]:02}  {key[1]}",
                    row[3]["settings"]["difficulty"],
                )
            grid.save(out / filename)
    (output / "preview.html").write_bytes(
        html.replace("<!--CARDS-->", "\n".join(cards)).encode()
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("data", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        make(args.data, args.out)
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        cli.exit(1, f"Invalid gallery: {exc}\n")
