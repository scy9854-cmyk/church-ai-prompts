"""우리 교회 구성에 새 디자인을 테마처럼 입힌다(12/8).

지금 바 그림(원본)에서 판 자리·꼬리표 자리·색(꼬리표 아이보리, 판 위/아래 색, 금색 선)·교회 문양을 읽어
같은 자리·같은 색으로 디자인만 바꿔 다시 그린다. 그래서 글 자리(church.BARS)는 그대로 맞는다.
- 테마: original(지금 그림) · slant(사선 띠) · glow(빛줄기) · duo(겹친 판) · corner(모서리 선)
- 전체화면 말씀(fp_*)·바 없는 그늘(special*)은 테마와 상관없이 원본.
"""
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from . import fonts

W, H = 1920, 1080
THEMES = {"original": "지금 그림", "slant": "사선 띠", "glow": "빛줄기", "duo": "겹친 판", "corner": "모서리 선"}
GOLD = (236, 200, 120)
FONT = fonts.font_file("NanumSquareEB") or ""   # 윈도우·맥 글꼴 폴더에서 찾음
_cache = {}


def themable(bar):
    f = bar["file"]
    return f.startswith("lt_") and not bar.get("shadow")


def _mul(a, b):
    return ImageChops.multiply(a, b)


def _analyze(src):
    """원본에서 판·꼬리표 자리, 색, 문양을 읽는다."""
    if src in _cache:
        return _cache[src]
    im = Image.open(src).convert("RGBA")
    a = im.getchannel("A")
    solid = a.point(lambda v: 255 if v > 200 else 0)
    bx = solid.getbbox()
    x0, y0, x1, y1 = bx
    width = x1 - x0
    # 판 위쪽: 꽉 찬 폭(60% 넘게)이 처음 나오는 줄
    top = y0
    for y in range(y0, y1):
        row = solid.crop((x0, y, x1, y + 1))
        if (row.histogram()[255]) > width * 0.6:
            top = y
            break
    main = (x0, top, x1, min(y1, H))
    tag = None
    if top - y0 > 20:
        tb = solid.crop((0, y0, W, top - 2)).getbbox()
        if tb:
            tag = (tb[0], y0, tb[2], top)
    px = im.load()
    sx = main[0] + 30
    c_top = px[sx, main[1] + 12][:3]
    c_bot = px[sx, max(main[1] + 13, main[3] - 14)][:3]
    c_tag = px[(tag[0] + tag[2]) // 2, (tag[1] + tag[3]) // 2][:3] if tag else None
    # 교회 문양: 같은 줄 왼쪽(판 색)보다 밝은 점을 모아 흰 문양으로
    emb = Image.new("L", (W, H), 0)
    ep = emb.load()
    ref_x = lambda x: max(main[0] + 4, x - 140)
    found = False
    full = main[0] <= 2 and main[2] >= W - 2
    for (ex0, ex1) in ([(main[0] + 10, main[0] + 220)] if full else [(main[2] - 160, main[2] - 10)]):
        for y in range(main[1] + 20, main[3] - 4):
            r = px[ref_x(ex0) if ex0 > main[0] + 200 else main[0] + 260, y]
            for x in range(max(0, ex0), min(W, ex1)):
                p = px[x, y]
                d = (sum(p[:3]) - sum(r[:3])) / 3
                if d > 10 and p[3] > 200:
                    ep[x, y] = min(255, int(d * 3.2))
                    found = True
    _cache[src] = res = dict(main=main, tag=tag, top=c_top, bot=c_bot, tagc=c_tag, emblem=emb if found else None)
    return res


def _vgrad(box, c1, c2, alpha=240):
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        d.line([(x0, y), (x1 - 1, y)], fill=tuple(round(c1[i] * (1 - t) + c2[i] * t) for i in range(3)) + (alpha,))
    return lay


def _masked(lay, mask):
    lay.putalpha(_mul(lay.getchannel("A"), mask))
    return lay


def _shadow(im, mask, blur=16, alpha=110, off=10):
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh.putalpha(ImageChops.offset(mask, 0, off).point(lambda v: v * alpha // 255).filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(sh)


def _poly_mask(points):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(points, fill=255)
    return m


def _rect_mask(box, r=0):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle(box, r, fill=255) if r else ImageDraw.Draw(m).rectangle(box, fill=255)
    return m


def _hline(im, y, x0, x1, color, width=2, edge=0.15):
    a = Image.new("L", (W, 1), 0)
    for x in range(max(0, x0), min(W, x1)):
        k = min(1, (x - x0) / max(1, (x1 - x0) * edge), (x1 - x) / max(1, (x1 - x0) * edge))
        a.putpixel((x, 0), round(240 * max(0, k)))
    m = Image.new("L", (W, H), 0)
    m.paste(a.resize((W, width)), (0, y))
    ln = Image.new("RGBA", (W, H), color + (0,))
    ln.putalpha(m)
    im.alpha_composite(ln)


def _vline(im, x, y0, y1, color, alpha=170):
    ImageDraw.Draw(im).line([(x, y0 + 14), (x, y1 - 14)], fill=color + (alpha,), width=2)


def render(src, theme, bar, set_info=None):
    """원본 바 그림 src를 theme으로 다시 그린 RGBA."""
    A = _analyze(src)
    (x0, y0, x1, y1), tag = A["main"], A["tag"]
    full = x0 <= 2 and x1 >= W - 2
    top, bot, tagc = A["top"], A["bot"], A["tagc"]
    if tag and bar.get("tag_wide") and "tag" in bar:  # 장절 꼬리표 넓힘
        tag = (tag[0], tag[1], max(tag[2], bar["tag"]["x"] + bar["tag_wide"] + 24), tag[3])
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    h = y1 - y0
    if theme == "slant":
        k = 0 if full else min(56, int(h * 0.24))
        mm = _poly_mask([(x0 + k, y0), (x1, y0), (x1 - k, y1), (x0, y1)])
        _shadow(im, mm)
        im.alpha_composite(_masked(_vgrad((0, y0, W, y1), top, bot), mm))
        if not full:
            for side in (0, 1):
                for i, al in enumerate((255, 150, 80)):
                    ox = (x0 - 30 - i * 26) if side == 0 else (x1 + 14 + i * 26 - k)
                    sl = Image.new("RGBA", (W, H), GOLD + (255,))
                    im.alpha_composite(_masked(sl, _poly_mask([(ox + k, y0), (ox + k + 12, y0), (ox + 12, y1), (ox, y1)]).point(lambda v: v * al // 255)))
        _hline(im, y0, x0 + k, x1, GOLD, 3, 0.08)
        if tag:
            tk = 18
            tm = _poly_mask([(tag[0] + tk, tag[1]), (tag[2] + tk, tag[1]), (tag[2], tag[3]), (tag[0], tag[3])])
            im.alpha_composite(_masked(Image.new("RGBA", (W, H), tagc + (255,)), tm))
    elif theme == "glow":
        wing = 0 if full else 150
        mm = _rect_mask((x0 - wing, y0, x1 + wing, y1))
        if wing:  # 판 양옆으로 사라지는 날개
            fade = Image.new("L", (W, 1), 0)
            for x in range(W):
                if x0 <= x <= x1:
                    v = 255
                elif x0 - wing <= x < x0:
                    v = round(255 * ((x - (x0 - wing)) / wing) ** 1.6)
                elif x1 < x <= x1 + wing:
                    v = round(255 * (((x1 + wing) - x) / wing) ** 1.6)
                else:
                    v = 0
                fade.putpixel((x, 0), v)
            mm = _mul(mm, fade.resize((W, H)))
        if tag:  # 꼬리표(빛 번짐) 먼저, 판이 아래쪽을 덮음
            gl = Image.new("RGBA", (W, H), GOLD + (0,))
            gl.putalpha(_rect_mask((tag[0] - 6, tag[1] - 6, tag[2] + 6, tag[3] + 4), 16).point(lambda v: v * 110 // 255).filter(ImageFilter.GaussianBlur(10)))
            im.alpha_composite(gl)
            ImageDraw.Draw(im).rounded_rectangle((tag[0], tag[1], tag[2], tag[3] + 16), 14, fill=tagc + (255,))
        im.alpha_composite(_masked(_vgrad((0, y0, W, y1), bot, top, 250), mm))  # 아래가 밝은 결
        g = Image.new("RGBA", (W, H), GOLD + (255,))
        gm = Image.new("L", (W, H), 0)
        ImageDraw.Draw(gm).ellipse((x0 + (x1 - x0) * 0.12, y0 - 12, x1 - (x1 - x0) * 0.12, y0 + 12), fill=190)
        im.alpha_composite(_masked(g, gm.filter(ImageFilter.GaussianBlur(12))))
        _hline(im, y0 - 1, x0 - wing // 2, x1 + wing // 2, (255, 236, 190), 3, 0.25)
    elif theme == "duo":
        r = 0 if full else 16
        off = (0, 14) if full else (20, 16)
        _shadow(im, _rect_mask((x0, y0, x1, y1), r))
        if full:
            ImageDraw.Draw(im).rectangle((0, y0 - 10, W, y1), fill=GOLD + (230,))
        else:
            ImageDraw.Draw(im).rounded_rectangle((x0 + off[0], y0 + off[1], x1 + off[0], y1 + off[1]), r, fill=GOLD + (235,))
        im.alpha_composite(_masked(_vgrad((0, y0, W, y1), top, bot, 245), _rect_mask((x0, y0, x1, y1), r)))
        if tag:
            ImageDraw.Draw(im).rounded_rectangle((tag[0] + 8, tag[1] + 8, tag[2] + 8, tag[3] + 6), 12, fill=GOLD + (255,))
            ImageDraw.Draw(im).rounded_rectangle((tag[0], tag[1], tag[2], tag[3] - 2), 12, fill=tagc + (255,))
    elif theme == "corner":
        _shadow(im, _rect_mask((x0, y0, x1, y1)), 22, 90)
        im.alpha_composite(_masked(_vgrad((0, y0, W, y1), top, bot, 225), _rect_mask((x0, y0, x1, y1))))
        d = ImageDraw.Draw(im)
        L, w, p = (70 if h < 200 else 90), 5, 9
        for (cx, cy, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            if full and cy == y1:
                continue
            px_, py_ = cx - sx * p, cy - sy * p
            d.line([(px_, py_ + sy * L), (px_, py_), (px_ + sx * L, py_)], fill=GOLD + (255,), width=w, joint="curve")
        _hline(im, y1 - 3, x0 + 160, x1 - 160, GOLD, 2, 0.3)
        if tag:
            d.rectangle((tag[0], tag[1], tag[2], tag[3] - 2), fill=tagc + (255,))
            d.rectangle((tag[0], tag[1], tag[0] + 8, tag[3] - 2), fill=GOLD + (255,))
    else:
        return Image.open(src).convert("RGBA")
    # 순서+이름: 칸 나눔 금색 선
    if "label" in bar and "name_" in bar:
        lb = bar["label"]
        _vline(im, lb["x"] + lb["w"] + 12, y0, y1, GOLD)
    # 교회 문양
    if A["emblem"] is not None:
        em = A["emblem"]
        if theme == "slant" and not full:  # 사선에 잘리지 않게 안쪽으로
            em = ImageChops.offset(em, -min(56, int(h * 0.24)), 0)
        if theme == "corner" and not full:
            em = ImageChops.offset(em, -6, -8)
        e = Image.new("RGBA", (W, H), (235, 240, 236, 0))
        e.putalpha(_mul(em.point(lambda v: v * 8 // 10), im.getchannel("A").point(lambda v: 255 if v > 150 else 0)))
        im.alpha_composite(e)
    # 그림에 들어 있던 글(설교 제목 바의 「주일예배 말씀」)
    if bar.get("baked"):
        bt = bar["baked"]
        ImageDraw.Draw(im).text((bt["x"], bt["y"]), bt["text"], font=ImageFont.truetype(FONT, bt["size"]), fill=GOLD + (255,))
    return im
