"""쓰던 예배 PPT(.pptx)를 본으로 삼아 글자만 바꾼다. ./studio learn · make 가 부른다.
원래 파일은 읽기만 한다. 글꼴·크기·색·자리·배경·그림·장면 전환은 본의 것 그대로다."""
import copy
import json
import os
import re
import shutil
import sys
import time
import unicodedata

from PIL import ImageFont
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.slide import Slide

BON = "본"
nfc = lambda s: unicodedata.normalize("NFC", s)


def read(path):
    if not os.path.isfile(path):
        raise ValueError(f"파일이 없습니다: {path}")
    try:
        return Presentation(path)
    except Exception as e:   # 암호, 옛 .ppt, 깨진 파일
        raise ValueError(f"PPT를 열지 못했습니다: {os.path.basename(path)}. 파워포인트에서 열어 「다른 이름으로 저장」(.pptx)한 파일로 다시 해 주세요. ({type(e).__name__})")


def boxes(slide):
    """글상자들 {이름: 글틀}. 같은 이름은 #2, #3. 묶음 안과 표도 본다."""
    out = {}

    def add(name, tf, sh):
        base = nfc(name).strip() or "글상자"
        k, n = base, 2
        while k in out:
            k, n = f"{base}#{n}", n + 1
        out[k] = (tf, sh)

    def walk(shapes):
        for sh in shapes:
            if sh.shape_type == 6:
                walk(sh.shapes)
            elif sh.has_text_frame:
                add(sh.name, sh.text_frame, sh)
            elif getattr(sh, "has_table", False) and sh.has_table:
                for r, row in enumerate(sh.table.rows, 1):
                    for c, cell in enumerate(row.cells, 1):
                        add(f"{sh.name} {r}행{c}칸", cell.text_frame, None)
    walk(slide.shapes)
    return out


def text(tf):
    return nfc("\n".join(p.text for p in tf.paragraphs).replace("\v", "\n"))


def _first_rpr(p):
    r = next((x for x in p.iter(qn("a:r"), qn("a:fld")) if x.find(qn("a:rPr")) is not None), None)
    x = r.find(qn("a:rPr")) if r is not None else p.find(qn("a:endParaRPr"))
    if x is None:
        return None
    x = copy.deepcopy(x)
    x.tag = qn("a:rPr")
    return x


def put(tf, new):
    """줄마다 본의 같은 줄 꾸밈을 쓴다. 본보다 줄이 많으면 마지막 줄 꾸밈을 이어 쓴다."""
    ps = [p._p for p in tf.paragraphs]
    soft = len(ps) == 1 and ps[0].find(qn("a:br")) is not None   # 한 문단 안에서 줄만 바꾼 본
    tone = [_first_rpr(p) for p in ps]
    last = next((t for t in reversed(tone) if t is not None), None)
    lines = nfc(new).split("\n")

    def run(p, s, t):
        r = p.makeelement(qn("a:r"), {})
        if t is not None:
            r.append(copy.deepcopy(t))
        e = r.makeelement(qn("a:t"), {})
        e.text = s
        r.append(e)
        end = p.find(qn("a:endParaRPr"))
        p.append(r) if end is None else end.addprevious(r)

    def clear(p):
        for x in list(p):
            if x.tag not in (qn("a:pPr"), qn("a:endParaRPr")):
                p.remove(x)
    if soft:
        clear(ps[0])
        for i, s in enumerate(lines):
            if i:
                b = ps[0].makeelement(qn("a:br"), {})
                if tone[0] is not None:
                    b.append(copy.deepcopy(tone[0]))
                end = ps[0].find(qn("a:endParaRPr"))
                ps[0].append(b) if end is None else end.addprevious(b)
            run(ps[0], s, tone[0])
    else:
        while len(ps) < len(lines):
            q = copy.deepcopy(ps[-1])
            ps[-1].addnext(q)
            ps.append(q)
            tone.append(tone[-1])
        for p in ps[len(lines):]:
            p.getparent().remove(p)
        for p, s, t in zip(ps, lines, tone):
            clear(p)
            if s:
                run(p, s, t if t is not None else last)
    if text(tf) != nfc(new):
        raise ValueError(f"글을 바꾸지 못했습니다: {new[:20]}")


def _dup(prs, src):
    """장 하나를 그대로 한 장 더. 그림·배경·전환까지 가져온다(발표자 메모는 빼고)."""
    new = prs.slides.add_slide(src.slide_layout)
    el, ids = new._element, {}
    for rid, rel in src.part.rels.items():
        if rel.reltype in (RT.SLIDE_LAYOUT, RT.NOTES_SLIDE):
            continue
        ids[rid] = new.part.relate_to(rel.target_ref, rel.reltype, is_external=True) if rel.is_external else new.part.relate_to(rel.target_part, rel.reltype)
    for x in list(el):
        el.remove(x)
    for x in src._element:
        el.append(copy.deepcopy(x))
    for k, v in src._element.attrib.items():
        el.set(k, v)
    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    for x in el.iter():
        for k, v in list(x.attrib.items()):
            if k.startswith(R) and v in ids:
                x.set(k, ids[v])
    return Slide(el, new.part)   # 새로 감싸야 바뀐 내용을 본다(new는 빈 장을 기억하고 있음)


def _size(tf):
    """첫 글자의 크기(pt). 장 양식에서 물려받아 파일에 안 적혀 있으면 None."""
    for p in tf.paragraphs:
        for r in p.runs:
            if r.font.size:
                return r.font.size.pt
        if p.font.size:
            return p.font.size.pt
    return None


def tight(tf, sh, old, font_file):
    """본의 글보다 줄이 늘거나 칸을 넘칠 것 같으면 알려 줄 말. 대강 잰 것이라 파워포인트에서 꼭 본다."""
    s, new = _size(tf), text(tf)
    if not new.strip():
        return ""
    if s and sh is not None and sh.width and font_file and tf.word_wrap is not False:   # 줄바꿈을 끈 칸은 아래에서 글자 수로만 본다
        f = ImageFont.truetype(font_file, max(8, round(s)))
        w = sh.width / 12700 - 14
        n = sum(max(1, -(-int(f.getlength(x)) // max(1, int(w)))) for x in new.split("\n"))
        if n * s * 1.2 > sh.height / 12700 * 1.15 and n > len(old.split("\n")):
            return f"{n}줄쯤 되어 칸을 넘칠 수 있음(글자 {s:.0f}) — 장을 나누세요"
    if len(new) > max(12, len(old) * 1.3):
        return f"본보다 글이 깁니다({len(old)}자 → {len(new)}자). 넘치면 장을 나누세요"
    return ""


def learn(paths):
    os.makedirs(BON, exist_ok=True)
    done = []
    for f in paths:
        name = nfc(os.path.basename(f))
        prs = read(f)
        to = os.path.join(BON, name)
        if os.path.abspath(f) != os.path.abspath(to):
            shutil.copy2(f, to)
        md = [f"# 본 목록 — {name}", "", f"모두 {len(prs.slides)}장. `like`에는 장 번호를, `text`에는 글상자 이름을 씁니다.", "", "| 장 | 글상자(크기) | 지금 글 |", "|---|---|---|"]
        for i, s in enumerate(prs.slides, 1):
            bx = {k: v for k, v in boxes(s).items() if text(v[0]).strip()}
            hid = " (숨긴 장)" if s._element.get("show") == "0" else ""
            row = " · ".join(f"{k}({_size(t):.0f})" if _size(t) else k for k, (t, _) in bx.items())
            now = " / ".join(text(t).replace("\n", " ⏎ ") for t, _ in bx.values()).replace("|", "¦")
            md.append(f"| {i}{hid} | {row or '-'} | {now or '(글 없음. 그림만 있는 장)'} |")
        out = os.path.join(BON, f"본_목록_{os.path.splitext(name)[0]}.md")
        with open(out, "w", encoding="utf-8") as o:
            o.write("\n".join(md) + "\n")
        done.append(out)
        print(f"본으로 읽음: {name} {len(prs.slides)}장(원래 파일은 그대로)")
    print("목록:", *done, sep="\n  ")
    print("모습은 파워포인트에서 본/ 안의 파일을 열어 보세요. 그림으로만 된 장은 글을 바꿀 수 없습니다.")


def make(path, to, overwrite, font_file):
    with open(path, encoding="utf-8") as f:
        w = json.load(f)
    src = w["from"] if os.path.exists(w["from"]) else os.path.join(BON, w["from"])
    prs = read(src)
    old, used, out, notes = list(prs.slides), set(), [], []
    before = [{k: text(t) for k, (t, _) in boxes(s).items()} for s in old]
    plan = w["slides"]
    for n, s in enumerate(plan, 1):   # 먼저 모두 살핀다: 하나라도 틀리면 아무것도 만들지 않는다
        if not 1 <= s["like"] <= len(old):
            sys.exit(f"❌ {n}번째: 본에는 {s['like']}번 장이 없습니다(모두 {len(old)}장)")
        for k in s.get("text") or {}:
            if nfc(k) not in before[s["like"] - 1]:
                sys.exit(f"❌ {n}번째: 본 {s['like']}번 장에는 「{k}」 칸이 없습니다. 있는 칸: {', '.join(before[s['like'] - 1]) or '없음'}")
    n_like = [s["like"] for s in plan]
    copies = {}
    for i in set(n_like):   # 글을 바꾸기 전에 필요한 만큼 복사해 둔다
        copies[i] = [old[i - 1]] + [_dup(prs, old[i - 1]) for _ in range(n_like.count(i) - 1)]
    for n, s in enumerate(plan, 1):
        sl = copies[s["like"]].pop(0)
        out.append(sl)
        new = {nfc(k): v for k, v in (s.get("text") or {}).items()}
        for k, (tf, sh) in boxes(sl).items():
            was = before[s["like"] - 1][k]
            if k in new:
                put(tf, new[k])
                t = tight(tf, sh, was, font_file)
                t and notes.append(f"{n}장 「{k}」 {t}")
            elif was.strip():
                notes.append(f"{n}장 「{k}」 본의 글 그대로: {was[:24]!r}")
    # 순서대로 다시 늘어놓고, 안 쓴 장은 뺀다
    lst = prs.slides._sldIdLst
    by = {prs.part.related_part(x.rId): x for x in list(lst)}
    keep = [by[s.part] for s in out]
    for x in list(lst):
        lst.remove(x)
        if x not in keep:
            prs.part.drop_rel(x.rId)
    for x in keep:
        lst.append(x)
    for x in list(prs.part._element.iter("{http://schemas.microsoft.com/office/powerpoint/2010/main}sectionLst")):   # 옛 구역 표시는 장 번호가 달라져 뺀다
        ext = x.getparent()
        ext.getparent().remove(ext)
    for t in notes:
        print("  [볼 것]", t)
    print(f"{len(out)}장 · 글을 바꾼 칸 {sum(len(s.get('text') or {}) for s in plan)}곳")
    if to != "folder":
        print("아직 저장하지 않았습니다. 볼 것을 살핀 뒤 --to folder를 붙이면 이번주/완성에 저장합니다.")
        return
    lib = os.path.join(os.path.dirname(os.path.abspath(path)), "완성")
    os.makedirs(lib, exist_ok=True)
    f = os.path.join(lib, nfc(re.sub(r'[\\/:*?"<>|]', " ", f"{w['date'].replace('-', '')[2:]} {w['title']}")) + ".pptx")
    if os.path.exists(f):
        if not overwrite:
            print(f"같은 이름의 PPT가 이미 있습니다. 사람에게 물어본 뒤 --overwrite를 붙이세요(전 것은 _보관으로 옮깁니다).\n  {f}")
            sys.exit(2)
        k = os.path.join(lib, "_보관", time.strftime("%y%m%d_%H%M%S"))
        os.makedirs(k)
        shutil.move(f, k)
    want = [[text(t) for t, _ in boxes(s).values()] for s in out]
    prs.save(f)
    if [[text(t) for t, _ in boxes(s).values()] for s in read(f).slides] != want:
        sys.exit(f"❌ 저장한 파일을 다시 읽으니 다릅니다: {f}")
    print("저장함(다시 읽어 확인):", f)
