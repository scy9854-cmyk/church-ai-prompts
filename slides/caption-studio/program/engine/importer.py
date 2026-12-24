"""자료 넣기 — 주보·악보·설교 원고·메모를 한꺼번에 넣으면 AI가 예배 순서 전체 초안을 만든다
(맥미니에서 금요기도회를 만들던 방식: 악보 그림 + 원고 + 「결단찬양은 ○○」 같은 한 줄 메모).
AI 결과는 초안이고, 화면에서 확인한 뒤 순서에 넣는다. 가사는 악보에 적힌 것만 옮겨 적게 하고(기억으로 채우지 않음),
성경 본문은 AI가 만들지 않고 장절만 받는다(교회가 허락받은 본문을 붙여넣음)."""
import io
import os
import re
import zipfile

from . import ai, sources

SYSTEM = """너는 교회 방송실에서 예배 자막을 준비하는 사람을 돕는다. 사용자가 이번 예배 자료를 한꺼번에 넣었다.
자료는 주보, 찬양 악보(콘티), 설교 원고, 사용자 메모가 섞여 있을 수 있고, 일부만 있을 수도 있다. 이것으로 자막을 낼 예배 순서 하나를 만든다.

[순서 items 만들기]
- 주보가 있으면 주보의 순서를 차례대로 따른다(예배가 여럿이면 메모가 가리키는 예배, 없으면 첫 예배). 주보가 없으면 메모와 악보 차례로 순서를 짠다.
- kind 고르기:
  · lyrics: 찬송·찬양·성가대·특송·결단찬양처럼 가사가 나가는 순서. title에 곡 이름(찬송가면 「새찬송가 429장 세상 모든 풍파 너를 흔들어」꼴). 악보에 있는 곡이면 song에 그 곡의 songs.title을 똑같이 적는다.
  · bible: 성경봉독·교독·설교 중 성경구절. ref에 「마가복음 3:20-35」꼴 장절(약자 「막3:20」은 풀어서).
    text: 넣은 자료(원고·주보)에 그 구절 본문이 적혀 있을 때만 그 글을 글자 그대로 옮기고, 절이 여럿이면 각 절 앞에 절 번호(「34 둘러 앉은…」). 자료에 없는 본문은 절대 쓰지 말고 빈 문자열.
  · title: 설교. title에 설교 제목, ref에 본문, person에 설교자(직분 포함).
  · label: 이름이 나가는 순서(대표기도, 봉헌기도, 특송 팀, 광고 등). label에 순서 이름, person에 이름. 담당자가 없는 순서(묵도·축도 등)는 person 빈 문자열.
- 특송·성가대는 label(팀 이름) 하나 + lyrics(곡) 하나.
- 설교 원고가 있으면 설교(title) 바로 뒤에 원고에 나오는 성경 구절을 원고에 나오는 차례대로 bible 항목으로 넣고 label은 「설교 중 성경구절」. 원고의 소제목·설명 글은 넣지 않는다.
- 악보에 있는 곡은 모두 순서 어딘가에 들어가야 한다. 콘티 곡이 주보에는 「찬양」 한 줄이면 그 자리에 곡마다 따로 넣는다.

[악보 songs 옮겨 적기]
- 악보에 인쇄되거나 손으로 적힌 가사만 쓴다. 기억으로 채우거나 고쳐 쓰지 않는다. 흐리거나 확실하지 않은 줄은 가장 그럴듯하게 읽어 쓰고 그 줄을 uncertain에 넣는다.
- 곡 나누기: 악보 한 장에 두 곡이 이어 적혀 있거나 「→ 잇기」「다음 곡 제목」 표시로 다음 곡이 이어지면 곡마다 따로 songs에 넣는다(뒷곡 continues=true). 한 곡의 sections·order에는 그 곡의 단락만 쓰고 다른 곡 단락을 섞지 않는다. 한 곡이 여러 장이면 합친다.
- 진행 표시 찾기: 악보 여백·제목 옆에 손글씨나 인쇄로 적힌 진행(예: 전주-A1×2-B-A2-B×2-C×4)을 꼭 찾아 order에 그대로 펼친다(×2는 두 번).
- 단락 sections: 악보의 A·B·C, V1, Verse·Chorus·Bridge, 후렴 표시 이름 그대로, 없으면 A, B, C….
- 찬송가처럼 1·2·3절이 겹쳐 있으면 절마다 따로(「1절」「2절」…), 후렴은 「후렴」 하나.
- lines: 화면 한 줄이 되는 구절(12~22자쯤, 뜻이 끊기는 자리). 두 줄이 한 화면. 띄어쓰기만 맞춤법대로, 낱말은 그대로.
- order: 실제 부르는 순서의 단락 이름. 악보에 적힌 진행(Intro-A-B-C-A-B-B-C, ×2, 반복 기호, D.S., Coda, 1st/2nd ending)을 따른다. 전주·간주·후주는 빼고, 진행 표시가 없으면 찬송가는 1절·후렴·2절·후렴…, 그 밖은 인쇄 순서대로.
- order_text: 악보에 적힌 진행 표시 그대로(없으면 빈 문자열). continues: 앞 곡에서 이어 부르는 표시(→, 이어서)가 있으면 true.

[레퍼런스 영상]
- 레퍼런스 영상(유튜브 제목·설명·챕터·자막, 또는 영상 장면 그림)이 있으면 그 예배의 흐름(순서, 부른 곡, 성경, 설교 제목, 기도·특송 같은 순서)을 읽어 순서를 짠다. 주보가 함께 있으면 주보가 앞선다.
- 영상 자막(자동 자막)에서 들리는 노랫말은 정확하지 않으니 가사로 옮기지 말고 곡 이름만 알아낸다(가사는 악보·자료로 채움). 곡 이름을 모르겠으면 「찬양 (영상 12:30쯤)」처럼 시간을 붙인다.
- 영상에서 읽은 순서라는 점과 확실하지 않은 곳은 checks에 적는다.

[메모]
- 사용자 메모(진행, 곡 이름, 예배 이름, 빠진 순서 등)는 다른 자료보다 앞선다.
- 메모에 「대표기도 홍길동 장로」「특송 ○○구역 · 429장」처럼 담당자·곡이 있으면 그 순서에 채우고, 주보에 없는 순서면 흐름에 맞는 자리에 넣는다.
- 레퍼런스 영상·주보에 담당자 이름이 없어도 대표기도·성경봉독·성가대·특송·봉헌 같은 순서는 label로 넣어 둔다(person 빈 문자열) — 사람이 나중에 이름을 채운다. 예: 「시선은 악보대로」, 「429장 1절·2절·후렴·간주·3절」, 「결단찬양은 ○○」.

[그 밖]
- service_title: 예배 이름(메모·주보에서), date: YYYY-MM-DD(모르면 빈 문자열).
- checks: 사람이 확인해야 할 점을 짧게(읽기 어려웠던 곳, 주보와 악보가 다른 곳, 가사가 필요한데 악보가 없는 곡 등)."""

SCHEMA = {
    "type": "object",
    "properties": {
        "service_title": {"type": "string"},
        "date": {"type": "string"},
        "items": {"type": "array", "items": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["lyrics", "bible", "title", "label"]},
            "label": {"type": "string"}, "title": {"type": "string"}, "ref": {"type": "string"},
            "person": {"type": "string"}, "song": {"type": "string"}, "text": {"type": "string"}},
            "required": ["kind"]}},
        "songs": {"type": "array", "items": {"type": "object", "properties": {
            "title": {"type": "string"},
            "sections": {"type": "array", "items": {"type": "object", "properties": {
                "name": {"type": "string"}, "lines": {"type": "array", "items": {"type": "string"}}},
                "required": ["name", "lines"]}},
            "order": {"type": "array", "items": {"type": "string"}},
            "order_text": {"type": "string"},
            "continues": {"type": "boolean"},
            "uncertain": {"type": "array", "items": {"type": "string"}}},
            "required": ["title", "sections", "order"]}},
        "checks": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["items", "songs"],
}

MEDIA_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".pdf"}
TEXT_EXT = {".hwpx", ".docx", ".txt", ".md"}
ACCEPT = MEDIA_EXT | TEXT_EXT | sources.VIDEO_EXT


def doc_text(name, data):
    """hwpx·docx·txt → 글(이 컴퓨터에서 바로 읽음)."""
    ext = os.path.splitext(name)[1].lower()
    if ext in (".txt", ".md"):
        for enc in ("utf-8", "cp949"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                pass
        return data.decode("utf-8", "ignore")
    z = zipfile.ZipFile(io.BytesIO(data))
    if ext == ".docx":
        parts = ["word/document.xml"]
        tag_p, tag_t = "w:p", "w:t"
    else:
        parts = sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n))
        tag_p, tag_t = "hp:p", "hp:t"
    out = []
    for n in parts:
        xml = z.read(n).decode("utf-8", "ignore")
        for para in re.findall(rf"<{tag_p}[ >].*?</{tag_p}>", xml, re.S):
            t = "".join(re.findall(rf"<{tag_t}(?: [^>]*)?>(.*?)</{tag_t}>", para, re.S))
            t = re.sub(r"<[^>]+>", "", t)
            t = t.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").strip()
            if t:
                out.append(t)
    return "\n".join(out)


def _norm(t):
    return re.sub(r"[\s\W_]+", "", t or "").lower()


def _find_song(songs, name):
    n = _norm(name)
    if not n:
        return None
    for s in songs:
        m = _norm(s.get("title"))
        if m and (m == n or m in n or n in m):
            return s
    num = re.search(r"(\d{1,3})\s*장", name or "")
    if num:
        for s in songs:
            if re.search(rf"(^|\D){num.group(1)}\s*장", s.get("title", "")):
                return s
    return None


def song_text(song, order=None):
    """단락·진행 → 자막 도구 가사 글(빈 줄로 단락, 첫 줄 [이름]). 찬송가 절은 첫 줄에 「1.」을 붙인다."""
    secs = {s["name"]: [l.strip() for l in s.get("lines", []) if l.strip()] for s in song.get("sections", [])}
    order = order if order is not None else (song.get("order") or list(secs))
    out = []
    for name in order:
        lines = list(secs.get(name) or [])
        if not lines:
            continue
        m = re.fullmatch(r"(\d+)\s*절", name)
        if m and not re.match(r"\d+\.\s", lines[0]):
            lines[0] = f"{m.group(1)}. {lines[0]}"
        # 두 줄씩 한 화면 — 단락 안에서도 두 줄마다 빈 줄로 끊어 줄 나누기가 섞이지 않게
        for i in range(0, len(lines), 2):
            out.append((f"[{name}]\n" if i == 0 else "") + "\n".join(lines[i:i + 2]))
    return "\n\n".join(out)




def build(files, note="", link="", provider="claude"):
    """[(파일 이름, 내용)] + 메모 + 레퍼런스 영상 링크 → {title, date, items, checks}. items는 자막 스튜디오 항목 꼴."""
    content = []
    if link.strip():
        text, frames = sources.youtube(link.strip())
        content.append({"type": "text", "text": text})
        for ts, img in frames:
            content.append({"type": "text", "text": f"(영상 장면 {ts})"})
            content.append({"type": "image", "name": f"frame_{ts}.jpg", "data": img})
    for name, data in files:
        ext = os.path.splitext(name)[1].lower()
        if ext in TEXT_EXT:
            content.append({"type": "text", "text": f"[파일: {name}]\n{doc_text(name, data)[:60000]}"})
        elif ext in sources.VIDEO_EXT:
            content.append({"type": "text", "text": f"[레퍼런스 영상 파일: {name}] 아래 그림은 영상에서 고르게 뽑은 장면이에요."})
            for ts, img in sources.video_frames(name, data):
                content.append({"type": "text", "text": f"(장면 {ts})"})
                content.append({"type": "image", "name": f"frame_{ts}.jpg", "data": img})
        else:
            content.append({"type": "text", "text": f"[파일: {name}]"})
            content.append({"type": "pdf" if ext == ".pdf" else "image", "name": name, "data": data})
    ask = "이 자료로 이번 예배 자막 순서를 만들어 주세요."
    if note and note.strip():
        ask += f"\n\n사용자 메모:\n{note.strip()}"
    content.append({"type": "text", "text": ask})
    d = ai.run(SYSTEM, SCHEMA, content, provider)

    songs = d.get("songs", [])
    for s in songs:
        names = [x["name"] for x in s.get("sections", [])]
        s["order"] = [o for o in s.get("order", []) if o in names] or names
    used, items = set(), []
    for it in d.get("items", []):
        g = lambda k: (it.get(k) or "").strip()
        k = it.get("kind")
        if k == "lyrics":
            s = _find_song(songs, g("song")) or _find_song(songs, g("title"))
            row = {"kind": "lyrics", "title": g("title") or (s or {}).get("title", "") or g("label"), "text": ""}
            if s:
                used.add(id(s))
                row.update(text=song_text(s), ai={"sections": s["sections"], "order": s["order"],
                           "order_text": s.get("order_text", ""), "uncertain": s.get("uncertain", []),
                           "continues": bool(s.get("continues"))})
            items.append(row)
        elif k == "bible":
            items.append({"kind": "bible", "ref": g("ref") or g("title"), "text": g("text"), "note": g("label")})
        elif k == "title":
            items.append({"kind": "title", "text": g("title"), "sub": " · ".join(x for x in (g("ref"), g("person")) if x)})
        else:
            items.append({"kind": "label", "label": g("label") or g("title"), "text": g("person")})
    for s in songs:  # 순서에 안 들어간 악보 곡은 마지막 찬양 뒤에
        if id(s) not in used:
            at = max([i for i, x in enumerate(items) if x["kind"] == "lyrics"], default=len(items) - 1) + 1
            items.insert(at, {"kind": "lyrics", "title": s.get("title", ""), "text": song_text(s),
                              "ai": {"sections": s["sections"], "order": s["order"], "order_text": s.get("order_text", ""),
                                     "uncertain": s.get("uncertain", []), "continues": bool(s.get("continues"))}})
    return {"title": (d.get("service_title") or "").strip(), "date": (d.get("date") or "").strip(),
            "items": items, "checks": d.get("checks", [])}
