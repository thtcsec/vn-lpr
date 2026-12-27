"""Render only the 24 local fictional samples. No network or camera inputs."""

from pathlib import Path
from html import escape
import json
from vn_lpr.camera import Image, ImageDraw, font

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "samples"


def load(file):
    return json.loads(file.read_bytes())


def make():
    m = load(DATA / "manifest.json")
    recipe = m["recipe"]
    size = (1430, 1990)
    sheet = Image.new("RGB", size, "#ebefeb")
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((0, 0, size[0], 102), fill="#112d34")
    draw.text(
        (36, 14),
        "VN-LPR    /    SYNTHETIC CROP STUDY     +     02",
        font=font(21),
        fill="#77e1c9",
    )
    draw.text((36, 41), "Camera conditions", font=font(42), fill="white")
    draw.text(
        (1055, 48), "24 SAMPLES    /    CPU PROTOTYPE", font=font(24), fill="#caf2ea"
    )
    for j in range(4):
        draw.text(
            (36 + 344 * j, 114),
            f"Parent {j + 1:02}    /    " + recipe["parents"][j][1] + " line",
            font=font(22),
            fill="#21545a",
        )
    annotated = sheet.copy()
    cards = []
    for i, p in enumerate(recipe["profiles"]):
        y = 158 + i * 302
        for canvas in [sheet, annotated]:
            d = ImageDraw.Draw(canvas)
            d.text(
                (36, y), f"{i + 1:02}    {p['title']}", font=font(26), fill="#122f36"
            )
            d.text(
                (1115, y + 4),
                f"Sensor proxy {p['width']} px    /    JPEG {p['jpeg']}",
                font=font(19),
                fill="#436364",
            )
        for j, r in enumerate([r for r in m["records"] if r["profile"] == p["key"]]):
            sid = r["id"]
            rgb = Image.open(DATA / "images" / (sid + ".png")).convert("RGB")
            det = load(DATA / "detection" / (sid + ".json"))
            ocr = load(DATA / "ocr" / (sid + ".json"))
            rect = []
            overlay = rgb.copy()
            pen = ImageDraw.Draw(overlay)
            for b, ch in zip(det["boxes"], ocr["transcript"], strict=True):
                left, t, rr, bb = b["xyxy"]
                col = "#ffac25" if b["visible"] < b["total"] else "#00faaf"
                pen.rectangle((left, t, rr - 1, bb - 1), outline=col, width=2)
                rect.append(
                    f'<rect x="{left}" y="{t}" width="{rr - left}" height="{bb - t}" stroke="{col}">'
                    f"<title>{ch} · {b['visible'] / b['total']:.0%} geometric visibility</title></rect>"
                )
            for canvas, im in [(sheet, rgb), (annotated, overlay)]:
                canvas.paste(
                    im.resize((328, 249), Image.Resampling.LANCZOS),
                    (36 + j * 344, y + 37),
                )
            metadata = escape(json.dumps([p, ocr, det, r], indent=2))
            cards.append(f"""<article data-kind="{p["key"]}" data-layout="{r["layout"]}">
            <div class="row"><b>{p["title"]}</b><small>P{j + 1:02} · {r["layout"]}</small></div>
            <svg viewBox="0 0 392 298" role="img" aria-label="Synthetic {r["layout"]} crop">
            <image href="samples/images/{sid}.png" width="392" height="298"/>{"".join(rect)}</svg>
            <div class="row"><code>{ocr["transcript"]}</code><small>{p["width"]} px · JPEG {p["jpeg"]}</small></div>
            <details><summary>Annotations and recipe</summary>
            <a href="samples/masks/{sid}.png">Ordinal mask</a> · <a href="samples/yolo/{sid}.txt">YOLO</a>
            <pre>{metadata}</pre></details></article>""")
    sheet.save(ROOT / "contact.png")
    annotated.save(ROOT / "overlays.png")
    opts = "".join(
        f'<option value="{p["key"]}">{p["title"]}</option>' for p in recipe["profiles"]
    )
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>VN-LPR · Camera study 02</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:3vw;max-width:1480px;color:#103138;background:#edf1ed;
font:16px/1.5 system-ui}h1{font-size:clamp(32px,4vw,58px);letter-spacing:-.05em;line-height:1.1;margin:16px 0}
small{font-size:14px;color:#14645d}p{max-width:74ch}nav,.row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
nav{padding:14px 0;position:sticky;top:0;background:#edf1ed;border-bottom:1px solid #abc1b9;z-index:2}
select{font:inherit;border:1px solid #a1bbb6;padding:6px;background:white;border-radius:5px}
.row{justify-content:space-between}main{margin-top:18px;display:grid;gap:14px;
grid-template-columns:repeat(auto-fit,minmax(min(370px,100%),1fr))}
article{background:white;padding:14px;border-radius:10px;min-width:0;align-self:start}
svg{width:100%;display:block;margin:12px 0}rect{fill:transparent;stroke-width:1.5}
body:not(.boxes) rect{display:none}summary,a{cursor:pointer;color:#07625d}pre{font-size:13px;
white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f3;padding:8px}code{font-size:18px}
details{margin-top:10px}
</style>
<body><small>VN-LPR &nbsp; / &nbsp; STUDY 02 &nbsp; / &nbsp; RESEARCH ALPHA</small>
<h1>Camera conditions</h1><p>24 fictional crops · 4 parents · 6 conditions. Green boxes mark projected
glyphs. Amber marks partial geometric visibility. Hover over a box for its character and visible fraction.
Blur and bloom can extend beyond the boxes. Width denotes the simulated sampling step before enlargement.</p>
<details><summary>Configuration and class order</summary><pre>CONFIG_DATA</pre></details>
<nav><select id="kind" aria-label="Condition"><option value="">All conditions</option>OPTIONS</select>
<select id="layout" aria-label="Layout"><option value="">Both layouts</option><option>double</option><option>single</option></select>
<label><input type="checkbox" id="boxes"> Show annotations</label><b id="count">24 crops</b></nav>
<main>CARDS</main><script>
document.querySelector('nav').addEventListener('change',()=>{
 let n=0;
 document.body.classList.toggle('boxes',document.getElementById('boxes').checked);
 for(const card of document.querySelectorAll('article')){
  card.hidden=[...document.querySelectorAll('select')].some(s=>s.value && card.dataset[s.id]!==s.value);
  if(!card.hidden)n++;
 }
 document.getElementById('count').textContent=n+' crops';
});
</script></body></html>"""
    page = html.replace(
        "CONFIG_DATA", escape(json.dumps([recipe, m["classes"]], indent=2))
    )
    (ROOT / "preview.html").write_bytes(
        page.replace("OPTIONS", opts).replace("CARDS", "".join(cards)).encode()
    )


if __name__ == "__main__":
    make()
