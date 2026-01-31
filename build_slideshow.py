from pypdf import PdfReader
import re
import html
import os
import fitz
from typing import Optional

PDF_PATH = "/Users/mpalenque/LAMINARFINAL/2026. LAMINAR V1.pdf"
OUT_PATH = "/Users/mpalenque/LAMINARFINAL/laminar-slideshow.html"


def clean_lines(lines):
    cleaned = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        line = re.sub(r"[\U0001F300-\U0001FAFF\U00002700-\U000027BF\U0001F1E6-\U0001F1FF\u2600-\u26FF\uFE0F]", "", line)
        if not line.strip():
            cleaned.append("")
            i += 1
            continue
        if i + 1 < len(lines):
            nxt = lines[i + 1].lstrip()
            if line.endswith("-") and nxt and re.match(r"^[a-z]", nxt):
                line = line[:-1] + nxt
                i += 2
                cleaned.append(line)
                continue
            if (
                nxt
                and re.search(r"[A-Za-z]$", line)
                and re.match(r"^[a-z]", nxt)
                and not re.search(r"[.!?;:,]$", line)
            ):
                line = line + " " + nxt
                i += 2
                cleaned.append(line)
                continue
        cleaned.append(line)
        i += 1
    return cleaned


def is_bullet(line: str) -> bool:
    s = line.strip()
    return s.startswith(("●", "•", "-", "–", "—")) or re.match(
        r"^([0-9]+[.]|[A-Z][.][0-9]+[.]?|[A-Z][.])", s
    )


def split_blocks(blocks):
    total = sum(len(item if isinstance(item, str) else " ".join(item)) for _, item in blocks)
    target = total / 2 if total else 0
    left, right = [], []
    running = 0
    for kind, content in blocks:
        length = len(content if isinstance(content, str) else " ".join(content))
        if running < target:
            left.append((kind, content))
            running += length
        else:
            right.append((kind, content))
    return left, right


def normalize_text(text: str) -> str:
    text = text.replace("hps", "https")
    text = text.replace("hʈps", "https")
    text = re.sub(r"h\s*[:]/\s*/", "http://", text)
    text = re.sub(r"https\s*[:]/\s*/", "https://", text)
    text = re.sub(r"http\s*[:]/\s*/", "http://", text)
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    return text


def linkify(text: str) -> str:
    def repl(match):
        url = match.group(0)
        href = url
        if url.startswith("www."):
            href = "https://" + url
        return f'<a href="{html.escape(href)}" target="_blank" rel="noopener">{html.escape(url)}</a>'

    text = normalize_text(text)
    text = re.sub(r"(https?://[^\s)]+|www\.[^\s)]+)", repl, text)
    return text


def render_blocks(blocks, first_paragraph_class: Optional[str] = None):
    parts = []
    for kind, content in blocks:
        if kind == "p":
            parts.append(f"<p>{linkify(content)}</p>")
        else:
            items = "".join(f"<li>{linkify(i)}</li>" for i in content)
            parts.append(f"<ul>{items}</ul>")
    return "".join(parts)


def extract_images(pdf_path: str, out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    pages = {}
    for page_index, page in enumerate(doc, start=1):
        page_info = []
        page_dict = page.get_text("dict")
        page_width = page.rect.width
        page_height = page.rect.height
        for block_index, block in enumerate(page_dict.get("blocks", [])):
            if block.get("type") != 1:
                continue
            bbox = block.get("bbox", [0, 0, 0, 0])
            image_bytes = block.get("image")
            ext = block.get("ext", "png")
            if not image_bytes:
                continue
            filename = f"slide-{page_index:02d}-img-{block_index:02d}.{ext}"
            out_path = os.path.join(out_dir, filename)
            with open(out_path, "wb") as f:
                f.write(image_bytes)
            x0, y0, x1, y1 = bbox
            left = (x0 / page_width) * 100
            top = (y0 / page_height) * 100
            width = ((x1 - x0) / page_width) * 100
            height = ((y1 - y0) / page_height) * 100
            page_info.append(
                {
                    "src": f"pdf-images/{filename}",
                    "style": f"left:{left:.3f}%; top:{top:.3f}%; width:{width:.3f}%; height:{height:.3f}%;",
                    "width": width,
                    "height": height,
                    "page": page_index,
                }
            )
        pages[page_index] = page_info
    return pages


def build_slides(reader: PdfReader, images_by_page):
    slides = []
    total = len(reader.pages)
    for idx, page in enumerate(reader.pages, 1):
        if idx == 2:
            continue
        text = page.extract_text(extraction_mode="layout") or ""
        text = re.sub(r"[\U0001F300-\U0001FAFF\U00002700-\U000027BF\U0001F1E6-\U0001F1FF\u2600-\u26FF\uFE0F]", "", text)
        lines = clean_lines(text.splitlines())
        nonempty = [l for l in lines if l.strip()]
        title = nonempty[0] if nonempty else ""
        body_lines = []
        if nonempty:
            start = lines.index(nonempty[0])
            body_lines = lines[start + 1 :]

        blocks = []
        para = []
        bullets = []

        for line in body_lines:
            if not line.strip():
                if para:
                    blocks.append(("p", " ".join(para)))
                    para = []
                if bullets:
                    blocks.append(("ul", bullets))
                    bullets = []
                continue
            if is_bullet(line):
                if para:
                    blocks.append(("p", " ".join(para)))
                    para = []
                bullets.append(line.strip())
            else:
                if bullets:
                    blocks.append(("ul", bullets))
                    bullets = []
                para.append(line.strip())

        if para:
            blocks.append(("p", " ".join(para)))
        if bullets:
            blocks.append(("ul", bullets))

        char_count = sum(len(l) for l in body_lines)
        has_body = bool(blocks)

        if char_count < 160:
            layout = "hero"
        elif char_count < 900:
            layout = "standard"
        else:
            layout = "dense"

        use_two_cols = char_count > 1100 or sum(1 for k, _ in blocks if k == "ul") > 1
        variant = str(idx % 4 + 1)

        if use_two_cols:
            left, right = split_blocks(blocks)
            body_html = (
                f"<div class=\"cols\"><div class=\"col\">{render_blocks(left)}</div>"
                f"<div class=\"col\">{render_blocks(right)}</div></div>"
            )
        else:
            body_html = render_blocks(blocks)

        if idx == 3:
            marker = "creative wandering"
            t_low = title.lower()
            if marker in t_low:
                cut = t_low.index(marker) + len(marker)
                remainder = title[cut:].strip()
                title = title[:cut].strip()
                if remainder:
                    blocks.insert(0, ("p", remainder))
                    body_html = render_blocks(blocks)

        title_only = " title-only" if not has_body else ""
        media_blocks = images_by_page.get(idx, [])
        if idx == 1:
            media_blocks = [
                m
                for m in media_blocks
                if m.get("width", 0) >= 6 and m.get("height", 0) >= 6
            ]
        media_html = ""
        has_media = bool(media_blocks)
        if has_media:
            media_html = (
                "<div class=\"media-col\"><div class=\"media-layer\">"
                + "".join(
                    f"<img class=\"media-img\" src=\"{m['src']}\" style=\"{m['style']}\" alt=\"\" />"
                    for m in media_blocks
                )
                + "</div></div>"
            )

        media_class = " has-media" if has_media else ""
        slides.append(
            "".join(
                [
                    f"<section class=\"slide layout-{layout} variant-{variant}{title_only}{media_class}\" data-index=\"{idx}\">",
                    "<div class=\"content-col\">",
                    "<div class=\"content\">",
                    f"<h1>{html.escape(title)}</h1>",
                    f"<div class=\"body\">{body_html}</div>",
                    "</div>",
                    "</div>",
                    media_html,
                    "</section>",
                ]
            )
        )
    return slides


CSS = """
:root{--pine:#0A211F;--cloud:#F7F9F2;--spark:#D8FF85;}
*{box-sizing:border-box;}
html,body{height:100%;margin:0;}
body{font-family:"Inter Tight",system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial; background:var(--pine); color:var(--cloud); overflow:hidden;}
#deck{position:relative; width:100vw; height:100vh;}
.slide{position:absolute; inset:0; padding:6vh 6vw; display:flex; align-items:center; justify-content:center; opacity:0; transform:scale(1.02); transition:opacity .6s ease, transform .6s ease; background:var(--pine);}
.slide.active{opacity:1; transform:scale(1);}
.content{position:relative; max-width:none; width:100%; padding:0; max-height:none; overflow:visible;}
.content-col{width:100%; display:flex; align-items:center; height:100%;}
.slide.has-media{display:grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap:4.5vw; align-items:center;}
.slide h1{margin:0 0 18px 0; font-weight:400; line-height:.98; letter-spacing:-.03em; font-size:clamp(38px,5vw,86px); color:var(--cloud);}
.body{font-size:clamp(16px,1.5vw,22px); line-height:1.7; color:rgba(247,249,242,.9); max-width:60ch;}
.body p{margin:0 0 14px 0;}
.body p + p{margin-top:14px;}
.body ul{margin:0 0 14px 20px; padding:0;}
.body li{margin:0 0 8px 0;}
.body em,.body i{font-family:"Instrument Serif",serif; font-style:italic;}
.body a{color:var(--spark); text-decoration:none; border-bottom:1px solid rgba(216,255,133,.5);} 
.body a:hover{border-bottom-color:rgba(216,255,133,1);} 
.layout-hero .body{font-size:clamp(18px,2vw,26px);}
.layout-hero h1{font-size:clamp(52px,7vw,110px); letter-spacing:-.035em;}
.layout-dense .body{font-size:clamp(14px,1.35vw,18px);}
.layout-dense h1{font-size:clamp(28px,3.6vw,48px);}
.title-only .body{display:none;}
.cols{display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:36px;}
.media-col{width:100%; height:100%; position:relative; display:flex; align-items:center;}
.media-layer{position:relative; width:100%; height:70vh; pointer-events:none;}
.media-img{position:absolute; object-fit:cover; border-radius:8px; box-shadow:0 10px 40px rgba(0,0,0,.25);}
.slide[data-index="1"] .media-img{object-fit:contain; background:rgba(0,0,0,.08);}
.slide[data-index="3"] .media-img{left:5% !important; top:5% !important; width:90% !important; height:90% !important; transform:none;}
.controls{position:fixed; right:24px; bottom:24px; display:flex; gap:10px; z-index:10;}
button{background:rgba(10,33,31,.9); color:var(--cloud); border:1px solid rgba(247,249,242,.22); padding:10px 14px; border-radius:999px; font-size:13px; letter-spacing:.06em; text-transform:uppercase; cursor:pointer;}
button:hover{background:rgba(42,78,69,.95); color:var(--spark); border-color:rgba(216,255,133,.35);}
#counter{position:fixed; left:24px; bottom:24px; color:rgba(247,249,242,.7); font-size:13px; letter-spacing:.12em; text-transform:uppercase;}
@media (max-width:900px){.content{padding:0 4vw;} .body{font-size:16px;} .cols{grid-template-columns:1fr;}}
"""

JS = """
const slides = Array.from(document.querySelectorAll('.slide'));
let index = 0;
const counter = document.getElementById('counter');
function show(i){
  slides.forEach(s=>s.classList.remove('active'));
  index = (i + slides.length) % slides.length;
  slides[index].classList.add('active');
  counter.textContent = `${index+1} / ${slides.length}`;
}
function next(){ show(index+1); }
function prev(){ show(index-1); }
window.addEventListener('keydown', (e)=>{
  if(e.key === 'ArrowRight' || e.key === 'PageDown' || e.key === ' '){ next(); }
  if(e.key === 'ArrowLeft' || e.key === 'PageUp'){ prev(); }
});
let startX = null;
window.addEventListener('touchstart', e=>{ startX = e.touches[0].clientX; });
window.addEventListener('touchend', e=>{ if(startX===null) return; const dx = e.changedTouches[0].clientX - startX; if(Math.abs(dx) > 40){ dx < 0 ? next() : prev(); } startX=null; });
show(0);

async function exportPPTX(){
    const pptx = new PptxGenJS();
    pptx.layout = 'LAYOUT_WIDE';
    slides.forEach((slide)=>{
        const s = pptx.addSlide();
        s.addShape(pptx.ShapeType.rect, {x:0,y:0,w:13.333,h:7.5, fill:{color:'0A211F'}});
        const title = slide.querySelector('h1')?.innerText || '';
        const body = slide.querySelector('.body')?.innerText || '';
        s.addText(title, {x:0.6,y:0.5,w:12.1,h:1.0,fontSize:32,color:'F7F9F2',fontFace:'Inter Tight',bold:false});
        s.addText(body, {x:0.6,y:1.5,w:12.1,h:5.7,fontSize:16,color:'F7F9F2',fontFace:'Inter Tight',valign:'top',lineSpacingMultiple:1.2});
    });
    await pptx.writeFile({ fileName: 'laminar-slides.pptx' });
}
window.exportPPTX = exportPPTX;
"""


def main():
    reader = PdfReader(PDF_PATH)
    images_by_page = extract_images(PDF_PATH, "/Users/mpalenque/LAMINARFINAL/pdf-images")
    if 2 in images_by_page:
        moved = images_by_page[2]
        if moved:
            cols = 1 if len(moved) == 1 else 2
            rows = (len(moved) + cols - 1) // cols
            cell_w = 34
            cell_h = 28 if rows == 1 else 22
            start_left = 60
            start_top = 16
            for i, m in enumerate(moved):
                r = i // cols
                c = i % cols
                left = start_left + c * (cell_w + 3)
                top = start_top + r * (cell_h + 6)
                m["style"] = f"left:{left:.3f}%; top:{top:.3f}%; width:{cell_w:.3f}%; height:{cell_h:.3f}%;"
        images_by_page.setdefault(1, []).extend(moved)
        del images_by_page[2]
    if 1 in images_by_page and images_by_page[1]:
        media = images_by_page[1]
        count = len(media)
        if count == 1:
            media[0]["style"] = "left:7%; top:12%; width:86%; height:76%;"
        elif count == 2:
            media[0]["style"] = "left:6%; top:8%; width:88%; height:42%;"
            media[1]["style"] = "left:6%; top:52%; width:88%; height:42%;"
        else:
            gap = 4
            cell_h = (100 - gap * (count + 1)) / count
            for i, m in enumerate(media):
                top = gap + i * (cell_h + gap)
                m["style"] = f"left:6%; top:{top:.3f}%; width:88%; height:{cell_h:.3f}%;"
    slides = build_slides(reader, images_by_page)
    html_doc = f"""<!doctype html>
<html lang=\"es\">
<head>
<meta charset=\"utf-8\">
<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
<title>Laminar — Slideshow</title>
<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">
<link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>
<link href=\"https://fonts.googleapis.com/css2?family=Inter+Tight:wght@300;400;500;600;700&family=Instrument+Serif:ital@0;1&display=swap\" rel=\"stylesheet\">
<style>{CSS}</style>
</head>
<body>
<div id=\"deck\">{''.join(slides)}</div>
<div id=\"counter\"></div>
<div class=\"controls\">
  <button onclick=\"prev()\">◀</button>
  <button onclick=\"next()\">▶</button>
  <button onclick=\"exportPPTX()\">Exportar a PPTX</button>
</div>
<script src=\"https://unpkg.com/pptxgenjs@3.12.0/dist/pptxgen.bundle.js\"></script>
<script>{JS}</script>
</body>
</html>
"""
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"Generated {len(slides)} slides -> {OUT_PATH}")


if __name__ == "__main__":
    main()
