"""악보 파워포인트(.ppt · .pptx) → 장마다 그림 한 장(흰 바탕 1920×1080). 파워포인트 없이 읽는다(12/23).

찬송가 악보 PPT는 장마다 악보 그림 한 장이 놓인 모양이라, 그 그림만 꺼내 화면에 꽉 차게 맞춘다.
- 그림의 자르기(crop)와 원래 비율을 지킨다(무시하면 세로로 눌림).
- 글이나 도형으로 만든 장은 읽을 수 없다 → 어느 장인지 알려 주고 멈춘다(빠진 채 넘어가지 않는다).
- 악보 파일은 교회가 가진 것을 쓴다. 이 프로그램에는 들어 있지 않다.
"""
import io
import struct

from PIL import Image, ImageChops, ImageOps

W, H = 1920, 1080


class Unreadable(ValueError):
    pass


# ---------- 옛 형식(.ppt): 파일 안의 작은 파일들을 꺼낸다 ----------
def _streams(data):
    """복합 문서(OLE) → {이름: 내용}"""
    if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise Unreadable("파워포인트 파일이 아니에요")
    u32 = lambda b, o=0: struct.unpack_from("<I", b, o)[0]
    ss, mini = 1 << struct.unpack_from("<H", data, 30)[0], 1 << struct.unpack_from("<H", data, 32)[0]
    sect = lambda n: data[(n + 1) * ss:(n + 2) * ss]
    fat_ids, nxt = [x for x in struct.unpack_from("<109I", data, 76) if x < 0xFFFFFFF0], u32(data, 68)
    while nxt < 0xFFFFFFF0:
        s = sect(nxt)
        fat_ids += [x for x in struct.unpack(f"<{ss // 4 - 1}I", s[:ss - 4]) if x < 0xFFFFFFF0]
        nxt = u32(s, ss - 4)
    fat = [v for f in fat_ids for v in struct.unpack(f"<{ss // 4}I", sect(f).ljust(ss, b"\xff"))]

    def chain(n, table, read):
        out, seen = [], 0
        while n < 0xFFFFFFF0 and n < len(table) and seen <= len(table):
            out.append(read(n)); n = table[n]; seen += 1
        return b"".join(out)
    folder = chain(u32(data, 48), fat, sect)
    ents = []
    for i in range(0, len(folder), 128):
        e = folder[i:i + 128]
        n = struct.unpack_from("<H", e, 64)[0]
        ents.append((e[:max(0, n - 2)].decode("utf-16-le", "ignore"), e[66], u32(e, 116), u32(e, 120)))
    root = next(e for e in ents if e[1] == 5)
    small = chain(root[2], fat, sect)
    mfat = [v for (v,) in struct.iter_unpack("<I", chain(u32(data, 60), fat, sect))] if u32(data, 60) < 0xFFFFFFF0 else []
    out = {}
    for name, kind, start, size in ents:
        if kind == 2:
            out[name] = (chain(start, mfat, lambda n: small[n * mini:(n + 1) * mini]) if size < u32(data, 56) else chain(start, fat, sect))[:size]
    return out


def _records(b, a, z):
    """[(종류, 하위 번호, 시작, 끝, 묶음인지)…]"""
    while a + 8 <= z:
        v, t, n = struct.unpack_from("<HHI", b, a)
        yield t, v >> 4, a + 8, min(z, a + 8 + n), (v & 15) == 15
        a += 8 + n


def _find(b, a, z, want):
    for t, i, s, e, box in _records(b, a, z):
        if t == want:
            yield t, i, s, e
        elif box:
            yield from _find(b, s, e, want)


def _blip(pics, at):
    t, i = struct.unpack_from("<H", pics, at + 2)[0], struct.unpack_from("<H", pics, at)[0] >> 4
    n = struct.unpack_from("<I", pics, at + 4)[0]
    if t not in (0xF01D, 0xF02A, 0xF01E, 0xF01F, 0xF029):
        return None   # 선 그림(EMF·WMF)
    body = pics[at + 8:at + 8 + n][(33 if i & 1 else 17):]
    if t == 0xF01F:   # 비트맵: 머리글을 붙여 준다
        hdr, bits = struct.unpack_from("<I", body)[0], struct.unpack_from("<H", body, 14)[0]
        used = struct.unpack_from("<I", body, 32)[0] or (1 << bits if bits <= 8 else 0)
        body = b"BM" + struct.pack("<IHHI", 14 + len(body), 0, 0, 14 + hdr + used * 4) + body
    try:
        return Image.open(io.BytesIO(body)).convert("RGBA")
    except Exception:
        return None


def _old(data):
    """.ppt → [(장 너비, 장 높이, [(그림, x, y, w, h, 자르기)…])…]"""
    st = _streams(data)
    d, pics = st.get("PowerPoint Document", b""), st.get("Pictures", b"")
    if not d or "Current User" not in st:
        raise Unreadable("파워포인트 파일이 아니에요")
    at, where, doc_id = struct.unpack_from("<I", st["Current User"], 16)[0], {}, None
    while at:   # 여러 번 고쳐 저장한 파일은 마지막에 저장한 것부터
        prev, table, doc = struct.unpack_from("<III", d, at + 8 + 8)
        doc_id = doc_id or doc
        n = struct.unpack_from("<I", d, table + 4)[0]
        p, end = table + 8, table + 8 + n
        while p < end:
            head = struct.unpack_from("<I", d, p)[0]; first, cnt = head & 0xFFFFF, head >> 20
            for k in range(cnt):
                where.setdefault(first + k, struct.unpack_from("<I", d, p + 4 + 4 * k)[0])
            p += 4 + 4 * cnt
        at = prev
    size = lambda o: (o + 8, o + 8 + struct.unpack_from("<I", d, o + 4)[0])
    ds, de = size(where[doc_id])
    sw, sh = next(struct.unpack_from("<ii", d, s) for _, _, s, _ in _find(d, ds, de, 0x03E9))
    store = [struct.unpack_from("<I", d, s + 28)[0] for _, _, s, _ in _find(d, ds, de, 0xF007)]
    order = next(([struct.unpack_from("<I", d, s)[0] for t, _, s, _, _ in _records(d, a, z) if t == 0x03F3] for _, i, a, z in _find(d, ds, de, 0x0FF0) if i == 0), [])
    cache, out = {}, []

    def image(n):
        if n not in cache:
            cache[n] = _blip(pics, store[n - 1]) if 0 < n <= len(store) and store[n - 1] < len(pics) else None
        return cache[n]
    for ref in order:
        a, z = size(where[ref])
        got = []
        for _, _, s, e in _find(d, a, z, 0xF004):
            opt, box = {}, None
            for t, i, x, y, _ in _records(d, s, e):
                if t == 0xF00B:
                    for k in range(i):
                        pid, val = struct.unpack_from("<HI", d, x + 6 * k); opt.setdefault(pid & 0x3FFF, val)
                elif t == 0xF010:
                    tp, lf, rt, bt = struct.unpack_from("<4h" if y - x == 8 else "<4i", d, x); box = (lf, tp, rt - lf, bt - tp)
            im = image(opt[0x0104]) if opt.get(0x0104) else None
            back = image(opt[0x0186]) if im is None and opt.get(0x0186) and box is None else None   # 배경으로 넣은 그림
            fx = lambda k: struct.unpack("<i", struct.pack("<I", opt.get(k, 0)))[0] / 65536
            if im is not None and box:
                got.append((im, *box, (fx(0x0102), fx(0x0103), fx(0x0100), fx(0x0101))))
            elif back is not None:
                got.insert(0, (back, 0, 0, sw, sh, (0, 0, 0, 0)))
        out.append((sw, sh, got))
    return out


def _new(data):
    """.pptx → 같은 모양"""
    from pptx import Presentation
    from pptx.oxml.ns import qn
    try:
        prs = Presentation(io.BytesIO(data))
    except Exception:
        raise Unreadable("파워포인트 파일을 열지 못했어요")
    out = []
    for sl in prs.slides:
        got = []
        bg = sl._element.cSld.bg
        blip = bg.find(".//" + qn("a:blip")) if bg is not None else None
        try:
            if blip is not None and blip.get(qn("r:embed")):
                got.append((Image.open(io.BytesIO(sl.part.related_part(blip.get(qn("r:embed"))).blob)).convert("RGBA"), 0, 0, prs.slide_width, prs.slide_height, (0, 0, 0, 0)))
            for sh in sl.shapes:
                if sh.shape_type == 13:
                    got.append((Image.open(io.BytesIO(sh.image.blob)).convert("RGBA"), sh.left, sh.top, sh.width, sh.height, tuple(float(v or 0) for v in (sh.crop_left, sh.crop_right, sh.crop_top, sh.crop_bottom))))
        except Exception:
            got = []
        out.append((prs.slide_width, prs.slide_height, got))
    return out


# ---------- 한 장 그리기 ----------
def _even(im):
    """악보 줄의 가로 자리를 맞춘다. 둘째 줄이 오른쪽으로 밀려 있는 파일이 많아 화면에 띄우면 어색하다.
    줄(오선 + 가사) 사이에 빈 띠가 있을 때만, 한 줄을 통째로 옮긴다(그림은 고치지 않음)."""
    ink = ImageOps.invert(im.convert("L")).point(lambda v: 255 if v > 40 else 0)
    rows = [ink.crop((0, y, im.width, y + 1)).getbbox() is not None for y in range(im.height)]   # 음표 끝의 점 하나까지
    if not any(rows):
        return im
    bands, a = [], None
    for y, on in enumerate(rows + [False]):
        if on and a is None:
            a = y
        elif not on and a is not None:
            bands.append([a, y]); a = None
    dark = ImageOps.invert(im.convert("L")).point(lambda v: 255 if v > 130 else 0)   # 글자 그림자는 빼고 진한 선만

    def is_staff(a, z):
        """가로로 길게 이어진 가는 선이 넷 이상, 서로 떨어져 있으면 오선."""
        box = ink.crop((0, a, im.width, z)).getbbox()
        n, on = 0, False
        for y in range(a, z):
            full = dark.crop((box[0], y, box[2], y + 1)).histogram()[255] > (box[2] - box[0]) * 0.75
            n += full and not on
            on = full
        return n >= 4
    staff = [is_staff(a, z) for a, z in bands]   # 오선이 있는 띠 = 새 줄의 시작. 그 아래 가사는 같은 줄로 함께 움직인다
    if sum(staff) < 2:
        return im
    first = staff.index(True)
    lines, cur = [], None
    for (a, z), s in list(zip(bands, staff))[first:]:
        if s:
            cur = [a, z]; lines.append(cur)
        else:
            cur[1] = z
    out = Image.new("RGB", im.size, "white")
    head = bands[first][0]
    if first:
        out.paste(im.crop((0, 0, im.width, head)), (0, 0))
    done = head
    for a, z in lines:
        a, done = max(done, a - 2), z; box = ink.crop((0, a, im.width, z)).getbbox()
        part = im.crop((box[0], a, box[2], z)); out.paste(part, ((im.width - part.width) // 2, a))
    return out



def _page(sw, sh, pics, wide=0.5):
    k = H / sh
    im = Image.new("RGBA", (round(sw * k), H), "white")
    for g, x, y, w, h, (cl, cr, ct, cb) in pics:
        if w < sw * wide or h <= 0:   # 쪽 표시 동그라미 같은 작은 그림은 뺀다
            continue
        if any(v > 0 for v in (cl, cr, ct, cb)):
            cl, cr, ct, cb = (max(0.0, v) for v in (cl, cr, ct, cb))
            g = g.crop((round(g.width * cl), round(g.height * ct), max(1, round(g.width * (1 - cr))), max(1, round(g.height * (1 - cb)))))
        bw, bh, ratio = w * k, h * k, g.width / g.height
        if abs(bw / bh - ratio) / ratio > 0.02:   # 틀과 그림의 비율이 다르면 그림 비율을 지킨다
            nw, nh = (bh * ratio, bh) if bw / bh > ratio else (bw, bw / ratio)
        else:
            nw, nh = bw, bh
        g = g.resize((max(1, round(nw)), max(1, round(nh))), Image.LANCZOS)
        px, py = round(x * k + (bw - nw) / 2), round(y * k + (bh - nh) / 2)
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); layer.paste(g, (px, py)); im.alpha_composite(layer)
    im = im.convert("RGB")
    box = ImageOps.invert(im.convert("L")).point(lambda v: 255 if v > 12 else 0).getbbox()
    if not box:
        return None
    def fill(c):
        f = min((W - 80) / c.width, (H - 60) / c.height)
        c = c.resize((round(c.width * f), round(c.height * f)), Image.LANCZOS)
        out = Image.new("RGB", (W, H), "white"); out.paste(c, ((W - c.width) // 2, (H - c.height) // 2))
        return out
    im = im.crop(box); out = fill(_even(im))
    out.info["verse"] = _numbered(fill(im))   # 절 번호는 줄을 옮기기 전 자리에서 찾는다
    return out


def pages(data):
    """파일 내용 → [그림…]. 읽지 못한 장이 하나라도 있으면 알리고 멈춘다."""
    got = _old(data) if data[:4] == b"\xd0\xcf\x11\xe0" else _new(data)
    out = [_page(*g) for g in got]
    if not out:
        raise Unreadable("장이 없는 파일이에요")
    bad = [str(i) for i, p in enumerate(out, 1) if p is None]
    if bad:
        raise Unreadable(f"{len(out)}장 가운데 {', '.join(bad[:6])}번째 장은 그림이 아니라 글이나 도형이라 읽지 못했어요. 파워포인트에서 PDF로 저장해 넣어 주세요")
    return out


def _numbered(im):
    """이 장에서 새 절이 시작되는지: 왼쪽에 주황·갈색 절 번호가 있는지. 우리가 쓰는 악보 모양에만 맞는다."""
    r, _, b = im.crop((60, 300, 300, 1000)).split()
    hit = ImageChops.multiply(ImageChops.subtract(r, b).point(lambda v: 255 if v > 60 else 0), r.point(lambda v: 255 if v > 120 else 0))
    return hit.histogram()[255] > 800


def verse_starts(imgs):
    """새 절이 시작되는 장의 순번(0부터)."""
    return [i for i, im in enumerate(imgs) if im.info.get("verse")]


def pick_verses(imgs, want):
    """고른 절의 장만 → (그림들, 알림). 절을 가르지 못하면 전체."""
    if not want:
        return imgs, ""
    st = verse_starts(imgs)
    if len(st) < 2 or st[0] != 0 or max(want) > len(st):
        return imgs, "악보에서 절을 나누는 자리를 찾지 못해 전체를 넣었어요. 필요 없는 장은 빼 주세요."
    ends = st + [len(imgs)]
    return [p for v in want for p in imgs[ends[v - 1]:ends[v]]], ""
