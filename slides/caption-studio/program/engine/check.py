"""보내기 전 점검 · 보낸 뒤 확인 · 방송 PC 도착 확인 · 악보와 가사 맞춰 보기. 모두 이 컴퓨터에서 계산하고 AI를 쓰지 않는다."""
import datetime
import json
import os
import re
import unicodedata
import urllib.request

from . import layout, library

PLACE = re.compile(r"곡 제목|팀 이름|설교자 이름|홍길동|○○|000쪽|\{날짜\}|\{YYMMDD\}")
DAYS = "월화수목금토일"
MUST = {"lyrics": "가사", "bible": "성경 본문", "page": "내용", "sermon": "원고", "prayer": "명단"}


def missing(it, full=False):
    """이 항목에 아직 없는 것(없으면 빈 글). full: 화면 가득(가사 대신 악보를 쓸 수 있음)"""
    k, has = it.get("kind"), lambda f: bool(str(it.get(f) or "").strip())
    if full and k == "lyrics" and it.get("show") == "score":
        return "" if it.get("pics") else "악보"
    if k in MUST and not has("text"):
        return MUST[k]
    if k == "picture" and not it.get("pics"):
        return "그림"
    if k == "video" and not has("video"):
        return "영상"
    if k == "title" and not has("text"):
        return "설교 제목"
    if k == "label" and not has("text") and not it.get("follow") and (it.get("need") or re.search(r"대표기도|특송|찬양대|성가대|축도|봉독", it.get("label") or "")):
        return "이름"
    return ""


def progress(items, full=False):
    """→ (줄 수, 빈칸이 있는 줄 수). 앞 항목과 묶인 것은 한 줄로 센다(화면의 빈칸 채우기와 같게)."""
    rows = []
    for it in items:
        if it.get("join") and rows:
            rows[-1].append(it)
        else:
            rows.append([it])
    return len(rows), sum(1 for r in rows if any(missing(i, full) for i in r))


def preflight(svc, s, find, rules=None):
    """→ [{level: bad|warn, id, slide, title, text}] 급한 것부터. find: 그림·영상·소리 파일 찾는 함수들."""
    from . import church
    items = [it for it in svc.get("items", []) if it.get("enabled", True)]
    out = []

    def add(level, text, it=None, slide=None, title=""):
        out.append({"level": level, "text": text, "id": it.get("id") if it else None, "slide": slide, "title": title})
    if not items:
        add("bad", "보낼 항목이 없어요")
        return out
    for it in items:
        name = {"label": " ".join(x for x in (it.get("label"), it.get("text")) if x), "bible": it.get("ref"), "title": it.get("text"), "lyrics": it.get("title") or it.get("part") or "찬양"}.get(it.get("kind")) or it.get("title") or {"cover": "마침 화면" if it.get("mode") == "outro" else "대기 화면"}.get(it.get("kind")) or it.get("label") or "이름 없는 항목"
        A = lambda level, text, slide=None: add(level, text, it, slide, name)
        lack = missing(it, s.get("screen") == "full")
        if lack:
            A("bad", f"{lack}{'이' if (ord(lack[-1]) - 0xAC00) % 28 else '가'} 비어 있어요")
            continue
        ph = next((m.group() for f in ("title", "text", "ref", "sub", "label") for m in [PLACE.search(str(it.get(f) or ""))] if m), "")
        if ph:
            A("bad", f"견본 글 「{ph}」이 그대로 남아 있어요")
        for p in it.get("pics") or []:
            if not find["pic"](p.get("name")):
                A("bad", f"그림 파일을 찾을 수 없어요: {p.get('caption') or p.get('name')}")
        if it.get("video") and not find["video"](it["video"]):
            A("bad", f"영상 파일을 찾을 수 없어요: {it['video']}")
        if it.get("audio") and not find["sound"](it["audio"]):
            A("bad", f"소리 파일을 찾을 수 없어요: {it['audio']}")
        for i, sl in enumerate(layout.slides_for(it, s, review=True)):
            if sl.get("hidden"):
                continue
            for w in sl.get("warns", []):
                A("bad" if "넘어요" in w or "빈 장" in w or "줄이에요" in w else "warn", f"{i + 1}번째 장: {w}", i)
            v = sl.get("bar") or ""
            if church.is_church(v) and not os.path.exists(church.src_path(v) or ""):
                A("bad", "자막바 그림이 이 컴퓨터에 없어요", i)
                break
    title, date = svc.get("title") or "", svc.get("date") or ""
    try:
        d = datetime.date.fromisoformat(date)
        for word, day in (("주일", 6), ("금요", 4), ("수요", 2)):
            if word in title and d.weekday() != day:
                add("bad", f"예배 이름은 「{title}」인데 날짜가 {d.month}월 {d.day}일 {DAYS[d.weekday()]}요일이에요")
        if d < datetime.date.today():
            add("warn", f"지난 날짜예요({d.month}월 {d.day}일)")
        for it in items:   # 대기 화면·소식 표지에 적힌 날짜가 예배 날짜와 다르면(지난주 것을 이어받았을 때)
            m = re.search(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일", it.get("sub") or "")
            if m and it.get("kind") in ("cover", "page") and tuple(map(int, m.groups())) != (d.year, d.month, d.day):
                add("bad", f"적힌 날짜({m.group()})가 예배 날짜와 달라요", it, 0, it.get("title") or "대기 화면")
    except ValueError:
        add("warn", "예배 날짜가 비어 있어요")
    points = [(int(tag), it) for it in items if it.get("kind") == "sermon" and not it.get("spare") for kind, tag, _ in layout.sermon_blocks(it.get("text", "")) if kind == "point"]
    nums = [n for n, _ in points]
    gone = [n for n in range(1, max(nums, default=0)) if n not in nums]
    if gone:
        add("warn", f"설교 대지가 {max(nums)}번까지 있는데 {', '.join(map(str, gone))}번이 없어요", points[0][1], 0, "설교")
    twice = sorted({n for n in nums if nums.count(n) > 1})
    if twice:
        add("warn", f"설교 대지 {', '.join(map(str, twice))}번이 두 번 있어요", points[0][1], 0, "설교")
    seen = {}
    for it in items:
        key = (it.get("kind"), re.sub(r"\s+", "", str(it.get("text") or "")))
        if it.get("kind") == "lyrics" and key[1] and key in seen:
            add("warn", f"「{seen[key]}」과 가사가 똑같아요. 두 번 넣은 게 맞나요?", it, 0, it.get("title") or "찬양")
        seen.setdefault(key, it.get("title") or "찬양")
    n = sum(1 for it in items if it.get("kind") == "lyrics" and it.get("ai") and not it["ai"].get("own") and not it.get("checked_score"))
    if n:
        add("warn", f"AI가 악보에서 읽은 가사 {n}곡을 아직 악보와 맞춰 보지 않았어요")
    if rules:
        for level, text, it in rules(svc, items):
            add(level, text, it, 0 if it else None, (it or {}).get("title") or (it or {}).get("label") or "")
    out.sort(key=lambda x: x["level"] != "bad")
    return out


def read_back(path, slides):
    """저장한 .pro를 다시 읽어 글이 그대로 들어갔는지. 문제 있으면 글, 없으면 빈 글."""
    from . import pro  # noqa: F401
    import presentation_pb2
    p = presentation_pb2.Presentation()
    try:
        with open(path, "rb") as f:
            p.ParseFromString(f.read())
    except Exception as e:
        return f"파일을 다시 읽지 못했어요({e})"
    got = []
    for c in p.cues:
        if c.name == "빈 화면":
            continue
        t = [library.rtf_text(e.element.text.rtf_data) for a in c.actions if a.HasField("slide") for e in a.slide.presentation.base_slide.elements if e.element.text.rtf_data]
        got.append(sorted(x for x in t if x))
    want = [sorted(t["text"].strip() for t in s["texts"] if t["text"].strip()) for s in slides]
    n = lambda rows: [[re.sub(r"\s+", " ", x) for x in r] for r in rows]
    return "" if n(got) == n(want) else f"{len(want)}장을 넣었는데 파일에는 다르게 들어갔어요({len(got)}장)"


def pc_arrived(addr, names):
    """방송 PC의 ProPresenter 라이브러리에 이 이름들이 있는지(읽기만 한다). → {found, missing, library}"""
    nfc = lambda x: unicodedata.normalize("NFC", x)

    def get(path):
        with urllib.request.urlopen(f"http://{addr}{path}", timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))
    have, libs = set(), []
    for lib in get("/v1/libraries"):
        got = get(f"/v1/library/{lib['uuid']}")
        names_here = {nfc(x["name"]) for x in (got.get("items") if isinstance(got, dict) else got) or []}
        if names_here & {nfc(n) for n in names}:
            libs.append(lib["name"])
        have |= names_here
    return {"found": [n for n in names if nfc(n) in have], "missing": [n for n in names if nfc(n) not in have], "library": libs}


# ---------- 악보와 맞춰 보기 ----------
KEEP = re.compile(r"[0-9A-Za-z가-힣]")
LABEL = re.compile(r"^\s*(?:\[[^\]]*\]|\(?(?:후렴|간주|전주|verse|chorus|bridge|intro|ending|[A-Z]\d?|\d절)\)?\s*[:：]?)\s*$", re.I)


def _near(c, S):
    """짧은 글 c와 가장 비슷한 S의 토막: (다른 글자 수, 시작, 끝, 맞은 자리 {c자리: S자리})"""
    n, m = len(c), len(S)
    D = [[0] * (m + 1)] + [[i] + [0] * m for i in range(1, n + 1)]
    for i in range(1, n + 1):
        a, b, ch = D[i - 1], D[i], c[i - 1]
        for j in range(1, m + 1):
            b[j] = min(a[j - 1] + (ch != S[j - 1]), a[j] + 1, b[j - 1] + 1)
    j = end = min(range(m + 1), key=lambda k: D[n][k])
    i, hit = n, {}
    while i > 0 and j > 0:
        if D[i][j] == D[i - 1][j - 1] + (c[i - 1] != S[j - 1]):
            if c[i - 1] == S[j - 1]:
                hit[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif D[i][j] == D[i - 1][j] + 1:
            i -= 1
        else:
            j -= 1
    return D[n][end], j, end, hit


def _mark(raw, bad):
    """[[글, 다른지]…] 이어진 것끼리 묶어서."""
    out = []
    for i, ch in enumerate(raw):
        b = i in bad or (ch == " " and i - 1 in bad and i + 1 in bad)
        if out and out[-1][1] == b:
            out[-1][0] += ch
        else:
            out.append([ch, b])
    return out


def compare(text, score):
    """자막 가사와 악보 가사를 글자로 비교(띄어쓰기·문장부호는 안 봄). → {lines: [...], extra: [...], same}"""
    raw_score = "\n".join(l for l in (score or "").splitlines() if l.strip() and not LABEL.match(l))
    raw_score = re.sub(r"(?m)^\s*\d{1,2}\s*[.)]\s*", "", raw_score)
    pos = [i for i, ch in enumerate(raw_score) if KEEP.match(ch)]
    S = "".join(raw_score[i] for i in pos).lower()
    if not S:
        return {"lines": [], "extra": [], "same": 0}
    used, out, same = [False] * len(S), [], 0
    for ln, raw in enumerate((text or "").splitlines()):
        if not raw.strip() or LABEL.match(raw):
            continue
        head = re.match(r"\s*\d{1,2}\s*[.)]\s*", raw)
        off = head.end() if head else 0
        body = raw[off:]
        tail = re.search(r"\s*-?\s*아멘\s*$", body)
        core = body[:tail.start()] if tail and tail.start() > 0 and "아멘" not in S[-4:] else body
        at = [i for i, ch in enumerate(core) if KEEP.match(ch)]
        c = "".join(core[i] for i in at).lower()
        if not c:
            continue
        k = S.find(c)
        if k >= 0:
            same += 1
            while k >= 0:
                used[k:k + len(c)] = [True] * len(c)
                k = S.find(c, k + 1)
            continue
        cost, a, b, hit = _near(c, S)
        if cost > max(1, len(c) * .4):
            out.append({"line": ln, "kind": "none", "mine": _mark(raw.strip(), set(range(len(raw)))), "theirs": None})
            continue
        used[a:b] = [True] * (b - a)
        lo, hi = pos[a], pos[b - 1] + 1
        snip = raw_score[lo:hi]
        mine_bad = {off + at[i] for i in range(len(c)) if i not in hit}
        good = {pos[j] - lo for j in hit.values()}
        theirs_bad = {pos[j] - lo for j in range(a, b)} - good
        out.append({"line": ln, "kind": "diff", "mine": _mark(raw, mine_bad), "theirs": _mark(snip.replace("\n", " "), theirs_bad),
                    "fixed": raw[:off] + re.sub(r"\s+", " ", snip).strip() + (body[len(core):] if core != body else "")})
    extra, i = [], 0
    while i < len(S):
        if used[i]:
            i += 1; continue
        j = i
        while j < len(S) and not used[j]:
            j += 1
        if j - i >= 6:
            extra.append(re.sub(r"\s*\n\s*", " / ", raw_score[pos[i]:pos[j - 1] + 1]).strip())
        i = j
    return {"lines": out, "extra": extra, "same": same}
