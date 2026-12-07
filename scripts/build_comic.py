#!/usr/bin/env python3
"""Assemble existing comic art and editable lettering. No network or AI calls.

Run from the project directory:
    python3 scripts/build_comic.py storyboards/pilot_layout.json

The source PNGs are read only. PDF output is an RGB review proof, not a
printer-certified PDF/X. Coordinates in the JSON use a top-left origin.
"""
from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
import hashlib
import html
import json
import math
from pathlib import Path
import re
import sys
import tempfile

try:
    from PIL import Image
    import fitz
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
except ImportError as exc:
    raise SystemExit(
        "Missing Python dependency: " + str(exc) + "\n"
        "Use a Python environment containing Pillow, reportlab and PyMuPDF. "
        "This script never installs packages or contacts the network."
    )

FONT_NAMES = {"regular": "ComicDejaVu", "bold": "ComicDejaVuBold"}
FONT_FILES = {"regular": "DejaVuSans.ttf", "bold": "DejaVuSans-Bold.ttf"}
MM = 72.0 / 25.4


def fail(message: str) -> None:
    raise ValueError(message)


def number(value, name: str) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        fail(f"{name} must be a finite number")
    return float(value)


def colour(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        fail(f"Invalid colour: {value!r}; use #RRGGBB")
    return value


def text_width(text: str, weight: str, size: float) -> float:
    return pdfmetrics.stringWidth(text, FONT_NAMES[weight], size)


def wrap_text(text: str, width: float, size: float, weight: str) -> list[str]:
    result: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            result.append("")
            continue
        line = ""
        for word in words:
            if text_width(word, weight, size) > width + 0.1:
                fail(f"Word does not fit ({width:.1f}px available): {word!r}")
            proposed = f"{line} {word}" if line else word
            if text_width(proposed, weight, size) <= width + 0.1:
                line = proposed
            else:
                result.append(line)
                line = word
        result.append(line)
    return result


def bubble_path(x, y, w, h, radius, tail=None):
    """Return one closed outline; tail is integrated, with no crossing base line."""
    r = min(radius, w / 3, h / 3)
    k = 0.5522847498307936
    commands = [("M", x + r, y)]
    attachment = None
    if tail is not None:
        tx, ty = tail
        cx, cy = x + w / 2, y + h / 2
        dx, dy = tx - cx, ty - cy
        if x <= tx <= x + w and y <= ty <= y + h:
            fail("A speech tail tip must be outside its bubble")
        if abs(dx) / (w / 2) > abs(dy) / (h / 2):
            side = "right" if dx > 0 else "left"
            mid = min(y + h - r - 12, max(y + r + 12, ty))
        else:
            side = "bottom" if dy > 0 else "top"
            mid = min(x + w - r - 12, max(x + r + 12, tx))
        attachment = side, mid, tx, ty

    def edge(side, end_x, end_y):
        if attachment and attachment[0] == side:
            _, mid, tx, ty = attachment
            half = min(11.0, (w if side in ("top", "bottom") else h) * 0.08)
            if side == "top":
                commands.extend([("L", mid-half, y), ("L", tx, ty), ("L", mid+half, y)])
            elif side == "right":
                commands.extend([("L", x+w, mid-half), ("L", tx, ty), ("L", x+w, mid+half)])
            elif side == "bottom":
                commands.extend([("L", mid+half, y+h), ("L", tx, ty), ("L", mid-half, y+h)])
            else:
                commands.extend([("L", x, mid+half), ("L", tx, ty), ("L", x, mid-half)])
        commands.append(("L", end_x, end_y))

    edge("top", x+w-r, y)
    commands.append(("C", x+w-r+k*r, y, x+w, y+r-k*r, x+w, y+r))
    edge("right", x+w, y+h-r)
    commands.append(("C", x+w, y+h-r+k*r, x+w-r+k*r, y+h, x+w-r, y+h))
    edge("bottom", x+r, y+h)
    commands.append(("C", x+r-k*r, y+h, x, y+h-r+k*r, x, y+h-r))
    edge("left", x, y+r)
    commands.append(("C", x, y+r-k*r, x+r-k*r, y, x+r, y))
    commands.append(("Z",))
    return commands


def svg_path(commands) -> str:
    return " ".join(c[0] + (" " + " ".join(f"{v:.3f}" for v in c[1:]) if len(c)>1 else "") for c in commands)


@dataclass
class Label:
    id: str
    speaker: str
    kind: str
    x: float
    y: float
    w: float
    h: float
    size: float
    weight: str
    fill: str
    ink: str
    stroke: str
    stroke_width: float
    align: str
    lines: list[str]
    baseline: float
    line_height: float
    padding: float
    commands: list


def prepare_label(raw: dict, page_id: str, pw: float, ph: float) -> Label:
    label_id = str(raw.get("id", "unnamed"))
    name = f"{page_id}/{label_id}"
    kind = raw.get("kind", "speech")
    if kind not in ("speech", "caption"):
        fail(f"{name}: kind must be speech or caption")
    x, y, w, h = [number(raw[k], f"{name}.{k}") for k in ("x", "y", "w", "h")]
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x+w > pw+0.01 or y+h > ph+0.01:
        fail(f"{name}: label rectangle is outside the page or has invalid dimensions")
    size = number(raw.get("font_size", 24), f"{name}.font_size")
    pad = number(raw.get("padding", 15), f"{name}.padding")
    leading = number(raw.get("line_height", size*1.22), f"{name}.line_height")
    if size <= 0 or pad < 0 or leading <= 0 or 2*pad >= min(w,h):
        fail(f"{name}: invalid font_size, padding or line_height")
    weight = raw.get("font_weight", "regular")
    if weight not in FONT_NAMES:
        fail(f"{name}: font_weight must be regular or bold")
    text = raw.get("text", "")
    if not isinstance(text, str) or not text.strip():
        fail(f"{name}: nonempty text is required")
    if "lines" in raw:
        lines = raw["lines"]
        if not isinstance(lines, list) or not lines or not all(isinstance(s, str) for s in lines):
            fail(f"{name}: lines must be a nonempty string array")
        normalized = lambda t: " ".join(t.split())
        if normalized(" ".join(lines)) != normalized(text):
            fail(f"{name}: manual lines differ from text")
    else:
        lines = wrap_text(text, w-2*pad, size, weight)
    for line in lines:
        if text_width(line, weight, size) > w-2*pad+0.1:
            fail(f"{name}: text overflows horizontally: {line!r}")
    ascent, descent = pdfmetrics.getAscentDescent(FONT_NAMES[weight], size)
    block_h = ascent-descent + (len(lines)-1)*leading
    if block_h > h-2*pad+0.1:
        fail(f"{name}: text needs {block_h+2*pad:.1f}px height, has {h:.1f}px")
    baseline = y+(h-block_h)/2+ascent
    align = raw.get("align", "center" if kind=="speech" else "left")
    if align not in ("center", "left"):
        fail(f"{name}: align must be left or center")
    tail = raw.get("tail")
    if tail is not None:
        if kind != "speech" or not isinstance(tail, list) or len(tail) != 2:
            fail(f"{name}: only speech supports tail: [x,y]")
        tail = [number(v, f"{name}.tail") for v in tail]
        if not (0 <= tail[0] <= pw and 0 <= tail[1] <= ph):
            fail(f"{name}: tail tip is outside the page")
    dark = kind == "caption" and raw.get("theme") == "dark"
    return Label(
        label_id, str(raw.get("speaker", "")), kind, x,y,w,h,size,weight,
        colour(raw.get("fill", "#25211F" if dark else "#F8F1E6")),
        colour(raw.get("text_color", "#FAF3E8" if dark else "#241D18")),
        colour(raw.get("stroke", "#251E19")),
        number(raw.get("stroke_width", 2.2), f"{name}.stroke_width"),
        align, lines, baseline, leading, pad,
        bubble_path(x,y,w,h,18 if kind=="speech" else 4,tail),
    )


def check_glyphs(labels: list[Label]) -> None:
    for label in labels:
        face = pdfmetrics.getFont(FONT_NAMES[label.weight]).face
        missing = {c for c in "".join(label.lines) if ord(c) not in face.charToGlyph and not c.isspace()}
        if missing:
            fail(f"{label.id}: font lacks these characters: {''.join(sorted(missing))}")


def draw_pdf_label(c: canvas.Canvas, label: Label, page_h: float):
    p = c.beginPath()
    for cmd in label.commands:
        if cmd[0]=="M": p.moveTo(cmd[1],page_h-cmd[2])
        elif cmd[0]=="L": p.lineTo(cmd[1],page_h-cmd[2])
        elif cmd[0]=="C": p.curveTo(cmd[1],page_h-cmd[2],cmd[3],page_h-cmd[4],cmd[5],page_h-cmd[6])
        else: p.close()
    c.setFillColor(HexColor(label.fill));c.setStrokeColor(HexColor(label.stroke));c.setLineWidth(label.stroke_width)
    c.drawPath(p,stroke=1,fill=1)
    c.setFont(FONT_NAMES[label.weight],label.size);c.setFillColor(HexColor(label.ink))
    for i,line in enumerate(label.lines):
        by=page_h-label.baseline-i*label.line_height
        if label.align=="center": c.drawCentredString(label.x+label.w/2,by,line)
        else: c.drawString(label.x+label.padding,by,line)


def write_svg(path: Path, image_path: Path, labels: list[Label], width, height, css: str, title: str, footer: str):
    image_data=base64.b64encode(image_path.read_bytes()).decode("ascii")
    ext=Image.open(image_path).format.lower()
    mime="image/jpeg" if ext in ("jpg","jpeg") else "image/png"
    e=html.escape
    chunks=[f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="{width:g}" height="{height:g}" viewBox="0 0 {width:g} {height:g}">',
            f'<title>{e(title)}</title>',f'<defs><style>{css}</style></defs>',
            '<rect width="100%" height="100%" fill="#FAF6EE"/>',
            '<g id="artwork" data-role="read-only-artwork">',
            f'<image x="0" y="0" width="{width:g}" height="{height:g}" preserveAspectRatio="xMidYMid meet" href="data:{mime};base64,{image_data}"/>','</g>',
            '<g id="lettering" data-role="editable-lettering">']
    for label in labels:
        chunks.extend([f'<g id="{e(label.id,quote=True)}" data-kind="{label.kind}" data-speaker="{e(label.speaker,quote=True)}">',
            f'<path d="{svg_path(label.commands)}" fill="{label.fill}" stroke="{label.stroke}" stroke-width="{label.stroke_width:g}"/>'])
        x=label.x+label.w/2 if label.align=="center" else label.x+label.padding
        anchor="middle" if label.align=="center" else "start"
        fw="700" if label.weight=="bold" else "400"
        chunks.append(f'<text font-family="ComicDejaVu, DejaVu Sans, sans-serif" font-size="{label.size:g}" font-weight="{fw}" fill="{label.ink}" text-anchor="{anchor}">')
        for i,line in enumerate(label.lines):
            chunks.append(f'<tspan x="{x:g}" y="{label.baseline+i*label.line_height:g}">{e(line)}</tspan>')
        chunks.extend(['</text>','</g>'])
    chunks.append('</g>')
    if footer:
        chunks.append(f'<text x="{width/2:g}" y="{height-7:g}" font-family="ComicDejaVu, DejaVu Sans, sans-serif" font-size="12" fill="#4C4138" text-anchor="middle">{e(footer)}</text>')
    chunks.append('</svg>')
    path.write_text("\n".join(chunks),encoding="utf-8")


def build(layout_path: Path, root: Path) -> dict:
    data=json.loads(layout_path.read_text(encoding="utf-8"))
    width=number(data.get("width",1024),"width");height=number(data.get("height",1536),"height")
    if width<=0 or height<=0: fail("Page dimensions must be positive")
    physical_w=number(data.get("trim_width_mm",170),"trim_width_mm")
    physical_h=number(data.get("trim_height_mm",255),"trim_height_mm")
    if physical_w<=0 or physical_h<=0 or abs(physical_w/physical_h-width/height)>0.001:
        fail("Physical trim and coordinate aspect ratios must match")
    font_dir=root/"assets/fonts"
    css=[]
    for weight,filename in FONT_FILES.items():
        font_path=font_dir/filename
        if not font_path.is_file(): fail(f"Bundled font not found: {font_path}")
        pdfmetrics.registerFont(TTFont(FONT_NAMES[weight],str(font_path)))
        encoded=base64.b64encode(font_path.read_bytes()).decode("ascii")
        css.append(f'@font-face {{ font-family: ComicDejaVu; font-style: normal; font-weight: {700 if weight=="bold" else 400}; src: url(data:font/ttf;base64,{encoded}) format("truetype"); }}')
    pages=data.get("pages",[])
    if not isinstance(pages,list) or not pages: fail("pages must be a nonempty array")
    prepared=[];seen=set();warnings=[]
    for i,page in enumerate(pages,1):
        page_id=str(page.get("id",f"p{i:03d}"))
        if not re.fullmatch(r"[A-Za-z0-9_-]+",page_id) or page_id in seen: fail(f"Invalid or duplicate page id: {page_id}")
        seen.add(page_id)
        img=(root/page["image"]).resolve()
        if not img.is_file(): fail(f"{page_id}: missing art {img}")
        with Image.open(img) as im:
            iw,ih=im.size
            if im.format not in ("PNG","JPEG"): fail(f"{page_id}: use PNG or JPEG artwork")
            if abs((iw/ih)/(width/height)-1)>0.02:
                fail(f"{page_id}: art ratio {iw}:{ih} differs from page {width:g}:{height:g}; supply matching art, no automatic crop is allowed")
        labels=[prepare_label(label,page_id,width,height) for label in page.get("labels",[])]
        if len({l.id for l in labels}) != len(labels): fail(f"{page_id}: duplicate label IDs")
        check_glyphs(labels)
        for a_index,a in enumerate(labels):
            for b in labels[a_index+1:]:
                if max(a.x,b.x)<min(a.x+a.w,b.x+b.w) and max(a.y,b.y)<min(a.y+a.h,b.y+b.h):
                    warnings.append(f"{page_id}: label rectangles overlap: {a.id}, {b.id}")
        dpi=min(iw/(physical_w/25.4),ih/(physical_h/25.4))
        prepared.append({"id":page_id,"image":img,"labels":labels,"footer":str(page.get("footer","")),"name":f"page_{i:03d}","pixels":[iw,ih],"effective_dpi":round(dpi,1),"sha256":hashlib.sha256(img.read_bytes()).hexdigest()})
    namespace=str(data.get("output_namespace", ""))
    if namespace and not re.fullmatch(r"[A-Za-z0-9_-]+",namespace):
        fail("output_namespace must contain only letters, digits, underscores or hyphens")
    out=root/"exports";editable=root/"pages/editable"
    if namespace:
        out=out/namespace;editable=editable/namespace
    out.mkdir(parents=True,exist_ok=True);editable.mkdir(parents=True,exist_ok=True)
    title=str(data.get("title","Comic pilot"));author=str(data.get("author",""))
    # Keep temporary derivatives on the project filesystem for atomic replacement.
    with tempfile.TemporaryDirectory(prefix=".comic-proof-", dir=out) as temp_dir:
        temp=Path(temp_dir)
        proof=temp/"comic_pilot.pdf"
        c=canvas.Canvas(str(proof),pagesize=(physical_w*MM,physical_h*MM),pageCompression=1)
        c.setTitle(title+" — review proof");c.setAuthor(author)
        c.setSubject("RGB comic review proof. Editable lettering. Not print-ready PDF/X.")
        scale=physical_w*MM/width
        for p in prepared:
            c.saveState();c.scale(scale,scale)
            c.setFillColor(HexColor("#FAF6EE"));c.rect(0,0,width,height,stroke=0,fill=1)
            iw,ih=p["pixels"];factor=min(width/iw,height/ih);dw,dh=iw*factor,ih*factor
            c.drawImage(str(p["image"]),(width-dw)/2,(height-dh)/2,width=dw,height=dh,mask="auto")
            for label in p["labels"]: draw_pdf_label(c,label,height)
            if p["footer"]:
                c.setFont(FONT_NAMES["regular"],12);c.setFillColor(HexColor("#4C4138"));c.drawCentredString(width/2,7,p["footer"])
            c.restoreState();c.showPage()
            write_svg(temp/f'{p["name"]}.svg',p["image"],p["labels"],width,height,"\n".join(css),f'{title} — {p["id"]}',p["footer"])
        c.save()
        doc=fitz.open(proof)
        if len(doc)!=len(prepared): fail("PDF page count validation failed")
        for i,p in enumerate(prepared):
            text=doc[i].get_text()
            expected=[line for label in p["labels"] for line in label.lines if line.strip()]
            normalized=" ".join(text.split())
            for line in expected:
                if " ".join(line.split()) not in normalized:
                    fail(f'{p["id"]}: selectable PDF text validation failed for {line!r}')
            raster_scale=width/doc[i].rect.width
            doc[i].get_pixmap(matrix=fitz.Matrix(raster_scale,raster_scale),alpha=False).save(temp/f'{p["name"]}_preview.png')
        doc.close()
        # Move only verified outputs; source art and source layout remain unchanged.
        for p in prepared:
            (temp/f'{p["name"]}.svg').replace(editable/f'{p["name"]}.svg')
            (temp/f'{p["name"]}_preview.png').replace(out/f'{p["name"]}_preview.png')
        proof.replace(out/"comic_pilot.pdf")
    manifest={"status":"review_proof","print_ready":False,"colour":"RGB","trim_mm":[physical_w,physical_h],"coordinate_size":[width,height],"source_layout":str(layout_path.relative_to(root)) if layout_path.is_relative_to(root) else str(layout_path),"pages":[{"id":p["id"],"source_image":str(p["image"].relative_to(root)) if p["image"].is_relative_to(root) else str(p["image"]),"source_sha256":p["sha256"],"pixels":p["pixels"],"effective_dpi":p["effective_dpi"],"svg":str((editable/f'{p["name"]}.svg').relative_to(root)),"preview":str((out/f'{p["name"]}_preview.png').relative_to(root)),"label_count":len(p["labels"])} for p in prepared],"pdf":str((out/"comic_pilot.pdf").relative_to(root)),"warnings":warnings}
    (out/"build_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout",type=Path,help="JSON with page backgrounds and editable lettering")
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1],help="Project root (default: parent of scripts)")
    args=parser.parse_args()
    root=args.root.resolve()
    layout=args.layout.resolve() if args.layout.is_absolute() or args.layout.exists() else (root/args.layout).resolve()
    try:
        manifest=build(layout,root)
    except (ValueError,KeyError,OSError,json.JSONDecodeError) as exc:
        print(f"BUILD FAILED: {exc}",file=sys.stderr)
        return 2
    print(json.dumps({"pdf":str(root/manifest["pdf"]),"pages":len(manifest["pages"]),"print_ready":False,"warnings":manifest["warnings"]},ensure_ascii=False,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
