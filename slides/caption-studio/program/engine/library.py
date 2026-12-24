"""ProPresenter 라이브러리에서 곡 찾기(「456」·「456장」·제목 일부)와 가사 꺼내기.
라이브러리 곡의 단락 묶음(Verse 1 · Chorus …)은 [Verse 1] 이름표로, 장마다 빈 줄로 옮긴다. 제목 장·빈 화면은 뺀다."""
import os
import re
import sys
import unicodedata

from . import pro  # noqa: F401  (proto 경로를 잡아 줌)

import presentation_pb2  # noqa: E402


def _n(t):
    return unicodedata.normalize("NFC", t)


def _key(t):
    return re.sub(r"[\s\W_]+", "", _n(t)).lower()


def find(pp_root, q, limit=20):
    """[{name, library, path}] — 번호만 쓰면 「N장」이 들어간 곡을 먼저."""
    libs = os.path.join(pp_root, "Libraries")
    q = _n(q.strip())
    if not q or not os.path.isdir(libs):
        return []
    num = re.fullmatch(r"(?:새찬송가|찬송가)?\s*(\d{1,3})\s*장?", q)
    hits = []
    for lib in sorted(os.listdir(libs)):
        d = os.path.join(libs, lib)
        if not os.path.isdir(d) or lib.startswith(("_", ".")) or "지난" in lib:
            continue
        for f in os.listdir(d):
            if not f.endswith(".pro"):
                continue
            name = _n(f[:-4])
            if num:
                if re.search(rf"(?<!\d){int(num.group(1))}\s*장", name):
                    hits.append((0 if "찬송" in name else 1, name, _n(lib), os.path.join(d, f)))
            elif _key(q) in _key(name):
                hits.append((0 if _key(name).startswith(_key(q)) else 1, name, _n(lib), os.path.join(d, f)))
    hits.sort(key=lambda x: (x[0], len(x[1])))
    return [{"name": n, "library": lib, "path": p} for _, n, lib, p in hits[:limit]]


def rtf_text(data):
    """ProPresenter RTF → 글. \\uN? 한글, \\par 줄바꿈, 그룹·제어어는 버림."""
    s = data.decode("utf-8", "ignore") if isinstance(data, bytes) else data
    out, i, depth, skip = [], 0, 0, []
    while i < len(s):
        ch = s[i]
        if ch == "{":
            depth += 1
            skip.append(skip[-1] if skip else False)
            if s.startswith("{\\*", i) or re.match(r"\{\\(fonttbl|colortbl|expandedcolortbl|stylesheet|info)", s[i:]):
                skip[-1] = True
            i += 1
        elif ch == "}":
            depth -= 1
            if skip:
                skip.pop()
            i += 1
        elif ch == "\\":
            m = re.match(r"\\u(-?\d+)\??", s[i:])
            if m:
                if not (skip and skip[-1]):
                    v = int(m.group(1))
                    out.append(chr(v + 65536 if v < 0 else v))
                i += m.end()
                continue
            m = re.match(r"\\([a-zA-Z]+)(-?\d+)? ?", s[i:])
            if m:
                if m.group(1) in ("par", "line") and not (skip and skip[-1]):
                    out.append("\n")
                i += m.end()
                continue
            if i + 1 < len(s) and s[i + 1] in "\\{}":
                if not (skip and skip[-1]):
                    out.append(s[i + 1])
                i += 2
                continue
            i += 2
        elif ch in "\r\n":
            i += 1
        else:
            if not (skip and skip[-1]):
                out.append(ch)
            i += 1
    return "".join(out).strip()


def lyrics(path):
    """→ {title, text}. text는 [단락 이름] + 장마다 빈 줄."""
    p = presentation_pb2.Presentation()
    with open(path, "rb") as f:
        p.ParseFromString(f.read())
    cue = {c.uuid.string: c for c in p.cues}
    blocks, last = [], None
    for g in p.cue_groups:
        gname = _n(g.group.name)
        if gname.lower() == "title":
            continue
        if re.match(r"^(?:찬양|결단찬양|특송|찬양대|성가대)(?:\s*·|$)", gname) or len(p.cue_groups) == 1:   # 묶음 이름이 곡 이름일 뿐 단락 이름이 아님
            gname = ""
        for x in g.cue_identifiers:
            c = cue.get(x.string)
            if not c or c.name in ("빈 화면", "제목"):
                continue
            texts = []
            for a in c.actions:
                if a.HasField("slide"):
                    for e in a.slide.presentation.base_slide.elements:
                        if e.element.HasField("text") and e.element.text.rtf_data:
                            t = rtf_text(e.element.text.rtf_data)
                            if t and e.element.name not in ("곡 제목", "꼬리표", "tag"):
                                texts.append(t)
            if not texts:
                continue
            body = "\n".join(texts)
            if gname != last and gname and gname != _n(p.name):
                body = f"[{gname}]\n{body}"
            last = gname
            blocks.append(body)
    m = re.match(r"^((?:\[[^\]]+\]\n)?)(?:새\s*)?찬송가\s*\d{1,3}\s*장[^\n]*(?:\n[^\n]*)?$", blocks[0]) if len(blocks) > 1 else None
    if m:   # 첫 장이 「새찬송가 370장 / 곡 이름」뿐이면 가사가 아님
        blocks[0:2] = [m.group(1) + blocks[1]] if not blocks[1].startswith("[") else [blocks[1]]
    name = _n(p.name or os.path.basename(path)[:-4])
    title = re.sub(r"^\s*\d{1,3}\s*[.)]?\s*", "", name)
    return {"title": title, "text": "\n\n".join(blocks)}
