"""쓰던 프로프리젠터 자막(.pro)을 본으로 삼아 글자만 바꾼다. ./studio learn · make · same · frames 가 부른다.
원래 파일은 읽기만 한다. 글꼴·크기·색·자리·배경은 그대로 두고, 새 파일에는 새 번호(UUID)를 붙인다."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import uuid
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "program"))
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat  # noqa: E402

from engine import fonts, library, pro  # noqa: E402

BON = "본"
nfc = lambda s: unicodedata.normalize("NFC", s)


def read(path):
    p = pro.presentation_pb2.Presentation()
    with open(path, "rb") as f:
        p.ParseFromString(f.read())
    if not p.cues:
        raise ValueError("자막 장이 없습니다")
    return p


def slide_of(cue):
    return next((a.slide.presentation.base_slide for a in cue.actions if a.HasField("slide") and a.slide.HasField("presentation")), None)


def boxes(cue):
    """글상자들 {이름: element}. 이름이 없으면 「글상자」, 같은 이름은 #2, #3."""
    out, s = {}, slide_of(cue)
    for e in s.elements if s else []:
        if e.element.text.rtf_data:
            base = nfc(e.element.name).strip() or "글상자"
            k, n = base, 2
            while k in out:
                k, n = f"{base}#{n}", n + 1
            out[k] = e.element
    return out


def text(el):
    return library.rtf_text(el.text.rtf_data)


def _first(s):
    """RTF에서 첫 글자가 시작되는 자리와 그때의 괄호 깊이. 글자가 없으면 (None, 0)."""
    i, skip = 0, []
    while i < len(s):
        c = s[i]
        if c == "{":
            skip.append(bool(skip and skip[-1]) or s.startswith("{\\*", i) or bool(re.match(r"\{\\(fonttbl|colortbl|expandedcolortbl|stylesheet|info)", s[i:])))
            i += 1
        elif c == "}":
            skip and skip.pop()
            i += 1
        elif c == "\\":
            if re.match(r"\\(u-?\d|'[0-9a-fA-F]{2}|[\\{}])", s[i:]):
                if not skip[-1]:
                    return i, len(skip)
                i += 2
            else:
                m = re.match(r"\\([a-zA-Z]+)(-?\d+)? ?", s[i:])
                i += m.end() if m else 2
        elif c in "\r\n" or skip and skip[-1]:
            i += 1
        else:
            return i, len(skip)
    return None, 0


def put(el, new):
    """꾸밈은 첫 글자의 것을 그대로 쓰고 글만 바꾼다."""
    s = el.text.rtf_data.decode("latin-1")
    at, depth = _first(s)
    if at is None:   # 원래 빈 칸: 맨 끝 괄호 앞에 넣는다
        at, depth = s.rstrip().rfind("}"), 1
    body = ""
    for c in nfc(new):
        for u in ([ord(c)] if ord(c) < 65536 else [0xD800 + (ord(c) - 65536 >> 10), 0xDC00 + (ord(c) - 65536 & 1023)]):
            body += "\\par\n" if u == 10 else "\\" + chr(u) if chr(u) in "\\{}" else chr(u) if u < 128 else f"\\u{u - 65536 if u > 32767 else u}?"
    head = s[:at]
    if re.search(r"\\[a-zA-Z]+-?\d*$", head) and not body.startswith("\\"):
        head += " "
    el.text.rtf_data = (head + body + "}" * depth).encode("latin-1")
    for a in list(el.text.attributes.custom_attributes):   # 글자 수에 묶인 꾸밈: 처음부터인 것은 새 길이로, 중간 것은 뺀다
        if a.HasField("range"):
            if a.range.start == 0:
                a.range.end = len(new.encode("utf-16-le")) // 2
            else:
                el.text.attributes.custom_attributes.remove(a)
    got, want = (re.sub(r"\s+", " ", x).strip() for x in (text(el), nfc(new)))
    if got != want:
        raise ValueError(f"글을 바꾸지 못했습니다: {want[:20]}")


# ---------- 그려 보기(대강의 모습. 진짜 모습은 프로프리젠터에서 본다) ----------
_font_cache, NOFONT = {}, set()


def font(el):
    a = el.text.attributes.font
    m = re.search(rb"\\fs(\d+)", el.text.rtf_data)
    size = int(m.group(1)) / 2 if m else a.size or 60
    k = (a.name, round(size))
    if k not in _font_cache:
        hit = next((g for d in fonts._DIRS for g in glob.glob(os.path.join(glob.escape(d), glob.escape(a.name or "?") + ".*"))), None)
        if not hit:
            NOFONT.add(a.name or "(이름 없음)")
            hit = next(filter(None, map(fonts.font_file, fonts.FONTS)), None)
        _font_cache[k] = ImageFont.truetype(hit, max(8, round(size))) if hit else ImageFont.load_default(max(8, round(size)))
    return _font_cache[k], size


def media_file(url, root):
    names = [url.local.path, urllib.parse.unquote(url.absolute_string)]
    base = nfc(re.split(r"[\\/]", names[0] or names[1])[-1])
    if not base:
        return None
    tries = [names[1].replace("file://", ""), os.path.join(root, names[0]), os.path.join(root, "Media", "Assets", base), os.path.join(HERE, BON, "그림", base)]
    return next((t for t in tries if t and os.path.isfile(t)), None)


def media_of(cue):
    s = slide_of(cue)
    urls = [e.element.fill.media.url for e in s.elements if e.element.fill.HasField("media")] if s else []
    return urls + [a.media.element.url for a in cue.actions if a.HasField("media") and a.media.HasField("element")]


def draw(cue, root):
    s = slide_of(cue)
    W, H = (int(s.size.width) or 1920, int(s.size.height) or 1080) if s else (1920, 1080)
    im = Image.new("RGBA", (W, H), (43, 46, 52, 255))
    d = ImageDraw.Draw(im)
    els = [e.element for e in s.elements] if s else []
    for a in cue.actions:   # 장에 붙은 그림·영상
        if a.HasField("media") and a.media.HasField("element"):
            u = a.media.element.url
            f, n = media_file(u, root), nfc(re.split(r"[\\/]", u.local.path or u.absolute_string)[-1])
            try:
                im.paste(Image.open(f).convert("RGB").resize((W, H)), (0, 0))
            except Exception:
                d.text((40, 40), f"[그림·영상] {n}"[:46], font=ImageFont.truetype(next(filter(None, map(fonts.font_file, fonts.FONTS))), 60), fill="#8a93a0")
    for el in reversed(els):
        b = el.bounds
        x, y, w, h = b.origin.x, b.origin.y, b.size.width, b.size.height
        if el.fill.enable and w >= 1 and h >= 1:
            if el.fill.HasField("media"):
                f = media_file(el.fill.media.url, root)
                try:
                    p = Image.open(f).convert("RGBA").resize((round(w), round(h)))
                    im.alpha_composite(p, (max(0, round(x)), max(0, round(y))))
                except Exception:   # 영상이거나 파일을 못 찾음
                    d.rectangle((x, y, x + w - 1, y + h - 1), outline="#8a93a0", width=4)
            elif el.fill.HasField("color"):
                c = el.fill.color
                lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
                ImageDraw.Draw(lay).rectangle((x, y, x + w, y + h), fill=tuple(round(v * 255) for v in (c.red, c.green, c.blue, c.alpha)))
                im.alpha_composite(lay)
                d = ImageDraw.Draw(im)
        if el.text.rtf_data and text(el):
            f, size = font(el)
            r = el.text.rtf_data.decode("latin-1")
            cols = re.findall(r"(?:\\red(\d+)\\green(\d+)\\blue(\d+))?;", (re.search(r"\{\\colortbl(.*?)\}", r, re.S) or [0, ""])[1])
            n = re.findall(r"\\cf(\d+)", r[:(_first(r)[0] or 0)])
            col = cols[int(n[-1])] if n and int(n[-1]) < len(cols) else ("", "", "")
            lines = text(el).split("\n")
            lh = size * 1.2
            va = el.text.vertical_alignment
            top = y if va == 0 else y + h - lh * len(lines) if va == 2 else y + (h - lh * len(lines)) / 2
            for i, ln in enumerate(lines):
                lw = f.getlength(ln)
                lx = x + (w - lw) / 2 if "\\qc" in r else x + w - lw if "\\qr" in r else x
                d.text((lx, top + i * lh), ln, font=f, fill=tuple(map(int, col)) if col[0] else "#ffffff")
    return im.convert("RGB")


def sheet(files, root, out):
    """[(이름, Presentation)] → 모든 장을 번호 붙여 그림으로."""
    cell, gap, cols = (372, 209), 12, 5
    f1, f2 = (ImageFont.truetype(next(filter(None, map(fonts.font_file, fonts.FONTS))), z) for z in (26, 17))
    rows = []
    for name, p in files:
        rows.append(name)
        cs = [(i, c) for i, c in enumerate(p.cues, 1)]
        rows += [cs[i:i + cols] for i in range(0, len(cs), cols)]
    pages, page, y = [], [], 20
    for r in rows:
        need = 44 if isinstance(r, str) else cell[1] + 32
        if y + need + (240 if isinstance(r, str) else 0) > 2700 and page:
            pages.append((page, y)); page, y = [], 20
        page.append((y, r)); y += need
    pages.append((page, y))
    done = []
    for n, (pg, h) in enumerate(pages, 1):
        im = Image.new("RGB", (cols * (cell[0] + gap) + 28, h + 10), "#f4f5f7")
        d = ImageDraw.Draw(im)
        for y, r in pg:
            if isinstance(r, str):
                d.text((20, y + 8), r, font=f1, fill="#0a5ea8")
                continue
            for k, (i, c) in enumerate(r):
                x = 20 + k * (cell[0] + gap)
                im.paste(draw(c, root).resize(cell, Image.LANCZOS), (x, y))
                d.text((x + 2, y + cell[1] + 5), f"{i}. {nfc(c.name)}"[:30], font=f2, fill="#5b6672")
        path = f"{out}{'' if len(pages) == 1 else f'_{n}'}.jpg"
        im.save(path, quality=86)
        done.append(path)
    return done


def tight(el):
    """글이 칸보다 넓거나 높으면 알려 줄 말."""
    f, size = font(el)
    lines = text(el).split("\n")
    w = max(f.getlength(x) for x in lines)
    if w > el.bounds.size.width * 1.01:
        return f"가로로 {round(w / el.bounds.size.width * 100 - 100)}% 넘침 — 줄을 나누세요: {max(lines, key=f.getlength)[:24]}"
    if size * 1.15 * len(lines) > el.bounds.size.height * 1.1:
        return f"{len(lines)}줄은 칸 높이를 넘침"
    return ""


# ---------- 명령 ----------
def learn(paths, root):
    os.makedirs(os.path.join(BON, "그림"), exist_ok=True)
    src = [f for p in paths for f in (sorted(glob.glob(os.path.join(glob.escape(p), "**", "*.pro*"), recursive=True)) if os.path.isdir(p) else [p])]
    for f in src:
        if f.endswith(".probundle"):
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    b = nfc(os.path.basename(n))
                    if b:
                        with open(os.path.join(BON, b) if b.endswith(".pro") else os.path.join(BON, "그림", b), "wb") as o:
                            o.write(z.read(n))
        elif f.endswith(".pro") and os.path.abspath(os.path.dirname(f)) != os.path.abspath(BON):
            shutil.copy2(f, os.path.join(BON, nfc(os.path.basename(f))))
    got, md = [], ["# 본 목록 — 쓰던 자막 파일에서 읽은 것", "", "`like`에는 장 번호를, `text`에는 글상자 이름을 씁니다.", ""]
    for f in sorted(glob.glob(os.path.join(BON, "*.pro"))):
        name = os.path.basename(f)
        try:
            p = read(f)
        except Exception as e:
            print(f"⚠️  읽지 못함: {name} ({e})")
            continue
        got.append((name, p))
        md += [f"## {name}", "| 장 | 이름 | 글상자(크기) | 지금 글 |", "|---|---|---|---|"]
        for i, c in enumerate(p.cues, 1):
            bx = boxes(c)
            md.append(f"| {i} | {nfc(c.name) or '-'} | " + " · ".join(f"{k}({font(e)[1]:.0f})" for k, e in bx.items()) + " | " + " / ".join(text(e).replace("\n", " ⏎ ") or "(빈 칸)" for e in bx.values()).replace("|", "¦") + " |")
        lost = {nfc(re.split(r"[\\/]", u.local.path or u.absolute_string)[-1]) for c in p.cues for u in media_of(c) if not media_file(u, root)}
        if lost:
            md += ["", "그림·영상을 이 컴퓨터에서 못 찾음: " + ", ".join(sorted(lost))]
        md.append("")
    if not got:
        sys.exit("읽을 수 있는 .pro 파일이 없습니다. 프로프리젠터 라이브러리의 자막 파일이나 내보낸 .probundle을 주세요.")
    with open(os.path.join(BON, "본_목록.md"), "w", encoding="utf-8") as o:
        o.write("\n".join(md))
    pics = sheet(got, root, os.path.join(BON, "본_그림"))
    print(f"본으로 읽음: {len(got)}개 파일, {sum(len(p.cues) for _, p in got)}장(원래 파일은 그대로)")
    print("목록: 본/본_목록.md\n그림:", *pics, sep="\n  ")
    if NOFONT:
        print("⚠️  이 컴퓨터에 없는 글꼴(그림에서만 다르게 보임):", ", ".join(sorted(NOFONT)))


def build(spec):
    """이번 주 한 파일: 본의 장을 골라 복사하고 글을 바꾼다. → (Presentation, 볼 것)"""
    src = read(spec["from"] if os.path.exists(spec["from"]) else os.path.join(BON, spec["from"]))
    out = pro.presentation_pb2.Presentation()
    out.CopyFrom(src)
    notes = []
    plan = spec.get("slides") or [{"like": i} for i in range(1, len(src.cues) + 1)]
    home = {i.string: g for g in src.cue_groups for i in g.cue_identifiers}
    for f in ("cues", "cue_groups", "arrangements", "selected_arrangement", "timeline"):
        if f in out.DESCRIPTOR.fields_by_name:
            out.ClearField(f)
    if any(s.get("text") for s in plan) and "ccli" in out.DESCRIPTOR.fields_by_name:
        out.ClearField("ccli")   # 다른 곡으로 바뀌었을 수 있어 옛 곡 정보는 싣지 않는다
    last = None
    for n, s in enumerate(plan, 1):
        if not 1 <= s["like"] <= len(src.cues):
            raise ValueError(f"{spec['from']}에는 {s['like']}번 장이 없습니다(모두 {len(src.cues)}장)")
        old = src.cues[s["like"] - 1]
        c = out.cues.add()
        c.CopyFrom(old)
        bx, new = boxes(c), {nfc(k): v for k, v in (s.get("text") or {}).items()}
        for k in new:
            if k not in bx:
                raise ValueError(f"{spec['from']} {s['like']}번 장에는 「{k}」 칸이 없습니다. 있는 칸: {', '.join(bx) or '없음'}")
        for k, e in bx.items():
            if k in new:
                put(e, new[k])
                if new[k].strip() and tight(e):
                    notes.append(f"{n}장 「{k}」 {tight(e)}")
            elif text(e):
                notes.append(f"{n}장 「{k}」 본의 글 그대로: {text(e)[:24]!r}")
        if s.get("name"):
            c.name = s["name"]
        _renew(c)
        g = home.get(old.uuid.string)
        key = s.get("group") or (nfc(g.group.name) if g else "")
        if last is None or key != last or s.get("group"):
            ng = out.cue_groups.add()
            if g:
                ng.CopyFrom(g)
                ng.ClearField("cue_identifiers")
            ng.group.uuid.string, ng.group.name, last = str(uuid.uuid4()).upper(), key, key
        out.cue_groups[-1].cue_identifiers.add().string = c.uuid.string
    out.uuid.string = str(uuid.uuid4()).upper()
    return out, notes


def _renew(m):
    """장·글상자마다 새 번호. 그림 파일이나 룩·매크로를 가리키는 번호는 두어야 해서 이 셋만 바꾼다."""
    m.uuid.string = str(uuid.uuid4()).upper()
    for a in m.actions:
        a.uuid.string = str(uuid.uuid4()).upper()
    s = slide_of(m)
    if s:
        s.uuid.string = str(uuid.uuid4()).upper()
        for e in s.elements:
            e.element.uuid.string = str(uuid.uuid4()).upper()


def make(path, to, overwrite, settings):
    root = os.path.expanduser(settings["pp_folder"])
    with open(path, encoding="utf-8") as f:
        w = json.load(f)
    head = f"{w['date'].replace('-', '')[2:]} {w['title']}"
    done, bad = [], []
    for i, x in enumerate(w["files"], 1):
        x["name"] = re.sub(rf"^{re.escape(head)} (\d+ )?", "", x["name"])   # 날짜·예배·번호는 저절로 붙는다
        try:
            p, notes = build(x)
        except (ValueError, OSError, KeyError) as e:
            bad.append(f"{x.get('name')}: {e}")
            continue
        p.name = nfc(re.sub(r'[\\/:*?"<>|]', " ", f"{head} {i:02d} {x['name']}"))
        done.append((p.name, p))
        for t in notes:
            print(f"  [볼 것] {i:02d} {x['name']} {t}")
        for u in {nfc(re.split(r"[\\/]", u.local.path or u.absolute_string)[-1]) for c in p.cues for u in media_of(c) if not media_file(u, root)}:
            print(f"  [볼 것] {i:02d} {x['name']} 그림·영상을 못 찾음: {u}")
    if bad:
        sys.exit("❌ 만들지 못했습니다. 저장한 것은 없습니다.\n  " + "\n  ".join(bad))
    print(f"파일 {len(done)}개 · 자막 {sum(len(p.cues) for _, p in done)}장")
    if to == "preview":
        print("전체 그림:", *sheet(done, root, os.path.join(os.path.dirname(os.path.abspath(path)), "전체그림")), sep="\n  ")
        return
    lib = os.path.join(root, "Libraries", settings["library"]) if to == "pp" else os.path.join(os.path.dirname(os.path.abspath(path)), "완성")
    if to == "pp" and not os.path.isdir(os.path.join(root, "Libraries")):
        sys.exit(f"프로프리젠터 폴더가 아닙니다: {root}\n위치를 물어 ./studio set pp_folder=<위치>")
    old = [n for n, _ in done if os.path.exists(os.path.join(lib, n + ".pro"))]
    if old and not overwrite:
        print("같은 이름의 자막이 이미 있습니다. 사람에게 물어본 뒤 --overwrite를 붙이세요(전 것은 _보관으로 옮깁니다).\n  " + "\n  ".join(old))
        sys.exit(2)
    os.makedirs(lib, exist_ok=True)
    keep = os.path.join(root if to == "pp" else lib, "_보관", time.strftime("자막스튜디오_%y%m%d_%H%M%S"))
    for n in old:
        os.makedirs(keep, exist_ok=True)
        shutil.move(os.path.join(lib, n + ".pro"), os.path.join(keep, n + ".pro"))
    for n, p in done:
        with open(os.path.join(lib, n + ".pro"), "wb") as f:
            f.write(p.SerializeToString())
        q = read(os.path.join(lib, n + ".pro"))
        if [[text(e) for e in boxes(c).values()] for c in q.cues] != [[text(e) for e in boxes(c).values()] for c in p.cues]:
            sys.exit(f"❌ 저장한 파일을 다시 읽으니 다릅니다: {n}")
    print("저장함(다시 읽어 확인):", lib)


def same(a, b):
    """두 자막(파일이나 폴더)을 순서대로 맞대어 글이 다른 장을 보여 준다."""
    def pick(p):
        return [p] if os.path.isfile(p) else sorted(glob.glob(os.path.join(glob.escape(p), "*.pro")))
    def flat(p):
        return [(os.path.basename(f), i, " / ".join(re.sub(r"\s+", " ", text(e)) for e in boxes(c).values() if text(e))) for f in pick(p) for i, c in enumerate(read(f).cues, 1)]
    import difflib
    A, B = flat(a), flat(b)
    n = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [x[2] for x in A], [x[2] for x in B], autojunk=False).get_opcodes():
        if op == "equal":
            n += i2 - i1
            continue
        for mark, rows in (("-", A[i1:i2]), ("+", B[j1:j2])):
            for f, i, t in rows:
                print(f"{mark} {f} {i}장: {t[:70] or '(빈 장)'}")
    print(f"\n같은 장 {n} · 앞에만 {len(A) - n} · 뒤에만 {len(B) - n}")


def frames(video, every):
    """예배 영상에서 화면 아래쪽(자막 자리)이 바뀐 순간만 모아 시각을 붙인 그림으로."""
    from engine import sources
    ff, tmp = sources.find_ffmpeg(), "방송/_임시"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    subprocess.run([ff, "-v", "error", "-skip_frame", "nokey", "-i", video, "-vf", f"fps=1/{every},scale=480:270", "-q:v", "4", f"{tmp}/%05d.jpg"], check=True)
    keep, last = [], None
    for k, f in enumerate(sorted(glob.glob(f"{tmp}/*.jpg"))):
        im = Image.open(f).convert("RGB")
        low = im.crop((0, 165, 480, 270)).convert("L").resize((96, 21))
        if last is None or ImageStat.Stat(ImageChops.difference(low, last)).mean[0] > 9:
            keep.append((k * every, im))
            last = low
    f1 = ImageFont.truetype(next(filter(None, map(fonts.font_file, fonts.FONTS))), 22)
    out = []
    for n in range(0, len(keep), 24):
        part = keep[n:n + 24]
        s = Image.new("RGB", (4 * 490 + 10, -(-len(part) // 4) * 310 + 10), "#f4f5f7")
        for k, (t, im) in enumerate(part):
            x, y = 10 + k % 4 * 490, 10 + k // 4 * 310
            s.paste(im, (x, y))
            ImageDraw.Draw(s).text((x + 4, y + 273), f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}", font=f1, fill="#14202c")
        out.append(f"방송/장면_{n // 24 + 1:02d}.jpg")
        s.save(out[-1], quality=85)
    shutil.rmtree(tmp)
    print(f"자막 자리가 바뀐 순간 {len(keep)}곳({every}초마다 봄)", *out, sep="\n  ")
