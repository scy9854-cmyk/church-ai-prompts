"""슬라이드 → ProPresenter 7(21.x) .pro 파일과 재생목록.

글상자·그림 요소는 ProPresenter에서 저장한 견본(vendor/propresenter/base)을 복사해 고친다.
그림 경로는 ProPresenter 폴더 기준 상대 경로와, 대상 PC의 절대 경로를 함께 적는다.
12/7: 슬라이드가 가리키는 경로는 ProPresenter가 직접 저장할 때처럼 `Media/Assets/<UUID><파일 이름>` 한 폴더(flat_rel).
하위 폴더(Media/Assets/CaptionStudio/…)나 테마 Assets를 가리키면 방송 PC 썸네일에 그림이 안 나온다(한 교회 11/21·12/6 확인, 송출은 됨).
만든 그림의 원본 보관 자리는 그대로 Media/Assets/CaptionStudio이고, 내보낼 때 place_flat()이 한 폴더 이름으로 복사한다.
"""
import copy
import os
import re
import sys
import unicodedata
import uuid
import zipfile

_PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor", "propresenter")
sys.path.insert(0, os.path.join(_PKG, "proto"))
import action_pb2  # noqa: E402
import presentation_pb2  # noqa: E402
import propresenter_pb2  # noqa: E402
import template_pb2  # noqa: E402

from . import fonts  # noqa: E402


def _load(name):
    d = template_pb2.Template.Document()
    with open(os.path.join(_PKG, "base", name), "rb") as f:
        d.ParseFromString(f.read())
    return d


_TEXT_SRC = _load("text_style.Theme")
_IMG_SRC = _load("image_fill.Theme")
TEXT_EL = _TEXT_SRC.slides[0].base_slide.elements[0]
IMG_EL = next(e for s in _IMG_SRC.slides for e in s.base_slide.elements if e.element.fill.HasField("media"))
APP_INFO = _TEXT_SRC.application_info
MEDIA_DIR = "Media/Assets/CaptionStudio"
GROUP_COLORS = {"lyrics": (0.29, 0.12, 0.82), "bible": (0.13, 0.55, 0.35), "title": (0.85, 0.45, 0.1),
                "label": (0.35, 0.4, 0.5), "sermon": (0.75, 0.3, 0.2), "picture": (0.2, 0.45, 0.55)}
SERMON_COLORS = {"본문": (0.13, 0.55, 0.35), "대지": (0.85, 0.45, 0.1), "질문": (0.1, 0.5, 0.85), "강조": (0.55, 0.25, 0.7)}
SHADOW = dict(angle=315, offset=3, radius=12, opacity=1.0)
FLAT_NS = uuid.UUID("6f1c2a52-6b2e-4a43-9a51-0d1f3f2b1121")
BAR_IN_THUMB = 1.1  # 자막바 펼침 영상(1.2초)의 썸네일은 끝 장면 — 첫 장 썸네일이 빈칸이 되지 않게(11/21)


def flat_rel(rel):
    """Media/Assets/CaptionStudio/자막바/x.png → Media/Assets/<UUID>x.png (같은 원본은 늘 같은 이름)."""
    rel = unicodedata.normalize("NFC", rel)
    return f"Media/Assets/{str(uuid.uuid5(FLAT_NS, rel)).upper()}{os.path.basename(rel)}"


def place_flat(root, media_dir, used):
    """내보낼 때: media_dir 안의 쓴 파일(MEDIA_DIR 기준 이름)을 root/Media/Assets/<UUID>이름 으로 복사. 같은 크기면 그대로."""
    import shutil
    for u in set(used):
        src = os.path.join(media_dir, u)
        dst = os.path.join(root, *flat_rel(f"{MEDIA_DIR}/{u}").split("/"))
        if os.path.exists(src) and not (os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src)):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)


def media_refs(p):
    """프레젠테이션이 가리키는 미디어 상대 경로 모두(보낸 뒤 점검용)."""
    out = []
    for c in p.cues:
        for a in c.actions:
            if a.HasField("slide"):
                for e in a.slide.presentation.base_slide.elements:
                    if e.element.fill.HasField("media") and e.element.fill.media.url.local.path:
                        out.append(e.element.fill.media.url.local.path)
            if a.HasField("media") and a.media.element.url.local.path:
                out.append(a.media.element.url.local.path)
    return out


def _uid():
    return str(uuid.uuid4())


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _rtf(text, size, rgb, align, font, bold, stroke=0):
    def esc(ch):
        o = ord(ch)
        if ch == "\n":
            return "\\par\n"
        if ch in "\\{}":
            return "\\" + ch
        return ch if o < 128 else f"\\u{o - 65536 if o > 32767 else o}?"
    r, g, b = rgb
    st = f"\\outl0\\strokewidth{-round(stroke * 20)} \\strokec2 " if stroke else ""
    return ("{\\rtf1\\ansi\\ansicpg1252{\\fonttbl\\f0\\fnil " + font + ";}"
            f"{{\\colortbl;\\red{r}\\green{g}\\blue{b};\\red0\\green0\\blue0;}}"
            f"{{\\*\\expandedcolortbl;\\csgenericrgb\\c{r*100000//255}\\c{g*100000//255}\\c{b*100000//255}\\c100000;\\csgenericrgb\\c0\\c0\\c0\\c75000;}}"
            f"\\uc1\\pard\\li0\\fi0\\ri0\\{ {'center': 'qc', 'right': 'qr'}.get(align, 'ql')}\\sb0\\sa0\\f0\\{'b' if bold else 'b0'}\\i0\\fs{int(size*2)}\\cf1 {st}"
            + "".join(esc(c) for c in text) + "}")


def text_el(t):
    key = t.get("font") or fonts.DEFAULT_FONT
    name, family, face, bold = fonts.FONTS.get(key, fonts.FONTS[fonts.DEFAULT_FONT])[:4]
    e = copy.deepcopy(TEXT_EL)
    el = e.element
    el.uuid.string = _uid()
    el.name = t.get("el") or t.get("role", "글")
    el.bounds.origin.x, el.bounds.origin.y = t["x"], t["y"]
    el.bounds.size.width, el.bounds.size.height = t["w"], t["h"]
    el.ClearField("shadow")
    el.ClearField("text_line_mask")
    rgb = _hex(t.get("color", "#ffffff"))
    a = el.text.attributes
    a.font.size = t["size"]
    a.font.name, a.font.family, a.font.face, a.font.bold = name, family, face, bold
    a.text_solid_fill.red, a.text_solid_fill.green, a.text_solid_fill.blue = [c / 255 for c in rgb]
    a.text_solid_fill.alpha = 1
    a.paragraph_style.alignment = {"center": 2, "right": 1}.get(t.get("align"), 0)
    a.paragraph_style.line_height_multiple = t.get("lh", 1.2)
    a.stroke_width = 0
    if t.get("valign") == "top":  # 전체화면 글: 위에서부터
        el.text.vertical_alignment = 0
    el.text.shadow.enable = False
    stroke = 0
    if t.get("shadow"):  # 바 없이 카메라 위: 그림자 + 얇은 테두리
        sh = el.text.shadow
        sh.enable = True
        for k, v in SHADOW.items():
            setattr(sh, k, v)
        sh.color.red = sh.color.green = sh.color.blue = 0
        sh.color.alpha = 1
        stroke = 3.5
        a.stroke_width = -stroke
        a.stroke_color.red = a.stroke_color.green = a.stroke_color.blue = 0
        a.stroke_color.alpha = 0.75
    el.text.rtf_data = _rtf(t["text"], t["size"], rgb, t.get("align"), name, bold, stroke).encode("utf-8")
    e.ClearField("text_scroller")
    return e


def _abs(target_root, rel):
    if not target_root:
        return None, None
    if ":" in target_root[:3] or "\\" in target_root:  # 윈도우 경로
        return target_root.rstrip("\\") + "\\" + rel.replace("/", "\\"), "win"
    return "file://" + os.path.join(target_root, rel).replace(" ", "%20"), "mac"


def _media_url(m_urls, rel, target_root, bundle):
    absolute, plat = (os.path.basename(rel), "mac") if bundle else _abs(target_root, rel)
    for u in m_urls:
        if absolute:
            u.absolute_string = absolute
            u.platform = u.PLATFORM_WIN32 if plat == "win" else u.PLATFORM_MACOS
        u.local.root = u.local.ROOT_CURRENT_RESOURCE if bundle else u.local.ROOT_SHOW
        u.local.path = os.path.basename(rel) if bundle else rel


def image_el(rel, target_root, bundle=False, box=None, natural=(1920, 1080), name="자막바"):
    """bundle=True: .probundle 안의 그림(파일 이름만, ROOT_CURRENT_RESOURCE) — 어느 PC에서 열어도 경로가 맞는다.
    box: (x, y, w, h) — 없으면 화면 전체. natural: 그림 원래 크기."""
    rel = unicodedata.normalize("NFC", rel)  # 윈도우는 자모 분리 이름을 못 찾음
    e = copy.deepcopy(IMG_EL)
    el = e.element
    el.uuid.string = _uid()
    el.name = name
    x, y, w, h = box or (0, 0, 1920, 1080)
    el.bounds.origin.x, el.bounds.origin.y = x, y
    el.bounds.size.width, el.bounds.size.height = w, h
    el.ClearField("text")
    el.ClearField("shadow")
    el.stroke.enable = False
    m = el.fill.media
    m.uuid.string = _uid()
    m.metadata.format = os.path.splitext(rel)[1].lstrip(".").lower() or "png"
    _media_url((m.url, m.image.file.local_url), rel, target_root, bundle)
    d = m.image.drawing
    d.natural_size.width, d.natural_size.height = natural
    d.custom_image_bounds.size.width, d.custom_image_bounds.size.height = natural
    el.fill.enable = True
    return e


def _tr(t, cut=True, dur=0.0):
    t.duration = dur
    e = t.effect
    e.uuid.string = _uid()
    e.enabled = True
    e.name, e.render_id, e.category = (("Cut", "AB29D07B-E9E2-4E0A-93BD-AD3EA58120FA", "None") if cut
                                       else ("Dissolve", "EC52A828-AD85-4602-B70C-1DEE7C904DB6", "Dissolves"))


def video_action(rel, target_root, bundle=False, name="배경 영상", loop=True, thumb=None, sound=False, size=None):
    """배경 레이어 영상. loop=False: 한 번 재생하고 끝 장면 유지(자막바 펼침·접힘)."""
    rel = unicodedata.normalize("NFC", rel)
    a = action_pb2.Action()
    a.uuid.string, a.name, a.isEnabled = _uid(), name, True
    a.type = action_pb2.Action.ACTION_TYPE_MEDIA
    m = a.media.element
    m.uuid.string = _uid()
    m.metadata.format = os.path.splitext(rel)[1].lstrip(".").lower()
    _media_url((m.url, m.video.file.local_url), rel, target_root, bundle)
    d = m.video.drawing
    d.natural_size.width, d.natural_size.height = size or (1920, 1080)   # 실제 크기(720p를 1080으로 적으면 잘려 보임)
    d.custom_image_bounds.size.width, d.custom_image_bounds.size.height = 1920, 1080
    m.video.transport.play_rate = 1
    m.video.transport.playback_behavior = 1 if loop else 0
    m.video.audio.volume = 1 if sound else 0
    if thumb:
        m.video.video.thumbnail_position = thumb
    a.media.layer_type = 0
    a.media.video.playback_behavior = 1 if loop else 0
    a.media.video.end_behavior = 2 if loop else 0  # 반복: 지울 때까지 / 한 번: 끝 장면 유지
    _tr(a.media.transition, cut=not loop, dur=0 if not loop else 0.4)
    return a


def audio_action(rel, target_root, bundle=False, name="소리"):
    rel = unicodedata.normalize("NFC", rel)
    a = action_pb2.Action()
    a.uuid.string, a.name, a.isEnabled = _uid(), name, True
    a.type = action_pb2.Action.ACTION_TYPE_MEDIA
    m = a.media.element
    m.uuid.string = _uid()
    m.metadata.format = os.path.splitext(rel)[1].lstrip(".").lower()
    _media_url((m.url, m.audio.file.local_url), rel, target_root, bundle)
    m.audio.transport.play_rate = 1
    m.audio.audio.volume = 1
    a.media.audio.playback_behavior = 0  # 한 번 재생
    a.media.audio.audio_type = 0
    return a


def look_action(uuid_, name):
    a = action_pb2.Action()
    a.uuid.string, a.name, a.isEnabled = _uid().upper(), f"룩: {name}", True
    a.type = action_pb2.Action.ACTION_TYPE_AUDIENCE_LOOK
    a.audience_look.identification.parameter_uuid.string = uuid_
    a.audience_look.identification.parameter_name = name
    return a


def clear_background_action():
    a = action_pb2.Action()
    a.uuid.string, a.name, a.isEnabled = _uid(), "배경 지우기", True
    a.type = action_pb2.Action.ACTION_TYPE_CLEAR
    a.clear.target_layer = action_pb2.Action.ClearType.CLEAR_TARGET_LAYER_BACKGROUND
    return a


SECTION_COLORS = [(0.29, 0.12, 0.82), (0.85, 0.2, 0.35), (0.1, 0.5, 0.85), (0.85, 0.45, 0.1),
                  (0.13, 0.55, 0.35), (0.55, 0.25, 0.7), (0.6, 0.5, 0.1)]


def _section(s):
    """가사 슬라이드 이름 'V1-2' → 'V1'. 이름표 없는 가사('1','2'…)는 None."""
    m = re.fullmatch(r"(.+)-\d+", s["name"])
    return m.group(1) if m else None


def auto_sections(texts):
    """이름표 없는 가사의 단락 이름: 「1.」로 시작하는 장 = Verse 1, 두 번 이상 나오는 장 = Chorus, 나머지는 앞 Verse에 이어짐(한 교회 11/29 규칙)."""
    key = lambda t: re.sub(r"\s*아멘\.?\s*$", "", t).strip()
    keys = [key(t) for t in texts]
    numbered = any(re.match(r"^\d+\.", t) for t in texts)
    out, vn, cur = [], 0, None
    for t, k in zip(texts, keys):
        m = re.match(r"^(\d+)\.", t)
        if m:
            cur = f"Verse {m.group(1)}"
        elif keys.count(k) >= 2 or numbered and out and out[-1] == "Chorus":
            out.append("Chorus"); continue
        elif cur is None or out and out[-1] == "Chorus":
            vn += 1; cur = f"Verse {vn}"
        out.append(cur)
    if len({x for x in out if x.startswith("Verse")}) == 1:
        out = ["Verse" if x.startswith("Verse") else x for x in out]
    return out if len(set(out)) > 1 else []


def section_color(name, order):
    for k, c in (("Verse", (0.22, 0.45, 0.88)), ("V", (0.22, 0.45, 0.88)), ("Pre", (0.95, 0.72, 0.2)), ("Chorus", (0.86, 0.24, 0.42)), ("C", (0.86, 0.24, 0.42)), ("후렴", (0.86, 0.24, 0.42)), ("Bridge", (0.56, 0.32, 0.86)), ("B", (0.56, 0.32, 0.86))):
        if re.match(re.escape(k) + r"(?:[\s\d'].*)?$", name):
            return c
    return SECTION_COLORS[order.index(name) % len(SECTION_COLORS)]


def _step(kind, s, i, many):
    """장이 바뀌는 방식 → (컷인가, 초). 가사는 첫 장만 짧게 스며들고 장 사이는 컷, 말씀은 늘 컷, 순서·화면은 스며듦."""
    if s.get("blank"):
        return (True, 0.0) if kind in ("bible", "sermon") or kind == "picture" and many else (False, 0.3)
    if kind in ("bible", "sermon") or s.get("audio_here"):
        return True, 0.0
    if kind == "lyrics":
        return (False, 0.3) if i == 0 else (True, 0.0)
    if kind in ("page", "picture", "prayer") and (i or kind == "picture" and many):
        return True, 0.0
    return False, 0.4


def presentation(name, kind, slides, bar_files, target_root, sections=False, bundle=False, extra=None):
    """한 항목 = 프레젠테이션 하나(끝에 빈 화면).
    기본은 그룹 하나. sections=True이고 가사에 [V1] [C] 같은 이름표가 있으면 단락마다 그룹을 나눈다
    (ProPresenter에서 단락 색이 나뉘어 「후렴」으로 바로 넘어가기 쉬움). 슬라이드 순서는 그대로.
    extra(선택): look={uuid,name} 첫 장 룩 · motion={그림 이름: (in, out)} 바 등장·퇴장 영상 ·
    audio=Media 상대 경로 · files={id(슬라이드): {bg, logo, video}} · clear=True 첫 장 배경 지우기."""
    extra = extra or {}
    p = presentation_pb2.Presentation()
    p.application_info.CopyFrom(APP_INFO)
    p.uuid.string = _uid()
    p.name = name
    group = extra.get("group") or name
    auto = auto_sections([next((t["text"] for t in x["texts"] if t.get("role") == "가사"), "") for x in slides]) if sections and kind == "lyrics" and not any(_section(x) for x in slides) else []
    runs, order = [], []  # runs: [(그룹 이름, 색, [슬라이드])], order: 처음 나온 단락 순서(같은 단락은 같은 색)
    split = sections and kind == "lyrics" and (auto or any(_section(x) for x in slides))
    for n, s in enumerate(slides):
        label = (auto[n] if auto else _section(s) or "가사") if split else (s.get("group") or group) if kind == "sermon" else group
        if not runs or runs[-1][0] != label:
            if label not in order:
                order.append(label)
            col = (section_color(label, order) if split
                   else SERMON_COLORS.get(label, GROUP_COLORS["sermon"]) if kind == "sermon"
                   else GROUP_COLORS.get(kind, (0.4, 0.4, 0.45)))
            runs.append((label, col, []))
        runs[-1][2].append(s)
    blank = {"name": "빈 화면", "texts": [], "bar": "none", "blank": True}
    if runs:
        if not extra.get("no_blank"):   # 이어 부르는 찬양 사이와 마침 화면 뒤에는 빈 장을 두지 않음
            runs[-1][2].append(blank)
    else:
        runs.append((group, GROUP_COLORS.get(kind, (0.4, 0.4, 0.45)), [blank]))
    motion, files = extra.get("motion") or {}, extra.get("files") or {}
    first, prev_bar, count = True, None, 0
    song_bg = kind == "lyrics" and any(x.get("video") for x in files.values())   # 찬양 배경 영상은 곡이 끝나도 이어짐(다음 항목이 지움)

    def R(name):  # 번들은 파일 이름만 쓰고, 그 밖에는 한 폴더 이름(flat_rel)
        if name.startswith("PP:"):   # ProPresenter 폴더에 이미 있는 영상은 그 자리 그대로
            return name[3:]
        return f"{MEDIA_DIR}/{name}" if bundle else flat_rel(f"{MEDIA_DIR}/{name}")
    for label, col, group_slides in runs:
        grp = p.cue_groups.add()
        grp.group.uuid.string = _uid()
        grp.group.name = label
        grp.group.color.red, grp.group.color.green, grp.group.color.blue = col
        grp.group.color.alpha = 1
        for s in group_slides:
            c = p.cues.add()
            c.uuid.string = _uid()
            c.name = s["name"].replace("\n", " ")[:40]
            c.isEnabled = True
            grp.cue_identifiers.add().string = c.uuid.string
            a = c.actions.add()
            a.uuid.string = _uid()
            a.isEnabled = True
            a.type = action_pb2.Action.ACTION_TYPE_PRESENTATION_SLIDE
            b = a.slide.presentation.base_slide
            b.uuid.string = _uid()
            b.size.width, b.size.height = 1920, 1080
            cut, sec = _step(kind, s, count, len(slides) > 1)
            _tr(a.slide.presentation.transition, cut=cut, dur=sec)
            count += 1
            b.elements.extend(text_el(t) for t in s["texts"])  # 위 레이어가 먼저
            f = files.get(id(s)) or {}
            if f.get("logo"):
                lb = s["logo"]
                b.elements.append(image_el(R(f['logo']), target_root, bundle, (lb["x"], lb["y"], lb["w"], lb["h"]),
                                           f.get("logo_size", (lb["w"], lb["h"])), "로고"))
            bf = bar_files.get(id(s))
            clip = motion.get(bf) if bf else None
            if bf and clip and bf != prev_bar:  # 바 등장: 그림 대신 올라오는 영상(끝 장면 유지)
                c.actions.append(video_action(R(clip[0]), target_root, bundle, "자막바 펼침", loop=False, thumb=BAR_IN_THUMB))
            elif bf:
                b.elements.append(image_el(R(bf), target_root, bundle))
            if s.get("blank") and prev_bar and motion.get(prev_bar):  # 바가 들어감
                c.actions.append(video_action(R(motion[prev_bar][1]), target_root, bundle, "자막바 접힘", loop=False))
            if f.get("pic"):  # 전체화면 그림: 슬라이드 안 그림 요소(배경 미디어 동작이 아님)
                b.elements.append(image_el(R(f["pic"]), target_root, bundle, natural=(1920, 1080), name="그림"))
            if f.get("bg"):
                b.elements.append(image_el(R(f['bg']), target_root, bundle, name="배경"))
            if f.get("video"):
                play = s.get("play") or {"loop": True, "sound": False}
                c.actions.append(video_action(R(f['video']), target_root, bundle, "영상" if s.get("play") else "배경 영상", loop=play["loop"], sound=play["sound"], size=f.get("video_size")))
            if extra.get("audio") and (s.get("audio_here") or (first and not any(x.get("audio_here") for x in slides))):
                c.actions.append(audio_action(R(extra['audio']), target_root, bundle, extra.get("audio_name", "소리")))
            media = any(x.type == action_pb2.Action.ACTION_TYPE_MEDIA and x.media.HasField("video") for x in c.actions)
            if not media and not song_bg and not extra.get("keep_bg"):   # 어느 장을 눌러도 앞 항목의 영상·바가 남지 않게(장마다)
                c.actions.append(clear_background_action())
            if first and extra.get("look"):
                c.actions.insert(0, look_action(extra["look"]["uuid"], extra["look"]["name"]))
            prev_bar = bf
            first = False
    return p


def join(p, q):
    """앞 항목(p) 뒤에 이어지는 항목(q)을 한 파일로: p 끝의 빈 화면을 빼고 q의 장과 그룹을 붙인다(성경봉독+본문, 말씀 제목+설교 자막)."""
    last = p.cues[-1]
    if last.name == "빈 화면":
        gid = last.uuid.string
        for g in p.cue_groups:
            for i in reversed([i for i, x in enumerate(g.cue_identifiers) if x.string == gid]):
                del g.cue_identifiers[i]
        del p.cues[-1]
    p.cues.extend(q.cues)
    for g in q.cue_groups:
        if p.cue_groups and p.cue_groups[-1].group.name == g.group.name:   # 이름이 같으면 한 묶음(성경봉독 바 + 본문)
            p.cue_groups[-1].cue_identifiers.extend(g.cue_identifiers)
        else:
            p.cue_groups.add().CopyFrom(g)


LYRIC_THEME = "가사"


def write_lyric_theme(pp_root, font_key=None):
    """ProPresenter 테마 「가사」(바 없음, 글상자 이름 「가사」): 아래 2줄 · 왼쪽 정렬 · 오른쪽 정렬 · 가운데 2줄 (배경 영상).
    라이브러리 곡(바 없는 아래 2줄 원소스)에 테마 슬라이드를 입히면 모양만 바뀐다. 이미 있으면 그대로 둔다(False)."""
    from . import layout
    d = os.path.join(pp_root, "Themes", LYRIC_THEME)
    if os.path.exists(os.path.join(d, "Theme")):
        return False
    doc = template_pb2.Template.Document()
    doc.application_info.CopyFrom(APP_INFO)
    for name, key in (("아래 2줄", "center"), ("왼쪽 정렬", "left"), ("오른쪽 정렬", "right"), ("가운데 2줄 (배경 영상)", "middle")):
        s = doc.slides.add()
        s.CopyFrom(_TEXT_SRC.slides[0])
        s.name = name
        s.base_slide.uuid.string = _uid()
        del s.base_slide.elements[:]
        b = dict(layout.BOXES[("lyrics", key)], text="가사 첫째 줄\n가사 둘째 줄", role="가사", shadow=True, font=font_key)
        s.base_slide.elements.append(text_el(b))
    os.makedirs(os.path.join(d, "Assets"), exist_ok=True)
    with open(os.path.join(d, "Theme"), "wb") as f:
        f.write(doc.SerializeToString())
    return True


def write_bundle(path, p, media_dir, bar_names):
    """.probundle(zip): 그림을 앞에, .pro를 맨 뒤에 둔다. ProPresenter에서 파일 → 가져오기 또는 더블클릭으로 들어간다."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(set(bar_names)):
            z.write(os.path.join(media_dir, n), unicodedata.normalize("NFC", os.path.basename(n)))
        z.writestr(unicodedata.normalize("NFC", p.name) + ".pro", p.SerializeToString())


def add_playlist(pp_root, folder_name, playlist_name, pro_names, library, target_root):
    """<pp_root>/Playlists/Library에 폴더/재생목록을 더한다. 파일이 없으면 False."""
    path = os.path.join(pp_root, "Playlists", "Library")
    if not os.path.exists(path):
        return False
    doc = propresenter_pb2.PlaylistDocument()
    with open(path, "rb") as f:
        doc.ParseFromString(f.read())
    root = doc.root_node
    folder = next((x for x in root.playlists.playlists if x.name == folder_name), None)
    if folder is None:
        folder = root.playlists.playlists.add()
        folder.uuid.string, folder.name, folder.type = _uid(), folder_name, folder.TYPE_GROUP
    old = [x for x in folder.playlists.playlists if x.name == playlist_name]
    for x in old:
        folder.playlists.playlists.remove(x)
    pl = folder.playlists.playlists.add()
    pl.uuid.string, pl.name, pl.type = _uid(), playlist_name, pl.TYPE_PLAYLIST
    for n in pro_names:
        it = pl.items.items.add()
        it.uuid.string, it.name = _uid(), n
        dp = it.presentation.document_path
        rel = f"Libraries/{library}/{n}.pro"
        absolute, plat = _abs(target_root, rel)
        if absolute:
            dp.absolute_string = absolute
            dp.platform = dp.PLATFORM_WIN32 if plat == "win" else dp.PLATFORM_MACOS
        dp.local.root = dp.local.ROOT_SHOW
        dp.local.path = rel
    with open(path, "wb") as f:
        f.write(doc.SerializeToString())
    return True
