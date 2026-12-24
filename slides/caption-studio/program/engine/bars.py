"""자막바 그림(1920×1080 투명 PNG)을 교회 대표 색으로 만든다. 다운스트림키·NDI 투명 송출용."""
import os

from PIL import Image, ImageDraw, ImageFilter

W, H = 1920, 1080
STYLES = {
    "glass": "유리판",
    "noble": "노블 라인",
    "gradient": "그라데이션",
    "solid": "플랫 바",
    "light": "밝은 판",
    "band": "하단 띠",
    "slant": "사선 띠",
    "glow": "빛줄기",
    "duo": "겹친 판",
    "corner": "모서리 선",
    "fade": "은은한 음영",
    "none": "바 없음",
}
DARK_TEXT = {"light"}            # 밝은 판은 짙은 글씨
SHADOW_TEXT = {"none", "fade", "shade_left"}  # 판이 없으면 글자에 그림자·테두리
CARD = (110, 790, 1810, 1040)    # 판 자리(글상자 815~1025를 감쌈)


def _rgb(hexs):
    h = hexs.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(c, k):  # k<1 어둡게
    return tuple(max(0, min(255, round(v * k))) for v in c)


def _glass(acc, tag):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((120, 800, 1800, 1050), 34, fill=(0, 0, 0, 110))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
    deep = _mix(acc, 0.42)
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((110, 790, 1810, 1040), 32, fill=deep + (214,))
    # 위쪽 밝은 결
    hi = Image.new("L", (W, H), 0)
    ImageDraw.Draw(hi).rounded_rectangle((110, 790, 1810, 1040), 32, fill=255)
    grad = Image.linear_gradient("L").resize((W, 250)).transpose(Image.FLIP_TOP_BOTTOM)
    glow = Image.new("RGBA", (W, H), (255, 255, 255, 0))
    a = Image.new("L", (W, H), 0)
    a.paste(grad.point(lambda v: v * 0.10), (0, 790))
    glow.putalpha(Image.composite(a, Image.new("L", (W, H), 0), hi))
    card.alpha_composite(glow)
    ImageDraw.Draw(card).rounded_rectangle((110, 790, 1810, 1040), 32, outline=(255, 255, 255, 46), width=2)
    im.alpha_composite(card)
    if tag:
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((130, 742, 760, 812), 20, fill=_mix(acc, 1.0) + (240,))
    return im


def _band(acc, tag):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    deep = _mix(acc, 0.38)
    top, full = 760, 830
    for y in range(top, H):
        k = min(1, (y - top) / (full - top))
        ImageDraw.Draw(im).line([(0, y), (W, y)], fill=deep + (round(228 * k ** 1.4),))
    ImageDraw.Draw(im).line([(0, 829), (W, 829)], fill=_mix(acc, 1.25) + (200,), width=3)
    if tag:
        ImageDraw.Draw(im).rounded_rectangle((130, 742, 760, 812), 20, fill=_mix(acc, 1.0) + (245,))
    return im


def _soft_shadow(im, box, r, alpha=110, blur=18):
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0, x1, y1 = box
    ImageDraw.Draw(sh).rounded_rectangle((x0 + 10, y0 + 10, x1 - 10, y1 + 10), r, fill=(0, 0, 0, alpha))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))


def _tag(im, acc, tag):
    if tag:  # 성경 장절 꼬리표 자리
        ImageDraw.Draw(im).rounded_rectangle((130, 742, 760, 812), 20, fill=acc + (242,))


def _hline(im, y, x0, x1, color, width=3):
    """양끝이 흐려지는 가로 선."""
    ln = Image.new("RGBA", (W, H), color + (0,))
    a = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(a)
    span = x1 - x0
    for x in range(x0, x1):
        k = min(1, (x - x0) / (span * 0.18), (x1 - x) / (span * 0.18))
        d.line([(x, y), (x, y + width - 1)], fill=round(235 * max(0, k)))
    ln.putalpha(a)
    im.alpha_composite(ln)


def _noble(acc, tag):
    """짙은 유리판 + 대표 색 가는 선(위아래), 선 끝은 흐리게."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _soft_shadow(im, CARD, 26)
    base = tuple(round(v * 0.12 + 14) for v in acc)
    ImageDraw.Draw(im).rounded_rectangle(CARD, 26, fill=base + (222,))
    line = _mix(acc, 1.35)
    _hline(im, CARD[1] + 14, CARD[0] + 60, CARD[2] - 60, line, 3)
    _hline(im, CARD[3] - 17, CARD[0] + 60, CARD[2] - 60, line, 3)
    _tag(im, acc, tag)
    return im


def _gradient(acc, tag):
    """대표 색 가로 그라데이션 띠, 가장자리는 부드럽게 사라짐."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0, x1, y1 = 60, 795, 1860, 1040
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(band)
    a1, a2 = _mix(acc, 0.85), _mix(acc, 0.32)
    for x in range(x0, x1):
        t = (x - x0) / (x1 - x0)
        c = tuple(round(a1[i] * (1 - t) + a2[i] * t) for i in range(3))
        d.line([(x, y0), (x, y1)], fill=c + (225,))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rectangle((x0 + 70, y0 + 18, x1 - 70, y1 - 18), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(40))
    band.putalpha(_mul(band.getchannel("A"), m))
    im.alpha_composite(band)
    _tag(im, _mix(acc, 1.1), tag)
    return im


def _mul(a, b):
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


def _solid(acc, tag):
    """평평한 짙은 판 + 왼쪽 대표 색 세로 줄."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _soft_shadow(im, CARD, 14, 90, 14)
    ImageDraw.Draw(im).rounded_rectangle(CARD, 14, fill=(22, 22, 26, 232))
    ImageDraw.Draw(im).rounded_rectangle((CARD[0], CARD[1], CARD[0] + 16, CARD[3]), 8, fill=acc + (255,))
    _tag(im, acc, tag)
    return im


def _light(acc, tag):
    """밝은 반투명 판(짙은 글씨) + 아래 대표 색 줄."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _soft_shadow(im, CARD, 28, 80, 22)
    ImageDraw.Draw(im).rounded_rectangle(CARD, 28, fill=(250, 250, 252, 236))
    ImageDraw.Draw(im).rounded_rectangle((CARD[0] + 680, CARD[3] - 9, CARD[2] - 680, CARD[3] - 4), 3, fill=acc + (255,))
    _tag(im, acc, tag)
    return im


def _fade():
    """판 없이 화면 아래만 은은하게 어둡게."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = 700
    for y in range(top, H):
        k = (y - top) / (H - top)
        d.line([(0, y), (W, y)], fill=(0, 0, 0, round(170 * k ** 1.6)))
    return im


def _shade_left():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse((-500, 640, 1250, 1400), fill=150)
    m = m.filter(ImageFilter.GaussianBlur(120))
    im.putalpha(m)
    return im


# ---------- 12/7 새 디자인(교회 자막바에서 흔한 짜임새를 참고해 새로 그림) ----------
def _lift(c, k=0.45):
    """흰색 쪽으로 밝힘(짙은 대표 색도 선이 보이게)."""
    return tuple(round(v + (255 - v) * k) for v in c)


def _poly_layer(points, fill, blur=0):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).polygon(points, fill=fill)
    return lay.filter(ImageFilter.GaussianBlur(blur)) if blur else lay


def _slant(acc, tag):
    """사선으로 자른 넓은 짙은 띠 + 양끝 대표 색 사선 조각(방송 하단 띠 느낌)."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0, x1, y1, k = 90, 800, 1830, 1040, 60
    im.alpha_composite(_poly_layer([(x0 + k + 12, y0 + 14), (x1 + 12, y0 + 14), (x1 - k + 12, y1 + 14), (x0 + 12, y1 + 14)], (0, 0, 0, 100), 16))
    deep = tuple(round(v * 0.16 + 12) for v in acc)
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(band)
    for x in range(x0, x1 + 1):  # 왼쪽이 조금 더 밝은 결
        t = (x - x0) / (x1 - x0)
        c = tuple(round(_mix(acc, 0.42)[i] * (1 - t) + deep[i] * t) for i in range(3))
        d.line([(x, y0), (x, y1)], fill=c + (228,))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(x0 + k, y0), (x1, y0), (x1 - k, y1), (x0, y1)], fill=255)
    band.putalpha(_mul(band.getchannel("A"), m))
    im.alpha_composite(band)
    hi = _lift(acc, 0.25)
    for i, a in enumerate((255, 150, 80)):  # 왼쪽 사선 조각 셋
        ox = x0 - 34 - i * 30
        im.alpha_composite(_poly_layer([(ox + k, y0), (ox + k + 16, y0), (ox + 16, y1), (ox, y1)], hi + (a,)))
    for i, a in enumerate((255, 150, 80)):  # 오른쪽
        ox = x1 + 18 + i * 30 - k
        im.alpha_composite(_poly_layer([(ox + k, y0), (ox + k + 16, y0), (ox + 16, y1), (ox, y1)], hi + (a,)))
    _hline(im, y0, x0 + k, x1, hi, 3)
    if tag:
        im.alpha_composite(_poly_layer([(150, 742), (780, 742), (760, 812), (130, 812)], acc + (245,)))
    return im


def _hfade(x0, x1, edge=0.22):
    """가로로 양끝이 사라지는 가림막."""
    g = Image.new("L", (W, 1), 0)
    for x in range(W):
        k = min((x - x0) / ((x1 - x0) * edge), (x1 - x) / ((x1 - x0) * edge)) if x0 <= x <= x1 else 0
        g.putpixel((x, 0), round(255 * max(0, min(1, k))))
    return g.resize((W, H))


def _glow(acc, tag):
    """가장자리가 사라지는 짙은 판 + 위 가장자리에 대표 색 빛줄기."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0, x1, y1 = 40, 800, 1880, 1045
    band = Image.new("RGBA", (W, H), (8, 10, 14, 0))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rectangle((x0 + 60, y0, x1 - 60, y1 + 40), fill=215)
    band.putalpha(_mul(m.filter(ImageFilter.GaussianBlur(28)), _hfade(x0, x1)))
    im.alpha_composite(band)
    tint = Image.new("RGBA", (W, H), _mix(acc, 0.5) + (0,))
    tm = Image.new("L", (W, H), 0)
    ImageDraw.Draw(tm).rectangle((x0 + 200, y0 + 10, x1 - 200, y0 + 120), fill=80)
    tint.putalpha(tm.filter(ImageFilter.GaussianBlur(60)))
    im.alpha_composite(tint)
    hi = _lift(acc, 0.4)
    g = Image.new("RGBA", (W, H), hi + (0,))
    gm = Image.new("L", (W, H), 0)
    ImageDraw.Draw(gm).ellipse((300, y0 - 14, 1620, y0 + 14), fill=200)
    g.putalpha(gm.filter(ImageFilter.GaussianBlur(14)))
    im.alpha_composite(g)
    _hline(im, y0 - 1, 120, 1800, tuple(min(255, v + 60) for v in hi), 3)
    if tag:
        sh = Image.new("RGBA", (W, H), hi + (0,))
        sm = Image.new("L", (W, H), 0)
        ImageDraw.Draw(sm).rounded_rectangle((122, 734, 768, 820), 26, fill=120)
        sh.putalpha(sm.filter(ImageFilter.GaussianBlur(12)))
        im.alpha_composite(sh)
        ImageDraw.Draw(im).rounded_rectangle((130, 742, 760, 812), 20, fill=acc + (245,))
    return im


def _duo(acc, tag):
    """대표 색 판을 살짝 어긋나게 깔고 그 위에 짙은 판(겹친 카드)."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0, x1, y1 = CARD
    _soft_shadow(im, CARD, 18, 100, 18)
    ImageDraw.Draw(im).rounded_rectangle((x0 + 22, y0 + 18, x1 + 22, y1 + 18), 18, fill=acc + (235,))
    ImageDraw.Draw(im).rounded_rectangle(CARD, 18, fill=(20, 22, 28, 236))
    _hline(im, y0 + 1, x0 + 40, x1 - 40, (255, 255, 255), 2)
    if tag:
        ImageDraw.Draw(im).rounded_rectangle((138, 750, 768, 820), 16, fill=(250, 250, 252, 255))
        ImageDraw.Draw(im).rounded_rectangle((130, 742, 760, 812), 16, fill=acc + (255,))
    return im


def _corner(acc, tag):
    """옅은 짙은 판 + 네 모서리에 대표 색 꺾쇠 선."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0, x1, y1 = CARD
    _soft_shadow(im, CARD, 6, 80, 22)
    ImageDraw.Draw(im).rectangle(CARD, fill=(10, 12, 16, 196))
    c, L, w = _lift(acc, 0.35) + (255,), 90, 6
    d = ImageDraw.Draw(im)
    for (cx, cy, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        px, py = cx - sx * 10, cy - sy * 10  # 판 바깥으로 살짝
        d.line([(px, py + sy * L), (px, py), (px + sx * L, py)], fill=c, width=w, joint="curve")
    _hline(im, y1 - 2, x0 + 200, x1 - 200, _lift(acc, 0.25), 2)
    if tag:
        d.rectangle((130, 742, 760, 812), fill=acc + (245,))
    return im


def render(style, accent, tag=False):
    if style == "shade_left":
        return _shade_left()
    if style == "fade":
        return _fade()
    fn = {"band": _band, "noble": _noble, "gradient": _gradient, "solid": _solid, "light": _light,
          "slant": _slant, "glow": _glow, "duo": _duo, "corner": _corner}.get(style, _glass)
    return fn(_rgb(accent), tag)


def file_name(style, accent, tag=False):
    return f"bar_{style}{'_tag' if tag else ''}_{accent.lstrip('#').lower()}.png"


def ensure(folder, style, accent, tag=False, motion=False):
    """folder 안에 그림이 없으면 만든다. 파일 이름을 돌려준다(바 없음이면 None). 우리 교회 구성 바는 복사."""
    if (style or "").startswith("church:"):
        from . import church
        return church.ensure(folder, style, motion)
    if style == "none":
        return None
    name = file_name(style, accent, tag)
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        os.makedirs(folder, exist_ok=True)
        render(style, accent, tag).save(path)
    return name
