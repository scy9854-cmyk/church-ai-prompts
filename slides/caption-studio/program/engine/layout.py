"""예배 항목 → 슬라이드(글상자 자리·글자·줄 나누기). 미리보기와 .pro가 같은 결과를 쓴다.

규칙(한 교회에서 매주 쓰며 다듬은 것):
- 한 장 두 줄까지. 상자 폭을 넘는 줄은 뜻이 끊기는 자리(쉼표·어미 뒤) 가운데 가까운 빈칸에서 나눈다.
- 한 줄만 남은 긴 장(상자 폭 75% 넘음)도 두 줄로 나눈다.
- 성경은 절이 끝나면 다음 장으로 넘기고, 꼬리표에 장절 범위를 쓴다.
"""
import re

from . import bars, church, fonts, screen

W, H = 1920, 1080
WHITE = "#ffffff"
CLAUSE_END = re.compile(r"([,.;:!?」』”’)]|[고며니되매면서여요라다네게도해])$")
# 뒤 낱말을 꾸미는 말로 줄이 끝나면 어색함(「…소원 내 / 주님」)
DANGLING = {"내", "나의", "주의", "그", "이", "저", "우리", "너의", "주님의", "온", "그의", "저의", "한", "더", "늘", "참", "그분의"}

# 항목 종류별 글상자(1920×1080 기준). layout: center = 가운데 하단, left = 왼쪽 하단,
# right = 오른쪽 하단(가사), middle = 화면 가운데 2줄(가사, 뒤에 배경 영상을 깔 때)
BOXES = {
    ("lyrics", "center"): dict(x=160, y=815, w=1600, h=210, size=72, align="center", lh=1.2),
    ("lyrics", "left"): dict(x=90, y=770, w=900, h=270, size=70, align="left", lh=1.25),
    # 11/30 한 교회 「아래 2줄, 왼쪽 정렬, 오른쪽 정렬, 가운데 2줄(뒷배경)」 — 오른쪽·가운데는 바 없이
    ("lyrics", "right"): dict(x=330, y=815, w=1500, h=210, size=72, align="right", lh=1.2),
    ("lyrics", "middle"): dict(x=60, y=290, w=1800, h=500, size=110, align="center", lh=1.15),
    ("bible", "center"): dict(x=170, y=828, w=1580, h=200, size=62, align="center", lh=1.25),
    ("bible", "left"): dict(x=90, y=790, w=1000, h=240, size=60, align="left", lh=1.25),
}
TAG = dict(x=150, y=748, w=900, h=64, size=50)  # 성경 장절 꼬리표 / 제목 위 작은 글 (12/7: 50pt 이상)


def _w(t, font, size):
    return fonts.width(t, font, size)


def _split_once(line, font, size):
    """빈칸에서 둘로. 뜻이 끊기는 자리를 먼저, 그다음 가운데에 가까운 자리."""
    sp = [i for i, c in enumerate(line) if c == " "]
    if not sp:
        return [line]
    total = _w(line, font, size)

    def score(i):
        off = abs(_w(line[:i], font, size) - total / 2) / max(total, 1)
        left = line[:i].rsplit(" ", 1)[-1]
        return off - (0.12 if CLAUSE_END.search(line[:i]) else 0) + (0.3 if left in DANGLING else 0)
    i = min(sp, key=score)
    return [line[:i], line[i + 1:]]


def _fit_lines(text, font, size, limit):
    """한 줄을 상자 폭에 맞게 여러 줄로."""
    out, todo = [], [text.strip()]
    while todo:
        t = todo.pop(0)
        if _w(t, font, size) <= limit or " " not in t:
            out.append(t)
        else:
            todo[0:0] = _split_once(t, font, size)
    return out


def lyric_pages(text, font, size, limit):
    """가사(빈 줄로 단락) → [(단락 이름, '줄1\n줄2'), ...]"""
    pages = []
    name, n = None, {}
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
        if lines and re.fullmatch(r"\[[^\]]+\]", lines[0]):
            name = lines.pop(0)[1:-1].strip()
        if not lines:
            continue
        label = name or "가사"
        units = []
        for l in lines:
            parts = _fit_lines(l, font, size, limit)
            # 두 줄 넘게 나뉜 줄은 두 줄씩 따로
            units += [parts[i:i + 2] for i in range(0, len(parts), 2)] if len(parts) > 1 else [parts]
        cur = []
        for u in units:
            if len(u) == 2 or len(cur) == 2:
                if cur:
                    pages.append((label, cur))
                cur = []
            if len(u) == 2:
                pages.append((label, u))
            else:
                cur += u
        if cur:
            pages.append((label, cur))
    out = []
    for label, ls in pages:
        if len(ls) == 1 and " " in ls[0] and _w(ls[0], font, size) > limit * 0.75:
            ls = _split_once(ls[0], font, size)
        n[label] = n.get(label, 0) + 1
        out.append((f"{label}-{n[label]}" if label != "가사" else f"{len(out) + 1}", "\n".join(ls)))
    return out


VERSE = re.compile(r"(?:^|\s)(\d{1,3})\s*(?=\S)")


REST = re.compile(r"([,.;:!?」』”’)]|니|며|고|매|되|면|거늘|진대|으나|하나|이나|는데|하여|되어|하사|내사|르사|키사|으사|라|다)$")   # 장을 넘기기 좋은 자리(CLAUSE_END보다 뚜렷하게 쉬는 곳)
NOT_REST = {"유다", "나라", "보다", "마다", "우리나라", "날마다", "사람마다", "자마다", "모든", "그리고"}


def split_even(words, k, fits):
    """낱말들을 k장으로 고르게(12/23, 다른 교회 PPT 도구에서 배운 것). 나누는 자리는 「…니, …며, …고」처럼 말이 쉬는 곳을 먼저.
    어느 장이든 fits(낱말들)가 아니면 None."""
    if k < 2 or len(words) < k:
        return None
    pos, acc = [], 0
    for w in words:
        acc += len(w) + 1
        pos.append(acc)
    cuts, start = [], 0
    for j in range(1, k):
        want, last = acc * j / k, len(words) - (k - j)
        near = [i for i in range(start, last) if abs(pos[i] - want) <= acc / k * 0.4]
        good = [i for i in near if REST.search(words[i]) and words[i] not in NOT_REST] or [i for i in near if CLAUSE_END.search(words[i])]
        pick = min(good or near or range(start, last), key=lambda i: abs(pos[i] - want))
        cuts.append(pick + 1)
        start = pick + 1
    out = [words[a:b] for a, b in zip([0] + cuts, cuts + [len(words)])]
    return out if all(p and fits(p) for p in out) else None


def _split_pages(words, least, fits):
    """한 장에 안 들어가는 글 → 낱말 묶음들. 되도록 적은 장으로."""
    for k in range(max(2, least), max(2, least) + 6):
        got = split_even(words, k, fits)
        if got:
            return got
    out, cur = [], []   # 낱말 하나가 칸보다 긴 것 같은 드문 때
    for w in words:
        if cur and not fits(cur + [w]):
            out.append(cur); cur = []
        cur.append(w)
    return out + ([cur] if cur else [])


def verses_of(text):
    """본문 → [(절 번호 또는 None, 글)…]. 절 번호가 앞에 있으면 절마다 나눈다. 장이 바뀌는 절은 「2:1」."""
    out = []
    for p in re.split(r"(?:(?<=\s)|^)(?=\d{1,3}(?::\d{1,3})?\s)", re.sub(r"\s+", " ", (text or "").strip())):
        if p.strip():
            m = re.match(r"(\d{1,3}(?::\d{1,3})?)\s+(.*)", p.strip())
            out.append((m.group(1), m.group(2)) if m else (None, p.strip()))
    return out


def with_chapter(ref, verses):
    """절 목록에 장절 꼬리표를 붙인다 → [(꼬리표, 번호, 글)]. 절 번호가 다시 작아지면 다음 장(「누가복음 1:80-2:2」)."""
    m = re.match(r"^(.*?)\s*(\d+)\s*[:장]", ref or "")
    book, chap, prev, out = (m.group(1), int(m.group(2)), 0, []) if m else ("", 0, 0, [])
    for num, body in verses:
        if num:
            c, _, num = num.rpartition(":")
            chap = int(c) if c and chap else chap + 1 if chap and int(num) <= prev else chap
            prev = int(num)
        out.append((f"{book} {chap}:{num}" if num and chap else ref, num, body))
    return out


def bible_pages(ref, text, font, size, limit, per=2):
    """본문(절 번호가 앞에 있으면 절마다 장을 넘김) → [(꼬리표, 본문), ...]"""
    out = []
    for tag, _, body in with_chapter(ref, verses_of(text)):
        words = body.split()
        fits = lambda ws: _balance(ws, font, size, limit, per) is not None
        if fits(words):
            out.append((tag, "\n".join(_wrap(words, font, size, limit))))
            continue
        least = -(-len(_wrap(words, font, size, limit)) // per)
        out += [(tag, "\n".join(_balance(p, font, size, limit, per) or _wrap(p, font, size, limit))) for p in _split_pages(words, least, fits)]
    return out


def _wrap(words, font, size, limit):
    """낱말들을 칸 너비에 차례로 채운 줄들."""
    lines, cur = [], ""
    for wd in words:
        nxt = (cur + " " + wd).strip()
        if cur and _w(nxt, font, size) > limit:
            lines.append(cur); cur = wd
        else:
            cur = nxt
    return lines + ([cur] if cur else [])


def nice_lines(words, font, size, limit):
    """낱말들을 가장 적은 줄 수로, 길이가 고르고 말이 쉬는 곳에서 끊기게(화면 가득의 읽는 글, 12/23 「줄 정렬이 어색」)."""
    n = len(_wrap(words, font, size, limit))
    if n < 2:
        return [" ".join(words)]
    sp = _w(" ", font, size)
    ws = [_w(x, font, size) for x in words]
    want = (sum(ws) + sp * (len(ws) - n)) / n

    def rest(i):   # words[i] 뒤에서 끊을 때의 어색함
        w = words[i]
        return .12 if w in DANGLING else 0 if REST.search(w) and w not in NOT_REST else .012 if CLAUSE_END.search(w) else .045
    best = {0: (0, [])}   # 끝난 낱말 수 → (값, 자른 자리)
    for k in range(n):
        nxt = {}
        for a, (cost, cuts) in best.items():
            x = -sp
            for b in range(a, len(words)):
                x += ws[b] + sp
                if x > limit and b > a:
                    break
                if (k == n - 1) != (b == len(words) - 1):
                    continue
                c = cost + ((x - want) / limit) ** 2 + (rest(b) if b < len(words) - 1 else 0)
                if b + 1 not in nxt or c < nxt[b + 1][0]:
                    nxt[b + 1] = (c, cuts + [b + 1])
        best = nxt
    if len(words) not in best:
        return _wrap(words, font, size, limit)
    cuts = [0] + best[len(words)][1]
    return [" ".join(words[a:b]) for a, b in zip(cuts, cuts[1:])]


def full_verse(body, font, size, limit, height, lh, least=1.15):
    """전체화면 말씀 한 절 → [(글, 줄 간격)]. 글자는 줄이지 않고 줄 간격만 least까지 좁혀 한 장에, 그래도 넘치면 말이 쉬는 자리에서 다음 장(주일 3부 11/22 규칙)."""
    words, most = body.split(), max(1, int(height // (size * least)))
    tight = lambda n: min(lh, height / (n * size))
    lines = _wrap(words, font, size, limit)
    if len(lines) <= most:
        lines = even_lines("\n".join(lines), font, size, limit).split("\n")
        return [("\n".join(lines), tight(len(lines)))]
    out = []
    for p in _split_pages(words, -(-len(lines) // most), lambda ws: len(_wrap(ws, font, size, limit)) <= most):
        rows = even_lines("\n".join(_wrap(p, font, size, limit)), font, size, limit).split("\n")
        out.append(("\n".join(rows), tight(len(rows))))
    return out


def _balance(words, font, size, limit, per):
    """낱말들을 per줄 안에 고르게(한 줄에 들어가면 한 줄). 안 들어가면 None."""
    def fill(cap):
        lines, cur = [], ""
        for wd in words:
            nxt = (cur + " " + wd).strip()
            if cur and _w(nxt, font, size) > cap:
                lines.append(cur); cur = wd
            else:
                cur = nxt
        return lines + [cur]
    n = len(fill(limit))
    if n > per:
        return None
    lo, hi = 0, limit
    for _ in range(18):
        mid = (lo + hi) / 2
        got = fill(mid)
        lo, hi = (lo, mid) if len(got) <= n and max(_w(x, font, size) for x in got) <= mid else (mid, hi)
    return fill(hi)


def even_lines(text, font, size, limit):
    """줄 수는 그대로 두고 줄 길이를 고르게(마지막 줄에 낱말 하나만 남지 않게)."""
    n, words = len(text.split("\n")), text.split()
    if n < 2:
        return text
    lo, hi = _w(" ".join(words), font, size) / n, limit
    step = max((hi - lo) / 24, 1)
    while lo < hi:
        rows, cur = [], ""
        for w in words:
            nxt = f"{cur} {w}".strip()
            if cur and _w(nxt, font, size) > lo:
                rows.append(cur)
                cur = w
            else:
                cur = nxt
        rows.append(cur)
        if len(rows) <= n and all(_w(r, font, size) <= limit for r in rows):
            return "\n".join(rows)
        lo += step
    return text


def verse_pages(num, body, font, size, limit, per, small=0):
    """한 절 → [(글, 글자 크기)]. 기존 자막 도구(5050) 규칙(12/22): 절 번호를 글 앞에, 되도록 한 장(small까지 줄여 봄),
    안 되면 원래 크기로 구절 끝(쉼표·연결어미)에서 다음 장."""
    words = ((num + " ") if num else "").split() + body.split()
    for z in range(size, (small or size) - 1, -2):
        got = _balance(words, font, z, limit, per)
        if got:
            return [("\n".join(got), z)]
    clauses, cur = [], []
    for wd in words:
        cur.append(wd)
        if CLAUSE_END.search(wd):
            clauses.append(cur); cur = []
    if cur:
        clauses.append(cur)
    pages, page = [], []
    fits = lambda ws: _balance(ws, font, size, limit, per) is not None
    for c in clauses:
        if fits(page + c):
            page += c; continue
        if page and _w(" ".join(page), font, size) >= 0.5 * limit * per:
            pages.append(page); page = []
        for wd in c:
            if page and not fits(page + [wd]):
                pages.append(page); page = []
            page.append(wd)
    if page:
        pages.append(page)
    return [("\n".join(_balance(p, font, size, limit, per)), size) for p in pages]


VERSE_LABEL = re.compile(r"^(?:V|Verse|verse|절)?\s*(\d{1,2})\s*절?$")


def hymn_text(text, numbers=False, amen=False):
    """찬송가: 절 첫 장 앞에 「N. 」(단락 이름 [1]·[1절]·[V1]·[Verse 1]), 곡 끝에 아멘 한 번(한 교회 11/22 규칙)."""
    text = re.sub(r"[ \t]*-[ \t]*아멘", " 아멘", text)  # 원문의 「-아멘」 기호 빼기(12/5)
    if not (numbers or amen):
        return text
    blocks = re.split(r"\n\s*\n", text.strip())
    out, label, fresh = [], None, False
    for b in blocks:
        lines = b.strip().splitlines()
        if lines and re.fullmatch(r"\[[^\]]+\]", lines[0].strip()):
            label, fresh = lines[0].strip()[1:-1].strip(), True
            head, body = [lines[0]], lines[1:]
        else:
            head, body = [], lines
        m = VERSE_LABEL.match(label or "")
        if numbers and fresh and m and body and not re.match(r"^\d+\.\s", body[0]):
            body[0] = f"{int(m.group(1))}. {body[0]}"
        if body:
            fresh = False
        out.append("\n".join(head + body))
    if amen and out:  # 12/7: 아멘은 곡 끝에만 — 중간 절 끝의 아멘(줄 끝 「 아멘」·「아멘」 한 줄)은 뺀다
        for i in range(len(out) - 1):
            out[i] = re.sub(r"\n?[ \t]*아멘[ \t]*$", "", out[i].rstrip())
        out = [b for b in out if b.strip()]
        if not out[-1].rstrip().endswith("아멘"):
            out[-1] = out[-1].rstrip() + "\n아멘"
    return "\n\n".join(out)


def fill_lines(text, font, size, limit):
    """한 줄을 최대한 채우고 넘친 낱말부터 다음 줄로(설교 대지 — 12/6 「한 줄에 넣을 수 있으면 한 줄에 최대한」)."""
    lines, cur = [], ""
    for wd in text.split():
        nxt = (cur + " " + wd).strip()
        if cur and _w(nxt, font, size) > limit:
            lines.append(cur)
            cur = wd
        else:
            cur = nxt
    if cur:
        lines.append(cur)
    return lines


POINT = re.compile(r"^\s*(?:대지\s*)?(\d{1,2})\s*[.]\s*(\S.*)$")   # 「1)」은 대지 안의 작은 항목이라 글 그대로(12/22)
ORDINAL = ["첫째", "둘째", "셋째", "넷째", "다섯째", "여섯째", "일곱째"]
_ORD = re.compile(r"^\s*(?:(" + "|".join(ORDINAL) + r")(?:로|는)?\s*[,.:]\s*|([①-⑩])\s*|([Ⅰ-Ⅹ]|[IVX]{1,4}(?=\s*\.))\s*[.)]?\s*)(\S.*)$")
_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}


def ordinal(line):
    """「첫째, …」 「① …」 「Ⅰ. …」 → (번호, 나머지 글, 적힌 그대로 둘 글). 대지가 아니면 None(12/23)."""
    m = _ORD.match(line)
    if not m:
        return None
    a, b, c, rest = m.groups()
    n = ORDINAL.index(a) + 1 if a else ord(b) - 0x245F if b else _ROMAN.get(c) or ord(c) - 0x215F
    return (str(n), rest, line.strip() if a else f"{n}. {rest}") if 0 < n <= 10 else None


REF = re.compile(r"^[\(\[〈<]?\s*((?:요한[1-3]서|(?:[1-3]\s*)?[가-힣]{1,8})\s*\d{1,3}\s*[:장]\s*\d{1,3}(?:\s*절)?(?:\s*[-~]\s*(?:\d{1,3}\s*[:장]\s*)?\d{1,3}(?:\s*절)?)?(?:\s*,\s*(?:\d{1,3}\s*:\s*)?\d{1,3}(?:\s*-\s*\d{1,3})?(?![가-힣\d]))*(?:\s*\([가-힣]*(?:역|개정)\))?)\s*[\)\]〉>]?\s*(.*)$")
QUESTION = re.compile(r"^\s*(?:Q|질문)\s*[.:)]\s*")


def sermon_blocks(text):
    """설교 원고(빈 줄로 단락) → [(종류, 꼬리표, 글)]. 종류: point 대지 · verse 본문 구절 · question 질문 · text 강조 글.
    - 「1. …」·「대지 1. …」·「첫째, …」·「① …」·「Ⅰ. …」 → 대지   - 「야고보서 4:13 …」·「(약 4:13) …」 → 본문 구절(꼬리표 = 장절)
    - 「Q. …」 → 질문                 - 그 밖의 단락 → 강조 글(가사처럼 두 줄씩)"""
    out = []
    for block in re.split(r"\n\s*\n", (text or "").strip()):
        lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
        if not lines:
            continue
        first, rest = lines[0], lines[1:]
        own = re.match(r"^\[([^\[\]]{1,24})\]$", first)
        m = REF.match(first)
        if m and own and REF.match(own.group(1)) and REF.match(own.group(1)).group(2):   # 「[아가 1:6 표준새번역]」
            m = None
        if m and (m.group(2) or rest):
            out.append(("verse", re.sub(r"\s+", " ", m.group(1)), " ".join([m.group(2)] + rest).strip()))
            continue
        m = re.match(r"^\[([^\[\]]{1,24})\]$", first)
        if m and rest:   # 「[세례 서약 1]」처럼 꼬리표를 직접 적은 글(예식 서약, 낱말 풀이)
            out.append(("tagged", m.group(1).strip(), " ".join(rest)))
            continue
        m = POINT.match(first)
        if m and len(lines) <= 2:
            out.append(("point", m.group(1), f"{m.group(1)}. " + " ".join([m.group(2)] + rest)))
            continue
        o = ordinal(first) if len(lines) <= 2 else None
        if o:
            out.append(("point", o[0], " ".join([o[2]] + rest)))
            continue
        if QUESTION.match(first):
            out.append(("question", "", "\n".join(lines)))
            continue
        out.append(("text", "", "\n".join(lines)))
    return out


PAGE_TITLE = dict(x=230, y=160, w=1460, h=90, size=64, align="left", lh=1.0)
PAGE_BODY = dict(x=250, y=290, w=1420, h=640, size=52, align="left", lh=1.45, valign="top")
HANG = re.compile(r"^([^:：]{1,14}[:：]\s*)(.+)$")


def page_lines(text, font, size, limit):
    """전체화면 글: 줄이 넘으면 다음 줄을 「항목:」 뒤 글자 시작에 맞춰 들여쓴다(교회소식 서식, 11/29)."""
    out = []
    for raw in text.splitlines():
        raw = raw.rstrip()
        if not raw:
            out.append("")
            continue
        m = HANG.match(raw)
        indent = ""
        if m:
            w = _w(m.group(1), font, size)
            full = max(_w("\u3000", font, size), 1)
            half = max(_w(" ", font, size), 1)
            n_full = int(w // full)
            indent = "\u3000" * n_full + " " * int(round((w - n_full * full) / half))
        words, cur = raw.split(" "), ""
        for wd in words:
            nxt = (cur + " " + wd) if cur else wd
            if cur and _w(nxt, font, size) > limit:
                out.append(cur)
                cur = indent + wd
            else:
                cur = nxt
        out.append(cur)
    return out


def page_pages(text, font, size, box):
    """줄 수가 상자 높이를 넘으면 다음 장으로. 「---」 줄로 직접 장을 나눌 수 있다."""
    per = max(1, int(box["h"] // (size * box["lh"])))
    pages = []
    for chunk in re.split(r"(?m)^\s*-{3,}\s*$", text.strip()):
        lines = page_lines(chunk.strip("\n"), font, size, box["w"])
        while lines and not lines[-1].strip():
            lines.pop()
        for i in range(0, len(lines), per):
            part = lines[i:i + per]
            while part and not part[0].strip():
                part.pop(0)
            if part:
                pages.append("\n".join(part))
    return pages or [""]


def _cover_slides(item, settings, font):
    """대기·마침 화면 한 장: 로고(있으면) · 큰 글 · 교회 이름 · 작은 글."""
    outro = item.get("mode") == "outro"
    style = item.get("cover_style") or "deep"
    video = (item.get("video") or "").strip()
    logo = bool(item.get("logo", True)) and bool(settings.get("logo"))
    church = (item.get("church") if item.get("church") is not None else settings.get("church", "")).strip()
    big = (item.get("text") or "").strip() or ("한 주간 승리하세요" if outro else "예배")
    sub = (item.get("sub") or "").strip()
    dark = style == "light" and not video
    lw, lh = settings.get("logo_size") or (300, 300)  # 마크 비율대로 760×260 안에 맞춤(가로로 긴 마크도 크게)
    k = min(760 / max(lw, 1), 260 / max(lh, 1))
    lw, lh = round(lw * k), round(lh * k)
    top = 190 if logo else 300
    texts = []
    y = top + (lh + 50 if logo else 0)
    texts.append(dict(x=160, y=y, w=1600, h=160, size=104 if outro else 120, align="center", lh=1.05, text=big, role="main"))
    y += 175
    if church:
        texts.append(dict(x=160, y=y, w=1600, h=80, size=58, align="center", lh=1.0, text=church, role="church"))
        y += 90
    if sub:
        texts.append(dict(x=160, y=y, w=1600, h=70, size=50, align="center", lh=1.0, text=sub, role="sub"))
    s = {"name": "마침" if outro else "대기", "bar": "none", "texts": texts, "cover": True,
         "bg": None if video else {"kind": "cover", "style": style}, "video": video or None,
         "logo": dict(x=(1920 - lw) // 2, y=top, w=lw, h=lh) if logo else None}
    for t in texts:
        t["font"] = font
        t["color"] = INK_DARK if dark else WHITE
        t["shadow"] = not dark
    return [s]


INK_DARK = "#2b2622"


def _video_slides(item):
    """영상 한 장: 화면 가득 틀고, 한 번 재생이면 끝 장면에 멈춘다."""
    v = (item.get("video") or "").strip()
    return [{"name": (item.get("title") or "").strip() or "영상", "bar": "none", "texts": [], "cover": True, "video": v,
             "play": {"loop": item.get("play") == "loop", "sound": item.get("sound") is not False}}] if v else []


# ProPresenter 글상자 이름: 매주 쓰는 테마와 같게(룩이 다른 테마를 입힐 때 이 이름으로 글을 옮긴다)
EL_NAMES = {"lyrics": {"tag": "곡 제목", "가사": "가사"}, "bible": {"tag": "본문 장절", "num": "절 번호", "main": "본문"}, "sermon": {"tag": "본문 장절", "num": "절 번호", "main": "본문"},
            "label": {"main": "순서", "name": "이름"}, "title": {"main": "설교 제목", "sub": "본문 · 설교자", "more": "부제", "ref": "본문", "who": "설교자"},
            "cover": {"name": "예배 이름", "date": "날짜", "main": "예배 이름", "church": "교회 이름", "sub": "작은 글"}, "page": {"num": "번호", "head": "제목", "title": "제목", "main": "내용", "date": "날짜"}}


def _raw_slides(item, settings):
    slides = _raw(item, settings)
    names = EL_NAMES.get(item.get("kind", "lyrics"), {})
    if item.get("ndi_only") and item.get("kind") == "lyrics":   # 현장 테마에는 「곡 제목」 칸이 안 보임 → 유튜브에만 가사
        names = dict(names, 가사="곡 제목")
    if item.get("kind") == "label" and item.get("label") == "성경봉독":
        names = dict(names, name="본문")
    for s in slides:
        creed = "fp_creed" in ((s.get("bg") or {}).get("style") or "")
        for t in s["texts"]:
            t["el"] = next((names[r] + t["role"][len(r):] for r in ("main", "num") if s.get("screen") and r in names and re.fullmatch(r + r"\d+", t.get("role") or "")), None) or ({"head": "머리말", "main": "본문"} if creed else {"main": "제목", "date": "날짜"} if s["name"] == "표지" else names).get(t.get("role"), t.get("role", "글"))
    v = (item.get("video") or "").strip()
    if v and slides and item.get("kind") not in ("cover", "video") and not slides[0].get("video") and not (settings.get("screen") == "full" and (item.get("kind") != "lyrics" or slides[-1].get("picture"))):   # 배경 영상은 첫 장에서 시작해 항목이 끝날 때까지
        slides[0]["video"] = v
        for s in slides[1:]:
            s["under"] = v   # 미리보기용: 첫 장에서 튼 영상이 뒤에 계속 돈다
    return slides


def _raw(item, settings):
    """한 항목의 슬라이드 목록(장마다 고친 것 적용 전). 각 슬라이드: {name, texts:[{...}], bar}"""
    kind = item.get("kind", "lyrics")
    font = settings.get("font") or fonts.DEFAULT_FONT
    layout = item.get("layout") or "center"
    bar = item.get("bar") or settings.get("bar_style") or "glass"
    if settings.get("screen") == "full":   # 화면 가득(프로젝터·TV)으로 만드는 예배
        got = screen.slides(item, settings, (settings.get("screen_opt") or {}).get("design") or item.get("bar") or settings.get("screen_set") or bar, font)
        if got is not None:
            return got
    if ((kind if kind != "sermon" else "bible"), layout) not in BOXES:
        layout = "center"
    bar = _bar_for(layout, bar)
    if kind == "prayer":
        return _prayer_slides(item, font, church.set_of(bar))
    if kind == "video":
        return _video_slides(item)
    if church.is_church(bar):
        cs = church.set_of(bar)
        got = (_full_slides(item, cs, font) or _church_slides(item, settings, cs, font)) if cs else None
        if got is not None:
            return got
        bar = settings.get("bar_style") if not church.is_church(settings.get("bar_style")) else "glass"
    slides = []
    if kind in ("lyrics", "bible"):
        b = BOXES[(kind, layout)]
        if item.get("wide") and layout == "left":   # 우리 교회 3부 찬양: 줄이 길어 칸을 넓게(12/13)
            b = dict(b, w=1400)
            left = next((c for c in ("y27_3", "sun3") if church.has(c, "special_left")), None)
            if left and bar == "shade_left":   # 넓은 칸 끝까지 그늘이 닿는 우리 교회 그림
                bar = f"church:{left}:special_left"
        if item.get("bg_song") and layout == "middle":   # 우리 교회 금요 결단찬양은 116
            b = dict(b, size=116)
        pad = 0
        limit = b["w"] - pad
        if kind == "lyrics":
            text = hymn_text(item.get("text", ""), item.get("verse_numbers"), item.get("amen"))
            pages = lyric_pages(text, font, b["size"], limit)
            if item.get("title_first") and (item.get("title") or "").strip():  # 첫 장 = 곡 제목(라이브러리 원소스처럼)
                pages = [("제목", "\n".join(_fit_lines(item["title"].strip(), font, b["size"], limit)[:2]))] + pages
            for name, t in pages:
                # 글상자 이름 「가사」 → 테마 「가사」를 입혀도 글이 그대로 옮겨감
                slides.append({"name": name, "bar": bar, "texts": [dict(b, text=t, role="가사")]})
        else:
            pages = bible_pages(item.get("ref", "") or item.get("title", ""), item.get("text", ""), font, b["size"], limit)
            for tag, t in pages:
                texts = [dict(b, text=t, role="main")]
                if tag:
                    tx = dict(TAG, x=b["x"] if layout == "left" else TAG["x"], text=tag, role="tag", align="left", lh=1.0)
                    texts.append(tx)
                slides.append({"name": tag or "본문", "bar": bar, "texts": texts, "tag": bool(tag) and bar not in bars.SHADOW_TEXT})
    elif kind == "sermon":  # 12/7 설교 원고 → 본문 구절·대지·질문·강조 글 (한 교회 12월 주일 말씀 자막 방식)
        b = BOXES[("bible", layout)]
        names = {"point": "대지", "verse": "본문", "question": "질문", "text": "강조"}
        for kind_, tag, body in sermon_blocks(item.get("text", "")):
            if kind_ in ("verse", "tagged"):
                for tg, t in bible_pages(tag, body, font, b["size"], b["w"]):
                    tx = dict(TAG, x=b["x"] if layout == "left" else TAG["x"], text=tg, role="tag", align="left", lh=1.0)
                    slides.append({"name": tg, "group": names.get(kind_, tag), "bar": bar, "tag": bar not in bars.SHADOW_TEXT,
                                   "texts": [dict(b, text=t, role="main"), tx]})
            elif kind_ == "point":
                ls = fill_lines(body, font, b["size"] + 6, b["w"])
                for i in range(0, len(ls), 2):
                    slides.append({"name": f"대지 {tag}", "group": names[kind_], "bar": bar,
                                   "texts": [dict(b, size=b["size"] + 6, text="\n".join(ls[i:i + 2]), role="main")]})
            else:
                for _, t in lyric_pages(body, font, b["size"], b["w"]):
                    slides.append({"name": names[kind_], "group": names[kind_], "bar": bar, "texts": [dict(b, text=t, role="main")]})
    elif kind == "picture":  # 12/7 전체화면 그림 장(슬라이드 안 그림 요소 — 방송 PC 썸네일이 보이는 방식)
        for i, pc in enumerate(item.get("pics") or [], 1):
            if pc.get("name"):
                slides.append({"name": (pc.get("caption") or "").strip() or f"그림 {i}", "bar": "none", "texts": [],
                               "picture": pc["name"], "cover": True})
        return slides
    elif kind == "title":
        sub = item.get("sub", "").strip()
        texts = [dict(x=160, y=830 if sub else 845, w=1600, h=110, size=80, align="center", lh=1.1,
                      text=item.get("text", "").strip() or item.get("title", ""), role="main")]
        if sub:
            texts.append(dict(x=160, y=940, w=1600, h=74, size=52, align="center", lh=1.0, text=sub, role="sub"))
        slides.append({"name": "제목", "bar": bar, "texts": texts})
    elif kind == "label":
        lab, name = item.get("label", "").strip(), item.get("text", "").strip()
        texts = [dict(x=160, y=845, w=1600, h=110, size=78, align="center", lh=1.1,
                      text=(f"{lab}  {name}" if lab and name else lab or name), role="main")]
        slides.append({"name": lab or name or "순서", "bar": bar, "texts": texts})
        if item.get("audio") and item.get("audio_at") == "next":  # 같은 화면 한 장 더(차임벨처럼) — 소리는 이 장에서
            slides.append({"name": (lab or "순서") + " 소리", "bar": bar, "texts": [dict(t) for t in texts], "audio_here": True})
        elif item.get("audio_at") == "blank":
            slides.append(_music_slide(item))
    elif kind == "cover":
        return _cover_slides(item, settings, font)
    elif kind == "page":
        title = (item.get("title") or "").strip()
        body = dict(PAGE_BODY, size=int(item.get("page_size") or PAGE_BODY["size"]))   # 12/22 글자 크기·가운데 정렬(사도신경 등)
        if item.get("page_center"):
            body.update(align="center", valign="middle")
        for i, t in enumerate(page_pages(item.get("text", ""), font, body["size"], body)):
            texts = [dict(body, text=t, role="main")]
            if title:
                texts.append(dict(PAGE_TITLE, text=title, role="title"))
            slides.append({"name": f"{title or '전체화면'} {i + 1}", "bar": "none", "texts": texts,
                           "bg": {"kind": "page", "style": "v3"}, "logo": None})
    for s in slides:
        _paint(s, font)
    return slides


# ---------- 기도 명단(12/22 금요기도회에서 확정): 왼쪽 이름 · 오른쪽 작은 글씨로 증상, 한 사람씩 떨어뜨려 되도록 한 장 ----------
PRAYER_SIZE, PRAYER_MIN = 78, 56
WHO = re.compile(r"(?:장로|집사|권사|성도|목사|전도사|사모|선교사|간사|어머|아버|부모|자매|형제|할머|할아버|시어머|시아버|장모|장인)님(?:\([^)]*\))?,?$"
                 r"|^(?:청년|어린이|어머니|아버지|아들|딸|남편|아내|부인|손자|손녀|동생|언니|누나|오빠|형|조카|며느리|사위|가족)(?:\([^)]*\))?,?$")


def _name_len(item):
    """맨 앞 이름 부분의 글자 수(「이가온 집사님 어머님(정새롬 권사님)」까지). 못 찾으면 0. 「이름 | 증상」으로 적으면 그 자리."""
    n = last = 0
    for k, m in enumerate(re.finditer(r"[^\s(]+(?:\([^)]*\))?|\([^)]*\)", item)):
        if WHO.search(m.group()):
            n, last = m.end(), k
        elif n and k - last > 1:
            break
    return n


def prayer_pages(text, font, area):
    """명단 글(한 줄에 한 사람) → [[(역할, 글, x, y, w, h, 크기)…]…]. 글씨 56 아래로는 줄이지 않고, 그래도 넘치면 장을 나눈다."""
    X, Y, WD, HT = area
    raw = [re.sub(r"^\s*(?:\d{1,2}\s*[.)]|[-·•○])\s*", "", x).strip() for x in (text or "").splitlines() if x.strip()]
    items, dot = [], sum(x.endswith(".") for x in raw) * 2 > len(raw)   # 마침표로 끝나는 명단이면 마침표 없는 줄은 다음 줄과 한 사람
    for x in raw:
        if items and dot and not items[-1].endswith("."):
            items[-1] += " " + x
        else:
            items.append(x)
    pairs = [tuple(y.strip() for y in x.split("|", 1)) if "|" in x else (x[:_name_len(x)].strip(), x[_name_len(x):].strip()) for x in items]
    if not pairs:
        return []

    def wrap(units, z, limit):
        ls, cur = [], ""
        for u, sp in units:
            new = cur + (" " if sp and cur else "") + u
            if cur and _w(new, font, z) > limit:
                ls.append(cur); cur = u
            else:
                cur = new
        return ls + [cur]
    names = lambda s: [(m.group().strip(), m.group()[0] == " " or not m.start()) for m in re.finditer(r"\s?\([^)]*\)|\s?.+?님,?(?=[\s(]|$)|\s?[^\s(]+", s)]
    words = lambda s: [(w, True) for w in s.split()]

    def fit(ps, z, k, lh, least):
        best = None
        for part in (.34, .38, .42, .46, .5, .54, .58, .62):
            L, R = WD * part - 44, WD * (1 - part)
            rows = [(wrap(names(a), z, L) if a else [], wrap(words(b), k, R if a else WD) if b else []) for a, b in ps]
            if any(_w(l, font, z) > L for a, _ in rows for l in a) or any(_w(l, font, k) > (R if a else WD) for a, b in rows for l in b):
                continue
            hs = [max(len(a) * z * lh, (z - k) * .9 + len(b) * k * lh) for a, b in rows]
            if sum(hs) + (len(hs) - 1) * least * z <= HT and (not best or sum(hs) < best[0]):
                best = (sum(hs), part, rows, hs)
        return best

    def solve():
        for n in range(1, len(pairs) + 1):
            q = -(-len(pairs) // n)
            chunks = [pairs[i:i + q] for i in range(0, len(pairs), q)]
            for lh, least in ((1.1, .2), (1.04, .12), (1.0, .06)):
                for z in range(PRAYER_SIZE, PRAYER_MIN + 1, -1):
                    k = max(PRAYER_MIN, round(z * .77))
                    got = [fit(c, z, k, lh, least) for c in chunks]
                    if all(got):
                        return z, k, lh, got
        return PRAYER_MIN, PRAYER_MIN, 1.0, [(0, .4, [([a] if a else [], [b] if b else []) for a, b in pairs], [PRAYER_MIN] * len(pairs))]
    z, k, lh, got = solve()
    out, num = [], 0
    for total, part, rows, hs in got:
        gap, y, page = min(.5 * z, (HT - total) / max(1, len(hs) - 1)), Y, []
        for (a, b), h in zip(rows, hs):
            num += 1
            if a:
                page.append(dict(role=f"이름 {num}", text="\n".join(a), x=X, y=round(y), w=round(WD * part - 20), h=round(len(a) * z * lh), size=z, lh=lh, who=True))
            if b:
                page.append(dict(role=f"증상 {num}", text="\n".join(b), x=round(X + (WD * part if a else 0)), y=round(y + (z - k) * .9), w=round(WD * (1 - part) + 20 if a else WD),
                                 h=round(len(b) * k * lh), size=k, lh=lh, who=not a))
            y += h + gap
        out.append(page)
    return out


def _prayer_slides(item, font, cs):
    title = (item.get("title") or "").strip() or "기도 명단"
    d = church.full(cs, "list") if cs else None
    area = d["area"] if d else (PAGE_BODY["x"], PAGE_BODY["y"], PAGE_BODY["w"], PAGE_BODY["h"])
    out = []
    for i, page in enumerate(prayer_pages(item.get("text", ""), font, area)):
        head = church.full_box(cs, d, "head", title, font) if d else dict(PAGE_TITLE, text=title, color=INK_DARK, shadow=False)
        texts = [dict(t, font=font, align="left", valign="top", shadow=bool(d), color=(d["name"] if t["who"] else d["sick"]) if d else (INK_DARK if t["who"] else "#1f5f8b")) for t in page]
        out.append({"name": title if not i else f"{title} (이어서)", "bar": "none", "texts": [dict(head, role="제목")] + texts, "keep": True,
                    "bg": {"kind": "church", "style": f"{cs}/{d['file']}"} if d else {"kind": "page", "style": "v3"}})
    return out


# ---------- 2027 전체화면(대기·마침·설교 제목·교회소식·신앙고백) ----------
def fit_box(b, text, font, lines=1, least=50):
    """칸에 맞는 가장 큰 글자: lines줄까지 고르게 나눠 보고, 안 되면 글자를 줄인다(least까지)."""
    raw = [x.strip() for x in text.split("\n") if x.strip()]
    wide = b["w"] * .96
    for z in range(b["size"], least - 1, -2):
        got = raw if len(raw) > 1 else _balance((raw or [""])[0].split() or [""], font, z, wide, lines)
        if got and len(got) <= max(lines, len(raw)) and max(_w(x, font, z) for x in got) <= wide and len(got) * z * b["lh"] <= b["h"] * 1.02:
            return dict(b, text="\n".join(got), size=z)
    return dict(b, text=text, size=least)


NEWS_HEAD = re.compile(r"^\s*(\d{1,2})\s*[.|)]\s*(\S.*)$")


def _full_slides(item, cs, font):
    """대기·마침·전체화면 글을 2027 그림 위에. 이 묶음에 없는 화면이면 None(스튜디오 기본 모양으로)."""
    kind, box = item.get("kind"), lambda d, r, x: church.full_box(cs, d, r, x, font)
    page = lambda name, d, texts, **kw: dict({"name": name, "bar": "none", "texts": texts, "keep": True, "bg": {"kind": "church", "style": f"{cs}/{d['file']}"}}, **kw)
    if kind == "cover":
        outro = item.get("mode") == "outro"
        d = church.full(cs, "bye" if outro else "wait")
        if not d or (item.get("video") or "").strip():
            return None
        texts = []
        if not outro and "name" in d:
            texts.append(fit_box(box(d, "name", (item.get("text") or "").strip() or "예배"), (item.get("text") or "").strip() or "예배", font, least=70))
        if not outro and (item.get("sub") or "").strip():
            texts.append(fit_box(box(d, "date", ""), item["sub"].strip(), font, least=40))
        if not d.get("video"):
            return [page("마침", d, texts, cover=True)]
        return [page("마침" if outro else "대기", d, texts, cover=True, bg=None, still=f"{cs}/{d['file']}", video=f"church/{cs}/{cs}_{d['video']}.mp4")]
    if kind != "page":
        return None
    title, text = (item.get("title") or "").strip(), item.get("text", "")
    chunks = [c.strip("\n") for c in re.split(r"(?m)^\s*-{3,}\s*$", text.strip()) if c.strip()]
    if "소식" in title and church.full(cs, "news"):
        d, out = church.full(cs, "news"), []
        c = church.full(cs, "cover")
        if c and item.get("cover_first") is not False:
            out.append(page("표지", c, [box(c, "main", title.replace("교회 소식", "교회소식"))] + ([box(c, "date", item["sub"].strip())] if (item.get("sub") or "").strip() else []), cover=True))
        for n, chunk in enumerate(chunks, 1):
            head, _, body = chunk.partition("\n")
            m = NEWS_HEAD.match(head)
            num, head = m.groups() if m else (str(n), head)
            b = box(d, "main", "")
            size = int(item.get("page_size") or b["size"])
            for z in range(size, 59, -2):   # 60까지 줄여 한 장에, 안 되면 원래 크기로 다음 장
                parts = page_pages(body, font, z, b)
                if len(parts) == 1:
                    break
            else:
                z = size; parts = page_pages(body, font, z, b)
            for j, x in enumerate(parts):
                out.append(page(f"{num} · {head}" + (" (이어서)" if j else ""), d, [box(d, "num", num), fit_box(box(d, "head", head), head, font, least=60)] + ([dict(b, text=x, size=z)] if x.strip() else []), group="소식"))
        return out
    d = church.full(cs, "scholar") if "장학" in title else None
    if not d and item.get("roster") and church.full(cs, "plain"):   # 장학생이 아닌 명단: 같은 자리, 머리 글자 없는 판
        d = dict(church.full(cs, "plain"), **{k: church.full("y27_12", "scholar")[k] for k in ("head", "main") if church.full("y27_12", "scholar")})
    if d:
        b = box(d, "main", "")
        return [page(f"{title} {i}" if i > 1 else title, d, [fit_box(box(d, "head", title), title, font, least=60), dict(b, text=x)]) for i, x in enumerate(page_pages(text, font, b["size"], b), 1)]
    d = church.full(cs, "creed") if re.search(r"신경|신앙\s*고백", title) else None
    if not d and (item.get("page_center") or not church.full(cs, "list")):
        d = church.full(cs, "plain") or church.full(cs, "creed")
    if d:
        b = box(d, "main", "")
        b["size"] = int(item.get("page_size") or b["size"])
        if not item.get("page_center"):
            b.update(align="left", lh=1.45)
        return [page(f"{title or '전체화면'} {i}", d, ([box(d, "head", title)] if title else []) + [dict(b, text=x)]) for i, x in enumerate(page_pages(text, font, b["size"], b), 1)]
    d = church.full(cs, "list")
    if d:   # 금요: 보라 띠 판
        b = dict(PAGE_BODY, x=d["area"][0], y=d["area"][1], w=d["area"][2], h=d["area"][3], size=int(item.get("page_size") or 72), color="#ffffff", shadow=True, font=font, role="main")
        return [page(f"{title or '전체화면'} {i}", d, [box(d, "head", title), dict(b, text=x)]) for i, x in enumerate(page_pages(text, font, b["size"], b), 1)]
    return None


def _title_full(item, cs, font):
    """설교 제목 전체화면 한 장(하단 제목 바 앞). 「본문 | 설교자」는 두 칸으로 나눈다."""
    d = church.full(cs, "title")
    main = (item.get("text") or "").strip() or (item.get("title") or "").strip()
    if not d or not main or item.get("full") is False:
        return []
    ref, _, who = [x.strip() for x in (item.get("sub") or "").partition("|")]
    if not who and ref and not re.search(r"\d", ref):   # 장절이 없으면 설교자만 적은 것
        ref, who = "", ref
    texts = [fit_box(church.full_box(cs, d, "main", main, font), main, font, d["lines"], least=72)]
    for role, x in (("more", (item.get("subtitle") or "").strip()), ("ref", ref), ("who", who)):
        if x and role in d:
            texts.append(fit_box(church.full_box(cs, d, role, x, font), x, font))
    return [{"name": "설교제목(전체)", "bar": "none", "texts": texts, "keep": True, "bg": {"kind": "church", "style": f"{cs}/{d['file']}"}}]


HYMN_TAG = re.compile(r"(?:새)?찬송가\s*(\d{1,3})\s*장?\s*(.*)")


def tag_text(t):
    """찬양 꼬리표: 「찬송가 286」 → 「새찬송가 286장」, 괄호 뒤는 뺌(자막 도구 11/20 규칙)."""
    t = (t or "").strip().lstrip("-").strip()
    m = HYMN_TAG.fullmatch(t)
    if m:
        return f"새찬송가 {m.group(1)}장" + (f" {m.group(2)}" if m.group(2) else "")
    return re.sub(r"\s*\([^)]*\)\s*$", "", t) or t


def _music_slide(item):
    """바가 내려간 빈 장에서 반주(MR)를 한 번 튼다. 음원이 아직 없으면 자리만."""
    return {"name": "음원 (한 번 재생)" if item.get("audio") else "빈 장 (음원 받으면 넣기)", "bar": "none", "texts": [], "blank": True, "audio_here": True, "cover": True}


def _church_slides(item, settings, cs, font):
    """우리 교회 구성(12/7): 지금 주일 1·2부·3부 바 그림과 글자 자리 그대로. cover·page·picture는 None(일반 방식)."""
    kind = item.get("kind", "lyrics")
    alt = item.get("bar_alt") or None
    BX, val = church.Bars(cs), church.bar_value
    theme = church.theme_of(cs, settings, item)
    slides = []

    def S(name, key, texts, **kw):
        for t in texts:  # 꼬리표 글이 칸보다 길면: 테마는 넓은 꼬리표, 그래도 길면 글자를 줄임(34pt까지)
            if t.get("role") != "tag":
                continue
            if theme != "original" and BX[key].get("tag_wide"):
                t["w"] = BX[key]["tag_wide"]
            while t["size"] > 34 and _w(t["text"], font, t["size"]) > t["w"] * 0.96:
                t["size"] -= 2
        for t in texts:  # 한 줄 글(순서·이름·제목)이 칸보다 조금 넓으면 ProPresenter가 두 줄로 쪼갬 → 칸에 맞게 줄임(12/22 「예배의 기원」)
            if t.get("role") not in ("tag", "가사") and "\n" not in t["text"] and key.startswith(("pulpit", "order", "band", "title")):
                over = _w(t["text"], font, t["size"]) / (t["w"] * 0.94)
                if over > 1:
                    t["size"] = max(int(t["size"] / over), 40)
        slides.append(dict({"name": name, "bar": val(cs, key, theme), "texts": texts, "church": True}, **kw))

    def verses(ref, body, key, group=None):
        bd = BX[key]
        m = bd["main"]
        if "num" not in bd:   # 하단 말씀 바(1·2부): 장절 칸 = 본문 범위, 절 번호는 글 앞에, 구절 끝에서 넘김
            for num, words in verses_of(body):
                num = (num or "").rpartition(":")[2]
                for t, z in verse_pages(num, words, font, m["size"], m["w"] * 0.96, bd.get("lines", 2), small=66):
                    texts = [dict(church.box(cs, key, "main", t, font), size=z)]
                    if ref and "tag" in bd:
                        texts.append(church.box(cs, key, "tag", ref, font))
                    S(f"{ref}" + (f" ({num})" if num else ""), key, texts, max_lines=bd.get("lines", 2), **({"group": group} if group else {}))
            return
        for tg, no, words in with_chapter(ref, verses_of(body)):   # 전체화면 말씀(3부): 한 절은 되도록 한 장
            for n, (t, lh) in enumerate(full_verse(words, font, m["size"], m["w"] * 0.96, m["h"], m["lh"])):
                texts = [dict(church.box(cs, key, "main", t, font), lh=round(lh, 3))]
                if tg and "tag" in bd:
                    texts.append(church.box(cs, key, "tag", ref or tg, font))   # 장절 칸 = 본문 범위(지금 3부와 같게)
                if no and n == 0:
                    texts.append(church.box(cs, key, "num", no, font))
                S(tg or "본문", key, texts, max_lines=int(m["h"] // (m["size"] * 1.15)), **({"group": group} if group else {}))

    if kind == "lyrics":
        key = church.pick(cs, "lyrics", settings, alt)
        tag = tag_text(item.get("title"))
        m = BX[key]["main"]
        text = hymn_text(item.get("text", ""), item.get("verse_numbers"), item.get("amen"))
        lim = m["w"] * 0.98
        pages = lyric_pages(text, font, m["size"], lim * 1.13)   # 조금 넘치는 줄은 나누지 않고 글자를 살짝 줄임(기존 도구와 같게)
        if item.get("title_first") and (item.get("title") or "").strip():
            pages = [("제목", "\n".join(_fit_lines(item["title"].strip(), font, m["size"], m["w"] * 0.98)[:2]))] + pages
        for name, t in pages:
            over = max((_w(x, font, m["size"]) for x in t.split("\n")), default=0) / lim
            if church.is27(cs) and key == "lyric_v7" and tag and _w(tag, font, 50) > BX[key]["tag"]["w"] * .96 and church.has(cs, "lyric_wide"):
                key = "lyric_wide"   # 긴 곡 제목은 줄이지 않고 넓은 꼬리표
            texts = [dict(church.box(cs, key, "main", t, font), role="가사")]
            if over > 1:
                texts[0]["size"] = int(m["size"] / over)
            if tag and "tag" in BX[key]:
                texts.append(church.box(cs, key, "tag", tag, font))
            S(name, key, texts)
    elif kind == "bible":
        verses(item.get("ref", "") or item.get("title", ""), item.get("text", ""), church.pick(cs, "bible", settings, alt))
    elif kind == "sermon":
        nkey = church.pick(cs, "note", settings, alt)
        bkey = church.pick(cs, "bible", settings)
        m = BX[nkey]["main"]
        label = (item.get("title") or "").strip() or "말씀"
        names = {"point": "대지", "question": "질문", "text": "강조"}

        def note(name, group, t):
            texts = [church.box(cs, nkey, "main", t, font)]
            if "tag" in BX[nkey]:
                texts.append(church.box(cs, nkey, "tag", label, font))
            S(name, nkey, texts, group=group)
        for kind_, tag, body in sermon_blocks(item.get("text", "")):
            if kind_ == "tagged":
                verses(tag, body, "bible" if church.has(cs, "bible") else bkey, tag)
            elif kind_ == "verse":
                verses(tag, body, bkey, "본문")
            elif kind_ == "point":
                ls = fill_lines(body, font, m["size"], m["w"] * 0.96)
                for i in range(0, len(ls), 2):
                    note(f"대지 {tag}", "대지", "\n".join(ls[i:i + 2]))
            else:
                raw = [x.strip() for x in body.splitlines() if x.strip()]
                if len(raw) <= 3 and all(_w(x, font, m["size"]) <= m["w"] * 0.96 for x in raw):   # 세 줄까지는 적은 그대로 한 장
                    note(names[kind_], names[kind_], "\n".join(raw)); slides[-1]["max_lines"] = 3
                    continue
                for _, t in lyric_pages(body, font, m["size"], m["w"] * 0.96):
                    note(names[kind_], names[kind_], t)
    elif kind == "title":
        key = church.pick(cs, "title", settings, alt)
        slides += _title_full(item, cs, font)
        sub = item.get("sub", "").strip()
        texts = [church.box(cs, key, "main", item.get("text", "").strip() or item.get("title", ""), font)]
        if sub:
            texts.append(church.box(cs, key, "sub", sub, font))
        S("설교제목(하단)" if slides else "제목", key, texts)
    elif kind == "label":
        lab, name = item.get("label", "").strip(), item.get("text", "").strip()
        if lab and name:
            key = church.pick(cs, "label_name", settings, alt if alt in church.SLOTS["label_name"][1] else None)
            nb = BX[key]["name_"]
            if BX[key].get("long") and _w(name, font, nb["size"]) > nb["w"] * 0.96 and church.has(cs, BX[key]["long"]):
                key = BX[key]["long"]
            texts = [church.box(cs, key, "label", lab, font), church.box(cs, key, "name_", name, font)]
        else:
            key = church.pick(cs, "label", settings, alt if alt in church.SLOTS["label"][1] else None)
            texts = [church.box(cs, key, "label", lab or name, font)]
        S(lab or name or "순서", key, texts)
        if item.get("audio") and item.get("audio_at") == "next":
            S((lab or "순서") + " 소리", key, [dict(t) for t in texts], audio_here=True)
        elif item.get("audio_at") == "blank":
            slides.append(_music_slide(item))
    else:
        return None
    return slides


def _bar_for(layout, bar):
    if layout == "left":
        return "shade_left" if bar != "none" else "none"
    if layout in ("right", "middle"):  # 바 없이 글자만(그림자·테두리)
        return "none"
    return bar


def _paint(s, font):
    page = (s.get("bg") or {}).get("kind") == "page"
    for t in s["texts"]:
        t.setdefault("font", font)
        if page:
            t["color"], t["shadow"] = INK_DARK, False
            continue
        dark = s["bar"] in bars.DARK_TEXT and t.get("role") != "tag"
        t["color"] = "#1d1d1f" if dark else WHITE
        t["shadow"] = s["bar"] in bars.SHADOW_TEXT


def _main(s):
    return next((t for t in s["texts"] if t.get("role") in ("가사", "main")), None)


def _apply_tweaks(item, slides, settings):
    """검토 화면에서 장마다 고친 것(item.tweaks)을 입힌다. 열쇠 = 자동으로 나온 글 + 같은 글이 몇 번째인지.
    가사를 고쳐 다시 나뉘어도 같은 글의 장에는 고친 것이 그대로 남는다."""
    tw = item.get("tweaks_full" if settings.get("screen") == "full" else "tweaks") or {}   # 화면 용도마다 따로
    kind = item.get("kind", "lyrics")
    font = settings.get("font") or fonts.DEFAULT_FONT
    seen, out = {}, []
    for s in slides:
        m = _main(s)
        orig = m["text"] if m else s["name"]
        seen[orig] = seen.get(orig, 0) + 1
        key = f"{orig}#{seen[orig]}"
        t = tw.get(key) or {}
        s["key"], s["orig"], s["edited"] = key, orig, bool(t)
        if t.get("layout") and m and (kind, t["layout"]) in BOXES and not s.get("church") and not s.get("screen"):
            b = BOXES[(kind, t["layout"])]
            for k in ("x", "y", "w", "h", "size", "align", "lh"):
                m[k] = b[k]
            s["bar"] = _bar_for(t["layout"], item.get("bar") or settings.get("bar_style") or "glass")
            if church.is_church(s["bar"]):
                s["bar"] = "glass"
            for x in s["texts"]:
                if x.get("role") == "tag":
                    x["x"] = b["x"] if t["layout"] == "left" else TAG["x"]
            s["tag"] = s.get("tag", False) and s["bar"] not in bars.SHADOW_TEXT
            _paint(s, font)
        if t.get("size") and m:
            m["size"] = max(20, min(200, int(t["size"])))
        if t.get("hide"):
            s["hidden"] = True
        parts = t["text"].split("\n\n") if (m and isinstance(t.get("text"), str)) else None
        if parts is None:
            s["part"] = 0
            out.append(s)
            continue
        for j, ptxt in enumerate(parts):
            c = {**s, "texts": [dict(x) for x in s["texts"]], "part": j, "parts": len(parts)}
            _main(c)["text"] = ptxt.strip("\n")
            out.append(c)
    return out


def _latin(text):
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) > len(letters) * 0.6


def check(item, slides):
    """눈에 띄는 문제를 장마다 적는다: 3줄 넘음 · 상자 폭 넘음 · 50pt 미만(영어 45pt) · 성경 마지막 절 마침표 · 빈 장."""
    kind = item.get("kind")
    shown = [s for s in slides if not s.get("hidden")]
    for s in slides:
        warns = []
        m = _main(s)
        if m:
            lines = m["text"].split("\n")
            most = s.get("max_lines", 2)
            if kind in ("lyrics", "bible", "sermon") and len(lines) > most:
                warns.append(f"{len(lines)}줄이에요 (한 장 {'두' if most == 2 else most}줄)")
            if any(_w(l, m.get("font"), m["size"]) > m["w"] * 1.02 for l in lines):
                warns.append("글자가 상자 폭을 넘어요")
            elif len(lines) * m["size"] * m.get("lh", 1.2) > m["h"] * 1.25:
                warns.append("글자가 상자 높이를 넘어요")
            if not m["text"].strip() and not s.get("cover"):
                warns.append("빈 장이에요")
        # 12/7 한 교회 기준: 50pt 이상(영어가 대부분인 글은 45pt 이상)
        small = [t for t in s["texts"] if t.get("text", "").strip() and t.get("size", 99) < (45 if _latin(t["text"]) else 50)]
        if small:
            t0 = min(small, key=lambda t: t["size"])
            warns.append(f"글자가 작아요 ({t0['size']}pt, {'영어 45' if _latin(t0['text']) else '50'}pt 이상 권장)")
        s["warns"] = warns
    if kind == "bible" and shown:
        m = next((t for t in reversed(shown[-1]["texts"]) if re.fullmatch(r"main\d*", t.get("role") or "")), None)
        if m and m["text"].strip() and not re.search(r"[.?!」』”’\"']$", m["text"].strip()):
            shown[-1]["warns"].append("마지막 절에 마침표가 없어요")
    return slides


def slides_for(item, settings, review=False):
    """한 항목의 슬라이드 목록. review=True면 뺀 장(hidden)도 함께, 점검 결과(warns)를 붙여 돌려준다."""
    slides = check(item, _apply_tweaks(item, _raw_slides(item, settings), settings))
    return slides if review else [s for s in slides if not s.get("hidden")]
