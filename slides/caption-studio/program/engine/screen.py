"""화면 가득(프로젝터·TV) — 카메라가 없는 곳에서 예배 전체를 전체 화면으로 띄우는 용도(12/23).

예배에 화면 용도가 두 가지 있다: 「카메라 위 자막」(아래쪽 자막바, 나머지는 투명)과 「화면 가득」(이 파일).
내용은 같고 모양만 다르다. 디자인은 새로 만들지 않고 고른 자막바의 색·재질·선·꼬리표를 화면 전체로 옮긴다(상자를 띄우지 않는다).
우리 교회 묶음(y27_…)은 2027 전체화면 그림을 쓴다.

배경 이름표(style): 「<바 또는 묶음>.<light|deep>.<꼬리표 너비>.<가는 선의 높이>」(없으면 0). 화면·ProPresenter·파워포인트가 모두 이 이름으로 같은 그림을 쓴다.
글은 덩어리째 화면 가운데에 놓고, 줄은 말이 쉬는 곳에서 끊는다.
"""
import os
import re

from PIL import Image, ImageDraw, ImageFilter

from . import bars, church, fonts, pages

W, H = 1920, 1080
BACKS = {"light": "밝게", "deep": "짙게"}
BACK = {"light": "light"}   # 고르지 않았을 때: 밝은 판은 밝게, 나머지는 짙게
AREA = (190, 1000)          # 글자리의 위·아래(꼬리표와 교회 마크 사이)
# 우리 교회 그림에서 판(또는 글자리)의 위·아래와 좌우, 꼬리표 색
SETS = {"y27_12": dict(card=(150, 1010), x=(200, 1780), tab="#0c6aa6", ink=church.WHITE, shape="tab"),
        "y27_3": dict(card=(150, 1010), x=(260, 1680), tab="#2f6fe0", ink=church.WHITE, shape="slant"),
        "y27_fri": dict(card=(230, 1010), x=(170, 1750), tab="#7b3eff", ink=church.WHITE, shape="pill"),
        "y27_dawn": dict(card=(230, 960), x=(170, 1750), read=(170, 1540), tab="#ffde59", ink="#0b1f4a", shape="box")}   # read: 별을 피해 읽는 글을 놓는 자리


# ---------- 그림: 자막바의 색과 선을 화면 전체로 ----------
def _tint(c, k):
    """흰색 쪽으로(k = 대표 색의 비율)."""
    return tuple(round(255 - (255 - v) * k) for v in c)


def _grad(stops, angle=0):
    """세로(0)·비스듬한(1) 그라데이션. stops: [(자리 0~1, 색)…]"""
    m = Image.linear_gradient("L").resize((W, H))
    if angle:
        m = Image.blend(m, Image.linear_gradient("L").rotate(90, expand=True).resize((W, H)), 0.55)
    lut = []
    for ch in range(3):
        for v in range(256):
            x = v / 255
            (p0, c0), (p1, c1) = next(((a, b) for a, b in zip(stops, stops[1:]) if x <= b[0]), (stops[-2], stops[-1]))
            k = (x - p0) / max(1e-6, p1 - p0)
            lut.append(round(c0[ch] * (1 - k) + c1[ch] * k))
    return Image.merge("RGB", (m, m, m)).point(lut).convert("RGBA")


def _light_spot(im, xy, r, color, alpha):
    im.alpha_composite(pages._radial((W, H), xy, r, color, alpha))


def base(k, back, acc):
    """바 모양 하나 → 화면 전체 바탕. 상자를 띄우지 않고 재질·선·모서리만 옮긴다."""
    lite = back == "light"
    line = bars._lift(acc, 0.42) if not lite else acc
    dk = lambda f, add=6: tuple(min(255, round(v * f + add)) for v in acc)
    if lite:
        im = _grad([(0, (255, 255, 255)), (0.55, _tint(acc, 0.05)), (1, _tint(acc, 0.20))])
    elif k in ("glass", "none", "fade"):
        im = _grad([(0, dk(0.50)), (0.5, dk(0.36)), (1, dk(0.20))])
    elif k == "gradient":
        im = _grad([(0, dk(0.74)), (0.5, dk(0.46)), (1, dk(0.16))], 1)
    elif k == "band":
        im = _grad([(0, dk(0.40)), (1, dk(0.27))])
    elif k == "slant":
        im = _grad([(0, dk(0.34)), (0.6, dk(0.22)), (1, dk(0.13))], 1)
    elif k == "glow":
        im = _grad([(0, dk(0.52)), (0.28, dk(0.24)), (1, (7, 8, 14))])
    else:   # noble solid duo corner
        im = _grad([(0, dk(0.17, 20)), (1, dk(0.09, 13))])
    d = ImageDraw.Draw(im)
    if k in ("glass", "none", "fade", "gradient"):
        _light_spot(im, (W // 2, 120), 760, (255, 255, 255) if lite else _tint(acc, 0.75), 90 if lite else 46)
    if k == "glass":
        fr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(fr).rounded_rectangle((44, 44, W - 44, H - 44), 40, outline=((255, 255, 255, 44) if not lite else acc + (70,)), width=3)
        im.alpha_composite(fr)
    elif k == "noble":
        bars._hline(im, 62, 90, W - 90, line, 3); bars._hline(im, H - 65, 90, W - 90, line, 3)
    elif k == "solid":
        d.rectangle((0, 0, 26, H), fill=acc + (255,))
    elif k == "light":
        d.rounded_rectangle((W // 2 - 150, H - 40, W // 2 + 150, H - 32), 4, fill=acc + (255,))
    elif k == "band":
        top = Image.new("RGBA", (W, 108), (dk(0.62) if not lite else _tint(acc, 0.32)) + (255,)); im.alpha_composite(top, (0, 0))
        d.line((0, 108, W, 108), fill=line + (255,), width=4)
    elif k == "slant":
        for x, wd, al in ((-150, 150, 235), (30, 26, 170), (84, 16, 105)):
            im.alpha_composite(bars._poly_layer([(x + 150, 0), (x + wd + 150, 0), (x + wd, H), (x, H)], (acc if x < 0 else line) + (al,)))
        for x, wd, al in ((W - 120, 260, 235), (W - 178, 26, 150), (W - 224, 14, 90)):
            im.alpha_composite(bars._poly_layer([(x + 150, 0), (x + wd + 150, 0), (x + wd, H), (x, H)], (acc if wd > 100 else line) + (al,)))
    elif k == "glow":
        g = Image.new("L", (W, H), 0); ImageDraw.Draw(g).ellipse((380, 88, W - 380, 112), fill=60 if lite else 170)
        lay = Image.new("RGBA", (W, H), line + (0,)); lay.putalpha(g.filter(ImageFilter.GaussianBlur(20))); im.alpha_composite(lay)
        bars._hline(im, 99, 110, W - 110, _tint(line, 0.6) if not lite else acc, 3)
    elif k == "duo":
        d.rectangle((W - 34, 0, W, H), fill=acc + (255,)); d.rectangle((0, H - 34, W, H), fill=acc + (255,))
    elif k == "corner":
        for cx, cy, sx, sy in ((58, 58, 1, 1), (W - 58, 58, -1, 1), (58, H - 58, 1, -1), (W - 58, H - 58, -1, -1)):
            d.line([(cx, cy + sy * 150), (cx, cy), (cx + sx * 150, cy)], fill=line + (255,), width=6, joint="curve")
    if not lite and k in ("noble", "solid", "duo", "corner"):
        _light_spot(im, (W // 2, 60), 700, acc, 34)
    return im


def _tag(im, style, acc, x, y, w, h=78):
    """꼬리표. 바마다 쓰던 모양 그대로."""
    d = ImageDraw.Draw(im)
    if style == "slant":
        im.alpha_composite(bars._poly_layer([(x + 22, y), (x + w + 22, y), (x + w, y + h), (x, y + h)], acc + (255,)))
    elif style == "tab":      # 판 위에 붙은 색인표
        d.rounded_rectangle((x, y, x + w, y + h + 30), 18, fill=acc + (255,))
    elif style in ("corner", "box"):
        d.rounded_rectangle((x, y, x + w, y + h), 4, fill=acc + (255,))
    elif style == "duo":
        d.rounded_rectangle((x + 8, y + 8, x + w + 8, y + h + 8), 16, fill=(250, 250, 252, 255))
        d.rounded_rectangle((x, y, x + w, y + h), 16, fill=acc + (255,))
    else:
        d.rounded_rectangle((x, y, x + w, y + h), 20, fill=acc + (255,))


def _soft_tint(acc):
    """대표 색이 아주 밝으면 흰 글씨가 안 보이므로 꼬리표 색을 조금 짙게."""
    while _contrast(acc, (255, 255, 255)) < 3.2:
        acc = tuple(round(v * 0.93) for v in acc)
    return acc


def parse(style):
    k, back, tag, rule = ((style or "").split(".") + ["", "", "", "0"])[:4]
    ok = (k in bars.STYLES or k in SETS) and back in BACKS and tag.isdigit() and int(tag) <= 1700 and rule.isdigit() and int(rule) < H
    return (k, back, int(tag), int(rule)) if ok else None


def render(style, accent):
    """이름표 → 1920×1080 그림(불투명)."""
    k, back, tag, rule = parse(style)
    cx = sum(SETS[k]["x"]) // 2 if k in SETS else W // 2
    mark = lambda im, c: ImageDraw.Draw(im).rounded_rectangle((cx - 60, rule - 3, cx + 60, rule + 3), 3, fill=bars._rgb(c) + (255,)) if rule else None
    if k in SETS:
        z = SETS[k]
        path = church.full_path(f"{k}/fp_plain.png")
        im = Image.open(path).convert("RGBA") if path else pages.cover(back, church.SETS[k]["accent"])
        if tag:
            x, y, keep = z["x"][0], z["card"][0] - 78, im.copy()
            _tag(im, z["shape"], bars._rgb(z["tab"]), x, y if z["shape"] in ("tab", "slant") else y - 30, tag)
            if z["shape"] == "tab":   # 판 뒤로 들어가는 색인표: 판 위쪽만 보이게
                im.paste(keep.crop((0, z["card"][0], W, H)), (0, z["card"][0]))
        mark(im, colors(k, back, accent)[1])
        return im
    acc = bars._rgb(accent)
    im = base(k, back, acc)
    if tag:
        _tag(im, k, _soft_tint(acc), *TAG_AT(k), tag)
    mark(im, colors(k, back, accent)[1])
    return im


def TAG_AT(k):
    """꼬리표 왼쪽 위 자리."""
    return (230 if k == "slant" else 130, 16 if k == "band" else 84)


def file_name(style, accent):
    return f"screen_{style.replace('.', '_')}_{accent.lstrip('#').lower()}.png"


# ---------- 글자색 ----------
def _lum(c):
    f = lambda v: v / 255 / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def _contrast(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _hex(c):
    return "#%02x%02x%02x" % tuple(c)


def colors(k, back, accent):
    """(본문, 강조, 꼬리표 글, 그림자). 강조 색은 판 색과 충분히 달라질 때까지 밝히거나 짙게 한다."""
    if k in SETS:
        full = church.color(k, "full")
        lab = {"y27_12": "#0f6fa9", "y27_3": "#2459c4", "y27_fri": "#cbbbff", "y27_dawn": "#ffde59"}[k]
        return full, lab, SETS[k]["ink"], church.light(full)
    acc = bars._rgb(accent)
    paper = back == "light"
    f = {"glass": 0.42, "none": 0.42, "fade": 0.42, "gradient": 0.6, "band": 0.36, "slant": 0.28, "glow": 0.24}.get(k, 0.15)
    ground = _tint(acc, 0.1) if paper else tuple(round(v * f + 8) for v in acc)
    need = 4.5 if paper else 6.5   # 프로젝터는 화면이 흐려지므로 넉넉하게
    for n in range(40):
        if _contrast(acc, ground) >= need:
            break
        acc = tuple(round(v * 0.9) for v in acc) if paper else tuple(round(v + (255 - v) * 0.14) for v in acc)
    return ("#1b1f27" if paper else "#ffffff"), _hex(acc), "#ffffff", False


_white = {}


def white_logo(name):
    """흰 교회 마크인지(밝은 바탕에서는 안 보이므로 넣지 않는다)."""
    if name not in _white:
        try:
            im = Image.open(os.path.join(os.path.dirname(church.ASSET_DIR), name)).convert("RGBA").resize((80, 40))
            px = [(r + g + b) / 3 for r, g, b, a in im.getdata() if a > 90]
            _white[name] = bool(px) and sum(px) / len(px) > 200
        except OSError:
            _white[name] = False
    return _white[name]


# ---------- 장 만들기 ----------
def back_of(k, settings):
    b = (settings.get("screen_opt") or {}).get("back")
    return b if b in BACKS else BACK.get(k, "deep")


SUB = re.compile(r"^\s*(?:\(?\d{1,2}\)|[가-하][.)])\s*\S")
CREED = re.compile(r"신경|신앙\s*고백|주기도")


def slides(item, settings, bar, font):
    """한 항목 → 장 목록. 그림·영상처럼 이미 화면 가득인 것은 None(원래 방식)."""
    from . import layout as L
    kind, opt = item.get("kind", "lyrics"), settings.get("screen_opt") or {}
    k = church.set_of(bar) or bar
    k = {"sun12": "y27_12", "sun3": "y27_3"}.get(k, k)
    if k in SETS and not church.full_path(f"{k}/fp_plain.png") or k not in SETS and k not in bars.STYLES:
        k = "glass"
    cs = k if k in SETS else None
    back = back_of(k, settings)
    ink, acc, tag_ink, shade = colors(k, back, settings.get("accent") or "#5e5ce6")
    x0, x1 = SETS[k]["x"] if cs else (190, 1730)
    top, low = SETS[k]["card"] if cs else AREA
    top, low = (top + 34, low - 34) if cs else (top, low)
    wide, mid, out = x1 - x0, (x0 + x1) / 2, []
    ra, rb = (SETS[k].get("read") if cs else None) or (x0, x1)   # 읽는 글(성경·소식) 자리
    T = lambda role, text, x, y, w, h, size, **kw: dict(dict(role=role, text=text, x=round(x), y=round(y), w=round(w), h=round(h), size=int(size), align="center", lh=1.2, color=ink, font=font, shadow=shade), **kw)
    width = lambda rows, z: max((L._w(x, font, z) for x in rows), default=0)

    clip = kind == "lyrics" and (item.get("video") or "").strip()   # 찬양에 배경 영상을 깔면 디자인 대신 영상 위에 흰 글씨
    if clip:
        ink, acc, tag_ink, shade = "#ffffff", "#ffffff", "#ffffff", True

    def fit(text, size, least, w, lines=1):
        """칸에 맞는 글자 크기와 줄."""
        raw = [x for x in text.split("\n") if x.strip()]
        for z in list(range(size, least, -4)) + [least]:
            got = [y for r in raw for y in L.nice_lines(r.split(), font, z, w)]
            if len(got) <= lines and width(got, z) <= w:
                break
        return z, got

    def page(name, texts, tag="", rule=0, **kw):
        tw = 0
        if tag:
            z, room = 50, min(1500, wide)
            while z > 36 and L._w(tag, font, z) > room - 90:
                z -= 2
            tw = min(1700, -(-int(L._w(tag, font, z) + 90) // 40) * 40)
            tx, ty = (SETS[k]["x"][0], SETS[k]["card"][0] - 78 - (0 if SETS[k]["shape"] in ("tab", "slant") else 30)) if cs else TAG_AT(k)
            texts = texts + [T("tag", tag, tx + (11 if k in ("slant", "y27_3") else 0), ty, tw, 78, z, color=tag_ink, shadow=bool(clip), lh=1.0)]
        s = {"name": name, "bar": "none", "texts": texts, "screen": True, "bg": {"kind": "screen", "style": f"{k}.{back}.{tw}.{round(rule)}"}, "max_lines": 14}
        if clip:
            s["bg"] = None
        if not cs and settings.get("logo") and opt.get("logo") is not False and not (back == "light" and not clip and white_logo(settings["logo"])):   # 교회 마크는 오른쪽 위(우리 교회 그림에는 이미 있음)
            lw, lh = settings.get("logo_size") or (300, 100)
            r = min(330 / max(lw, 1), 60 / max(lh, 1)); right = 1690 if k == "slant" else 1800
            s["logo"] = dict(x=round(right - lw * r), y=round((54 if k == "band" else 122) - lh * r / 2), w=round(lw * r), h=round(lh * r))
        out.append(dict(s, **kw))
        return out[-1]

    def big(name, main, sub="", head="", tag="", **kw):
        """가운데 큰 글 한 장: (작은 윗글) · 큰 글 · 가는 선 · (아래 글)"""
        short = len(main) <= 12
        z, rows = fit(main, 168 if short else 132, 84, wide * (0.96 if cs else 1), 1 if short else 3)
        sz, srows = fit(sub, 84, 52, wide * 0.96, 2) if sub else (0, [])
        hz, gap = (100 if head else 0), 44
        total = hz * 1.25 + len(rows) * z * 1.28 + (gap * 2 + len(srows) * sz * 1.3 if srows else 0)
        y, texts, rule = (top + low) / 2 - total / 2, [], 0
        if head:
            texts.append(T("head", head, x0, y, wide, hz * 1.15, hz, color=acc)); y += hz * 1.25
        texts.append(T("main", "\n".join(rows), x0, y, wide, len(rows) * z * 1.28, z, lh=1.28)); y += len(rows) * z * 1.28
        if srows:
            rule = round((y + gap) / 10) * 10
            texts.append(T("sub", "\n".join(srows), x0, y + gap * 2 - 8, wide, len(srows) * sz * 1.3, sz, lh=1.3, color=acc))
        if cs and mid != 960:   # 판이 한가운데가 아닌 디자인(사선 띠)
            for t in texts:
                t["x"] = round(mid - wide / 2)
        return page(name, texts, tag, rule, **kw)

    def flow(name, text, size=0, tag="", head="", lh=1.5, center=False, least=60, **kw):
        """읽는 글(소식·신앙고백·소대지 설명). 짧으면 크게, 길면 60까지 줄여 한 장에, 안 되면 다음 장.
        왼쪽 줄은 맞추되 덩어리는 화면 가운데에 놓는다."""
        w, hrows, hz = (rb - ra) * (0.94 if cs else 0.98), [], 0
        cx = mid if center else (ra + rb) / 2
        if head:
            hz, hrows = fit(head, 100, 64, w, 2)
        gap = 46 if head else 0
        room = low - top - len(hrows) * hz * 1.25 - gap
        chunks = max(1, len([c for c in re.split(r"(?m)^\s*-{3,}\s*$", text) if c.strip()]))   # 「---」로 직접 나눈 장 수
        raw = len([x for x in text.splitlines() if x.strip() and not re.fullmatch(r"\s*-{3,}\s*", x)])

        def cut(z):
            rows = []
            for x in text.split("\n"):   # 「장소: …」처럼 넘어간 줄을 들여 쓰는 글은 소식 서식대로, 나머지는 말이 쉬는 곳에서
                rows += [x] if not x.strip() or re.fullmatch(r"\s*-{3,}\s*", x) else L.page_lines(x, font, z, w) if not center and L.HANG.match(x) else L.nice_lines(x.split(), font, z, w) if len(L._wrap(x.split(), font, z, w)) <= 4 else L._wrap(x.split(), font, z, w)
            return L.page_pages("\n".join(rows), font, z, dict(h=room, lh=lh, w=9999))
        most = size or (96 if center else 88)
        for z in range(most, min(least, most) - 1, -4):   # 되도록 적은 그대로의 줄, 안 되면 한 장에 들어가기만 하면 됨
            parts = cut(z)
            if len(parts) == chunks and (z <= 72 or size or sum(1 for p in parts for x in p.split("\n") if x.strip()) <= raw):
                break
        else:   # 한 장에 안 되면 장 수가 가장 적은 크기로(같으면 큰 쪽)
            z = min(range(min(most, 72), min(least, most) - 1, -2), key=lambda s: (len(cut(s)), -s)); parts = cut(z)
        bw = max([width(x.split("\n"), z) for x in parts] + [width(hrows, hz) if not center else 0])
        for j, x in enumerate(parts):
            n = len(x.split("\n"))
            hh = len(hrows) * hz * 1.25 + gap
            y = top + max(0, (low - top - hh - n * z * lh) / 2)
            left = cx - bw / 2
            texts = [T("main", x, left if not center else mid - wide / 2, y + hh, bw + 8 if not center else wide, n * z * lh, z, lh=lh, align="center" if center else "left")]
            if head:
                texts.append(T("head", "\n".join(hrows) + (" (이어서)" if j else ""), left if not center else mid - wide / 2, y, wide, len(hrows) * hz * 1.25, hz, lh=1.25, align="center" if center else "left", color=acc))
            page(name + (f" ({j + 1})" if len(parts) > 1 else ""), texts, tag, **kw)

    def scripture(ref, text, group=None):
        """성경: 글자 크기는 모두 같게. 절 번호는 왼쪽 칸, 본문 왼쪽 줄은 장마다 같은 자리. 한 절이 넘치면 말이 쉬는 자리에서 다음 장."""
        z, lh, vs = 86, 1.48, L.verses_of(text)
        some = any(n for n, _ in vs)
        num_w = (width([(n or "").rpartition(":")[2] for n, _ in vs], z) + 44) if some else 0
        w, room = min(1420, (rb - ra) * 0.97 - num_w), low - top
        kw, units = ({"group": group} if group else {}), []   # (번호, 글, 줄 간격)
        for n, body in vs:
            for j, (t, l2) in enumerate(L.full_verse(body, font, z, w, room, lh, least=1.22)):
                units.append(((n or "").rpartition(":")[2] if j == 0 else "", "\n".join(L.nice_lines(t.split(), font, z, w)), l2))
        packed, cur, used, space = [], [], 0, 36
        for u in units:
            hgt = len(u[1].split("\n")) * z * u[2]
            if cur and (opt.get("verses") == "one" or used + space + hgt > room):
                packed.append(cur); cur, used = [], 0
            used += hgt + (space if cur else 0); cur.append((u, hgt))
        if cur:
            packed.append(cur)
        bw = max((width(u[1].split("\n"), z) for u in units), default=0)
        left = (ra + rb) / 2 - (num_w + bw) / 2
        for pg in packed:
            y, texts = top + (room - sum(h for _, h in pg) - space * (len(pg) - 1)) / 2, []
            for i, ((n, t, l2), hgt) in enumerate(pg, 1):
                texts.append(T("main" if i == 1 else f"main{i}", t, left + num_w, y, bw + 8, hgt, z, lh=round(l2, 3), align="left"))
                if n:
                    texts.append(T("num" if i == 1 else f"num{i}", n, left, y, num_w, z * l2, z, lh=round(l2, 3), align="left", color=acc))
                y += hgt + space
            nums = [n for (n, _, _), _ in pg if n]
            page(f"{ref}" + (f" ({nums[0]}{'-' + nums[-1] if len(nums) > 1 else ''})" if nums else ""), texts, ref, **kw)

    if kind == "label":
        lab, name = (item.get("label") or "").strip(), (item.get("text") or "").strip()
        big(lab or name or "순서", lab or name, name if lab else "")
        if item.get("audio") and item.get("audio_at") in ("next", "blank"):   # 반주·차임벨: 같은 화면을 띄워 둔 채 소리만
            out.append(dict(out[-1], name=(lab or "순서") + " 소리", texts=[dict(t) for t in out[-1]["texts"]], audio_here=True))
    elif kind == "lyrics" and item.get("show") == "score" and item.get("pics"):   # 가사 대신 악보
        if item.get("title_first") and L.tag_text(item.get("title")):
            big("제목", L.tag_text(item["title"]))
        for i, pc in enumerate(item["pics"], 1):
            out.append({"name": f"악보 {i}", "bar": "none", "texts": [], "picture": pc["name"], "cover": True, "screen": True})
    elif kind == "lyrics":
        text = L.hymn_text(item.get("text", ""), item.get("verse_numbers"), item.get("amen"))
        got = L.lyric_pages(text, font, 92, 1523 * 0.98 * 1.13)   # 나누는 자리는 카메라 자막과 같게
        four = str(opt.get("lines")) == "4"
        if four:   # 네 줄: 같은 단락 안에서 두 장을 한 장으로
            join, last = [], None
            for n, t in got:
                key = n.rsplit("-", 1)[0]
                if join and last == key and "-" in n:
                    join[-1] = (join[-1][0], join[-1][1] + "\n" + t); last = None
                else:
                    join.append((n, t)); last = key
            got = join
        title = L.tag_text(item.get("title")) or ""
        if item.get("title_first") and title:
            big("제목", title)
        most = max((L._w(x, font, 100) for _, t in got for x in t.split("\n")), default=1)
        z = max(72, min(104 if four else 128, int(wide * 0.97 / most * 100)))
        for n, t in got:
            rows = t.split("\n")
            zz = min(z, int(wide * 0.98 / max(1, width(rows, 100)) * 100))
            page(n, [T("가사", t, mid - wide / 2, (top + low) / 2 - len(rows) * zz * 0.75, wide, len(rows) * zz * 1.5, zz, lh=1.5)], title)
    elif kind == "bible":
        scripture(re.sub(r"\s*\([^()]*쪽\)\s*$", "", (item.get("ref") or item.get("title") or "").strip()), item.get("text", ""))
    elif kind == "sermon":
        no = ""
        for kind_, tag, body in L.sermon_blocks(item.get("text", "")):
            rows = body.split("\n")
            if kind_ == "verse":
                scripture(tag, body, "본문")
            elif kind_ == "point":
                no = tag
                o = L.ordinal(body)
                big(f"대지 {tag}", o[1] if o else re.sub(r"^\d{1,2}\.\s*", "", body), head=tag, group="대지")
            elif kind_ == "tagged":
                flow(tag, body, 0, tag, center=True, group=tag)
            elif SUB.match(rows[0]):   # 소대지: 첫 줄은 제목, 나머지는 설명
                if len(rows) > 1:
                    flow(rows[0], "\n".join(rows[1:]), 0, f"대지 {no}" if no else "", rows[0], group="소대지")
                else:
                    big(rows[0], body, tag=f"대지 {no}" if no else "", group="소대지")
            else:
                name = "질문" if kind_ == "question" else "강조"
                flow(name, body, 0 if len(body) > 60 else 112, center=True, group=name)
    elif kind == "title":
        got = L._title_full(item, cs, font) if cs else []
        if got:
            return [dict(s, screen=True, max_lines=3) for s in got]
        main = (item.get("text") or "").strip() or (item.get("title") or "").strip()
        ref, _, who = [x.strip() for x in (item.get("sub") or "").partition("|")]
        big("설교 제목", main, " · ".join(x for x in (ref, who) if x), tag=(item.get("subtitle") or "").strip() or "말씀")
    elif kind == "page":
        title, text = (item.get("title") or "").strip(), item.get("text", "")
        ready = cs and church.full(cs, "news") and (re.search(r"소식|장학", title) or CREED.search(title))   # 주일은 소식·신앙고백 그림이 따로 있음
        got = L._full_slides(item, cs, font) if ready else None
        if got:
            return [dict(s, screen=True, max_lines=12) for s in got]
        size = 0   # 글자 크기는 화면에 맞게 저절로(카메라 자막용 크기는 쓰지 않는다)
        if item.get("page_center") or CREED.search(title):
            flow(title or "전체화면", text, size, title, center=True, lh=1.55, least=72)
        else:
            for chunk in [c.strip("\n") for c in re.split(r"(?m)^\s*-{3,}\s*$", text.strip()) if c.strip()] or [""]:
                head, _, body = chunk.partition("\n")
                m = L.NEWS_HEAD.match(head)
                if m and body.strip():
                    flow(f"{m.group(1)} · {m.group(2)}", body, size, title, m.group(2))
                else:
                    flow(title or "전체화면", chunk, size, title)
    elif kind == "prayer":
        if cs == "y27_fri":
            return None
        title = (item.get("title") or "").strip() or "기도 명단"
        for i, pg in enumerate(L.prayer_pages(item.get("text", ""), font, (x0 + 60, top + 10, wide - 60, low - top - 20))):
            drop = max(0, (low - max(t["y"] + t["h"] for t in pg)) / 2 - 10)
            texts = [T(t["role"], t["text"], t["x"], t["y"] + drop, t["w"], t["h"], t["size"], lh=t["lh"], align="left", valign="top", color=ink if t["who"] else acc) for t in pg]
            page(title if not i else f"{title} (이어서)", texts, title)
    elif kind == "cover":
        got = L._full_slides(item, cs, font) if cs else None
        if got:
            return got
        got = L._cover_slides(item, settings, font)
        if not item.get("cover_style") and not (item.get("video") or "").strip():   # 따로 고르지 않은 대기·마침도 같은 바탕
            for s in got:
                s["bg"] = {"kind": "screen", "style": f"{k}.{back}.0.0"}
                a = (s["logo"] or s["texts"][0])["y"]; b = s["texts"][-1]["y"] + s["texts"][-1]["h"]
                move = round((H - (b - a)) / 2 - a) - 20
                for t in s["texts"]:
                    t["color"], t["shadow"] = (acc if t["role"] == "church" else ink), False
                    t["y"] += move
                if s["logo"] and back == "light" and white_logo(settings["logo"]):
                    s["logo"] = None
                if s["logo"]:
                    s["logo"] = dict(s["logo"], y=s["logo"]["y"] + move)
        return got
    else:
        return None
    return out
