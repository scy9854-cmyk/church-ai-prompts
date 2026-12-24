"""슬라이드 → 그림(PIL). 화면 미리보기와 같은 자리·글꼴로 그린다. 파워포인트 내보내기와 시험에 쓴다."""
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import bars, church, fonts, pages

W, H = 1920, 1080
FIND = {}   # app.py가 넣어 줌: pic(이름), video(이름), logo() → 파일 자리 또는 None
_fonts = {}


def _font(key, size):
    if (key, size) not in _fonts:
        path = fonts.font_file(key) or next(filter(None, map(fonts.font_file, fonts.FONTS)), None)   # 나눔스퀘어가 없으면 있는 한글 글꼴로
        _fonts[key, size] = ImageFont.truetype(path, size) if path else ImageFont.load_default(size)
    return _fonts[key, size]


def frame(path, ffmpeg):
    """영상 가운데쯤 한 장면(없으면 None)."""
    if not (path and ffmpeg):
        return None
    for at in ("1", "0"):
        r = subprocess.run([ffmpeg, "-v", "error", "-ss", at, "-i", path, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode == 0 and r.stdout:
            import io
            return Image.open(io.BytesIO(r.stdout)).convert("RGBA").resize((W, H))
    return None


def layers(s, accent, ffmpeg=None):
    """글자 밑에 깔리는 그림들을 아래부터: [(이름, 그림 또는 파일)…]. 배경이 하나도 없으면 바탕은 투명."""
    out = []
    if s.get("video"):
        still = church.full_path(s["still"]) if s.get("still") else None
        im = still or frame(FIND["video"](s["video"]), ffmpeg)
        if im:
            out.append(("배경", im))
    if s.get("picture") and FIND["pic"](s["picture"]):
        out.append(("그림", FIND["pic"](s["picture"])))
    bg = s.get("bg")
    if bg:
        out.append(("배경", church.full_path(bg["style"]) if bg["kind"] == "church" else pages.draw(bg["kind"], bg.get("style") or "deep", accent)))
    if s.get("logo") and FIND["logo"]():
        b, im = s["logo"], Image.open(FIND["logo"]()).convert("RGBA")
        k = min(b["w"] / im.width, b["h"] / im.height)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        full.alpha_composite(im, (int(b["x"] + (b["w"] - im.width) / 2), int(b["y"] + (b["h"] - im.height) / 2)))
        out.append(("로고", full))
    if s.get("bar") and s["bar"] != "none":
        v = s["bar"]
        out.append(("자막바", (church.render(v) if church.theme_in(v) else church.src_path(v)) if church.is_church(v) else bars.render(v, accent, s.get("tag", False))))
    return [(n, x) for n, x in out if x]


def draw_text(im, t):
    f, size, lh = _font(t.get("font"), int(t["size"])), t["size"], t.get("lh", 1.2)
    asc, desc = f.getmetrics()
    lines = t["text"].split("\n")
    y = t["y"] if t.get("valign") == "top" else t["y"] + (t["h"] - len(lines) * size * lh) / 2
    spots = []
    for ln in lines:
        w = f.getlength(ln)
        x = {"center": t["x"] + (t["w"] - w) / 2, "right": t["x"] + t["w"] - w}.get(t.get("align"), t["x"])
        spots.append((x, y + (size * lh - asc - desc) / 2, ln))
        y += size * lh
    if t.get("shadow"):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        for x, yy, ln in spots:
            d.text((x + 3, yy + 3), ln, font=f, fill=(0, 0, 0, 230))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(im)
    for x, yy, ln in spots:
        d.text((x, yy), ln, font=f, fill=t.get("color") or "#ffffff", **({"stroke_width": 1, "stroke_fill": (0, 0, 0, 150)} if t.get("shadow") else {}))


def slide(s, accent, ffmpeg=None, back=None):
    """한 장 → RGBA 1920×1080. back: 바탕색(없으면 투명)."""
    im = Image.new("RGBA", (W, H), back or (0, 0, 0, 0))
    for _, x in layers(s, accent, ffmpeg):
        x = (Image.open(x) if isinstance(x, str) else x).convert("RGBA")
        im.alpha_composite(x if x.size == (W, H) else x.resize((W, H), Image.LANCZOS))
    for t in s.get("texts", []):
        if t.get("text", "").strip():
            draw_text(im, t)
    return im


def overview(groups, accent, stem, head, ffmpeg=None, pdf=False, cols=5, per=8):
    """[(항목 이름, 장들)] → 가로 5칸 그림 여러 장(또는 PDF 하나). 자막바만 있는 장은 어두운 바탕에."""
    w, h, gap = 372, 209, 12
    f1, f2, f3 = _font("NanumSquareEB", 40), _font("NanumSquareEB", 26), _font("NanumSquareEB", 17)
    rows = []   # (종류, 내용)
    for name, slides in groups:
        rows.append(("head", f"{name}   {len(slides)}장"))
        rows += [("slides", slides[i:i + cols]) for i in range(0, len(slides), cols)]
    pages, page, y, H1 = [], [], 100, 2700
    for i, r in enumerate(rows):
        need = 52 if r[0] == "head" else h + 34
        if y + need + (h + 34 if r[0] == "head" else 0) > H1:
            pages.append(page); page, y = [], 100
        page.append((y, r)); y += need
    if page:
        pages.append(page)
    out = []
    for n, pg in enumerate(pages, 1):
        im = Image.new("RGB", (cols * (w + gap) + 60 - gap, H1 if pdf and len(pages) > 1 else min(H1, pg[-1][0] + h + 60)), "#f4f5f7"); d = ImageDraw.Draw(im)
        d.text((30, 30), f"{head}   {n}/{len(pages)}", font=f1, fill="#14202c")
        for y, (kind, x) in pg:
            if kind == "head":
                d.text((30, y + 16), x, font=f2, fill="#0a5ea8"); continue
            for k, s in enumerate(x):
                im.paste(slide(s, accent, ffmpeg, back=(43, 46, 52, 255)).convert("RGB").resize((w, h), Image.LANCZOS), (30 + k * (w + gap), y))
                d.text((32 + k * (w + gap), y + h + 5), s["name"].replace("\n", " ")[:26], font=f3, fill="#5b6672")
        out.append(im)
    if pdf:
        out[0].save(stem + ".pdf", save_all=True, append_images=out[1:], resolution=150)
        return [stem + ".pdf"]
    files = []
    for n, im in enumerate(out, 1):
        p = f"{stem}{'' if len(out) == 1 else f'_{n}'}.jpg"; im.save(p, quality=86); files.append(p)
    return files
