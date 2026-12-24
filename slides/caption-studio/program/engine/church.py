"""우리 교회 자막바 구성(12/7): 한 교회 주일 1·2부(세이지)·3부(테라코타)에서 실제로 쓰는 바 그림과 글자 자리.

- 자막바 스타일 값이 「church:sun12」 · 「church:sun3」이면 이 구성을 쓴다. 고르면 색도 그 구성 색으로 모두 바뀐다.
- 구성마다 자리(찬양 가사·말씀 구절·설교 문구·순서+이름·순서만·설교 제목)별로 다른 바를 고를 수 있다
  (설정 church_bars[구성][자리], 항목마다 item.bar_alt).
- 바 그림은 data/자료/교회자막바/<ProPresenter 테마 이름>/ 에 복사해 둔 것(원본: ProPresenter Themes/<테마>/Assets).
- 12/22 2027 디자인 네 가지(y27_…): 바 이름·자리는 그대로이고 그림과 글자색만 다르다. 전체화면(대기·마침·설교 제목·교회소식·사도신경·기도 명단)도 함께 있다.
  정본은 스킬 propresenter-caption-2027. 색을 바꾸면 자막_작업/공통/to2027.py의 COL과 같이 고친다.
- 글자 자리·크기는 자막 도구(5050) + 11/15~12/6 덮어쓰기(design_draft·layout_fix·make12)를 거친 지금 값.
"""
import os
import shutil

from . import church_theme

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(HERE, "data", "자료", "교회자막바")
# 바 등장·퇴장 모션 영상(자막 도구가 만든 것). 있으면 그대로 쓰고, 없으면 스튜디오가 ffmpeg로 만든다.
MOTION_DIR = os.path.join(HERE, "data", "자료", "모션")

GOLD, WHITE = "#f4cb72", "#ffffff"
SETS = {
    "sun12": {"name": "주일 1·2부", "sub": "세이지 그린", "dir": "주일예배", "accent": "#486258",
              "deep": "#2e3f38", "soft": "#dde9e3", "bible": "bible"},
    "sun3": {"name": "주일 3부", "sub": "테라코타", "dir": "주일 3부", "accent": "#b95f3a",
             "deep": "#5a2616", "soft": "#f5dccd", "bible": "bible_full"},
}


# 2027: body 바 본문 · deep 꼬리표 · lab 순서 이름 · soft 본문·설교자 · full 전체화면 글 · acc 전체화면 강조. geo = 이 묶음만 다른 자리
SETS.update({
    "y27_12": {"name": "2027 주일 1·2부", "sub": "밝은 판", "dir": "y27_12", "accent": "#1179b8", "bible": "bible", "clip": "2027_주일_1·2부",
               "body": "#14304a", "deep": WHITE, "lab": "#1179b8", "soft": "#41627a", "full": "#14304a", "acc": "#1179b8"},
    "y27_3": {"name": "2027 주일 3부", "sub": "사선 띠", "dir": "y27_3", "accent": "#2f6fe0", "bible": "bible_full", "clip": "2027_주일_3부",
              "body": WHITE, "deep": WHITE, "lab": "#9bd0ff", "soft": "#d3e6ff", "full": "#14265c", "acc": "#2f6fe0"},
    "y27_fri": {"name": "2027 금요기도회", "sub": "빛줄기", "dir": "y27_fri", "accent": "#7c3aed", "bible": "bible", "clip": "2027_금요기도회",
                "body": WHITE, "deep": WHITE, "lab": "#cbbbff", "soft": "#cbbbff", "full": WHITE, "acc": WHITE,
                "geo": {"lyric_v7": {"tag": dict(x=225, w=650)}, "lyric_wide": {"tag": dict(x=225, w=1020)}, "bible": {"tag": dict(x=130)},
                        "title": {"main": dict(w=1154), "sub": dict(w=1154, size=50)}}},
    "y27_dawn": {"name": "2027 신년특새", "sub": "새벽별", "dir": "y27_dawn", "accent": "#0b1f4a", "bible": "bible", "clip": "2027_신년특새",
                 "body": WHITE, "deep": "#0b1f4a", "lab": "#ffde59", "soft": "#e3ecff", "full": WHITE, "acc": "#0b1f4a"},
})
PP_MOTION = os.path.expanduser("~/Documents/ProPresenter/Media/Assets/모션")   # 2027 모션 원본. 없는 컴퓨터에서는 스튜디오가 기본 모션을 만든다


def is27(set_id):
    return (set_id or "").startswith("y27_")


def B(x, y, w, h, size, align="left", lh=1.0, color="white", **kw):
    return dict(x=x, y=y, w=w, h=h, size=size, align=align, lh=lh, color=color, **kw)


# 바 모양: 파일, 이름, 글상자(역할 → 자리). color는 white/gold/deep/soft(구성 색).
LYRIC = B(198, 793, 1523, 274, 92, "center", 1.1)
BARS = {
    # 찬양 가사 — 아이보리 꼬리표에 곡 제목
    "lyric_v7": dict(file="lt_lyric_v7.png", name="꼬리표 바 (지금)", tag=B(280, 711, 600, 82, 50, color="deep"), main=LYRIC),
    "lyric_wide": dict(file="lt_lyric_wide.png", name="넓은 꼬리표 바", tag=B(280, 711, 1000, 82, 50, color="deep"), main=LYRIC),
    "lyric_big": dict(file="lt_lyric_big.png", name="큰 꼬리표 바 (11/15)", tag=B(280, 711, 840, 82, 50, color="deep"), main=B(198, 793, 1523, 274, 84, "center", 1.15)),
    "special_v2": dict(file="lt_special_v2.png", name="바 없이 아래 그늘 (특송·성가대)", main=B(300, 740, 1540, 286, 84, "right", 1.3), shadow=True),
    "special_left": dict(file="lt_special_left.png", name="바 없이 왼쪽 아래 그늘 (3부·청년부 찬양)", main=B(90, 770, 1400, 270, 70, "left", 1.25), shadow=True),
    "special": dict(file="lt_special.png", name="바 없이 오른쪽 타원 그늘", main=B(300, 740, 1540, 286, 84, "right", 1.3), shadow=True),
    # 말씀 구절
    "bible": dict(file="lt_bible.png", name="말씀 바 · 장절 꼬리표 (1·2부)", tag=B(168, 634, 493, 67, 50, color="deep"),
                  main=B(136, 717, 1650, 360, 80, "left", 1.3, valign="top"), lines=3, tag_wide=760),
    "bible_v2": dict(file="lt_bible_v2.png", name="말씀 바 그라데이션 (11/15)", tag=B(168, 634, 493, 67, 50, color="deep"),
                     main=B(136, 717, 1650, 360, 80, "left", 1.3, valign="top"), lines=3, tag_wide=760),
    "bible_full": dict(file="fp_bible.png", name="전체화면 말씀 (3부)", tag=B(160, 150, 1600, 100, 72, color="gold"),
                       num=B(160, 300, 124, 108, 87, color="gold", valign="top"),
                       main=B(296, 300, 1464, 675, 87, "left", 1.3, valign="top"), lines=5, full=True),
    # 설교 문구(대지·질문·강조)
    "note": dict(file="lt_note.png", name="꼬리표 없는 바 (지금)", main=B(136, 700, 1650, 339, 80, "left", 1.3)),
    "note_v2": dict(file="lt_note_v2.png", name="꼬리표 없는 바 그라데이션", main=B(136, 700, 1650, 339, 80, "left", 1.3)),
    "note_tag": dict(file="lt_bible.png", name="말씀 바 · 꼬리표에 항목 이름", tag=B(168, 634, 493, 67, 50, color="deep"),
                     main=B(136, 700, 1650, 339, 80, "left", 1.3), tag_wide=760),
    # 순서 + 이름(대표기도 · 축도 …)
    "pulpit": dict(file="lt_pulpit_v6.png", name="설교단 크기 상자 (지금)", label=B(500, 900, 290, 172, 60, "center", color="gold"),
                   name_=B(815, 900, 680, 172, 90, "center"), long="pulpit_xl"),
    "pulpit_xl": dict(file="lt_pulpitXL_v9.png", name="넓은 상자 (긴 이름·성경봉독)", label=B(215, 830, 360, 242, 85, "center", color="gold"),
                      name_=B(590, 830, 1100, 242, 85, "center")),
    "order": dict(file="lt_order.png", name="아이보리 칸 + 바 (11/13)", label=B(96, 879, 391, 129, 51, "center", color="deep"),
                  name_=B(528, 879, 690, 129, 60)),
    # 순서만(묵상기도 · 헌금 …)
    "band": dict(file="lt_band_v5.png", name="화면 아래 띠 + 십자가 (지금)", label=B(700, 820, 1160, 260, 80, "right")),
    "pulpit_one": dict(file="lt_pulpit_v6.png", name="설교단 크기 상자", label=B(500, 900, 1000, 172, 80, "center")),
    "order1": dict(file="lt_order1.png", name="작은 아이보리 상자 (11/13)", label=B(96, 879, 391, 129, 56, "center", color="deep")),
    # 설교 제목(그림에 「주일예배 말씀」이 들어 있음)
    "title": dict(file="lt_title.png", name="말씀 제목 바 (지금)", main=B(168, 815, 1288, 112, 90), sub=B(168, 932, 1288, 64, 52, color="soft"),
                  baked=dict(x=172, y=748, size=46, text="주일예배 말씀")),
    "title_v2": dict(file="lt_title_v2.png", name="말씀 제목 바 그라데이션", main=B(168, 815, 1288, 112, 90), sub=B(168, 932, 1288, 64, 52, color="soft"),
                     baked=dict(x=172, y=748, size=46, text="주일예배 말씀")),
}
# 2027 전체화면: 배경 그림(또는 도는 영상)과 글자 자리. 주일 두 묶음은 같은 자리, 금요·특새는 같은 자리
_SUN = {"wait": dict(file="fp_wait.png", video="wait", name=B(96, 380, 1000, 150, 120), date=B(96, 600, 900, 60, 50)),
        "bye": dict(file="fp_bye.png", video="bye"),
        "title": dict(file="fp_title.png", main=B(760, 190, 1080, 420, 108, "right", 1.3, "full"), more=B(760, 625, 1080, 90, 58, "right", 1.0, "acc"),
                      ref=B(760, 790, 1080, 72, 54, "right", 1.0, "acc"), who=B(760, 877, 1080, 70, 52, "right", 1.0, "full"), lines=3),
        "plain": dict(file="fp_plain.png", head=B(110, 190, 1700, 72, 54, "center", 1.0, "acc"), main=B(190, 230, 1540, 700, 88, "center", 1.4, "full")),   # 머리 글자가 없는 빈 판(강조 문구·인용문·명단)
        "creed": dict(file="fp_creed.png", head=B(110, 190, 1700, 68, 50, "center", 1.0, "acc"), main=B(150, 300, 1620, 660, 88, "center", 1.5, "full")),
        "cover": dict(file="fp_newscover.png", date=B(110, 190, 1700, 68, 50, "center", 1.0, "acc"), main=B(110, 475, 1700, 200, 140, "center", 1.0, "full")),
        "news": dict(file="fp_news.png", num=B(220, 236, 92, 92, 58, "center"), head=B(340, 226, 1380, 112, 92, "left", 1.0, "full"), main=B(220, 372, 1480, 600, 72, "left", 1.45, "full")),
        "scholar": dict(file="fp_scholar.png", head=B(220, 226, 1480, 112, 92, "left", 1.0, "full"), main=B(220, 372, 1480, 600, 72, "left", 1.45, "full"))}
_NIGHT = {"wait": dict(file="fp_wait.png", video="wait", date=B(172, 731, 536, 68, 50, "center")),
          "title": dict(file="fp_title.png", main=B(160, 340, 1600, 210, 150, "left", 1.0, "full"), ref=B(160, 584, 600, 84, 50, "center", 1.0, "acc"),
                        who=B(160, 728, 1600, 76, 56, "left", 1.0, "full"), lines=2),
          "plain": dict(file="fp_plain.png", head=B(160, 130, 1600, 72, 54, "center", 1.0, "gold"), main=B(160, 200, 1600, 700, 88, "center", 1.4, "full")),   # 머리 글은 순서 이름 색(acc는 특새에서 바탕과 같은 남색이라 안 보임)
          "list": dict(file="fp_list.png", head=B(188, 124, 1300, 108, 84, "left", 1.0, "full"), area=(188, 268, 1612, 768), name="#ffffff", sick="#8fdcff")}
FULL = {"y27_12": _SUN, "y27_3": _SUN, "y27_fri": _NIGHT, "y27_dawn": dict(_NIGHT, bye=dict(file="fp_pray.png"))}   # 특새 마침은 기도 화면만(사용자 12/22)


def full(set_id, kind):
    """2027 전체화면 하나(그림이 이 컴퓨터에 있을 때만)."""
    d = (FULL.get(set_id) or {}).get(kind)
    return d if d and os.path.exists(os.path.join(ASSET_DIR, SETS[set_id]["dir"], d["file"])) else None


def full_path(style):
    """「y27_12/fp_news.png」·「y27_12/y27_12_wait.mp4」 → 파일 자리(없으면 None)."""
    s, _, f = (style or "").partition("/")
    path = os.path.join(ASSET_DIR, SETS[s]["dir"], os.path.basename(f)) if s in SETS and f else ""
    return path if path and os.path.exists(path) else None


SLOTS = {  # 자리 → (이름, 고를 수 있는 바)
    "lyrics": ("찬양 가사", ["lyric_v7", "lyric_big", "special_v2", "special"]),  # 넓은 꼬리표는 12/8 폐기
    "bible": ("말씀 구절", ["bible", "bible_v2", "bible_full"]),
    "note": ("설교 문구 (대지·질문·강조)", ["note", "note_v2", "note_tag"]),
    "label_name": ("순서 + 이름 (대표기도·축도)", ["pulpit", "pulpit_xl", "order"]),
    "label": ("순서만 (묵상기도·헌금)", ["band", "pulpit_one", "order1"]),
    "title": ("설교 제목", ["title", "title_v2"]),
}
DEFAULT = {"lyrics": "lyric_v7", "note": "note", "label_name": "pulpit", "label": "band", "title": "title"}


def is_church(style):
    return isinstance(style, str) and style.startswith("church:")


def set_of(style):
    return style.split(":")[1] if is_church(style) and style.split(":")[1] in SETS else None


def has(set_id, key):
    return os.path.exists(os.path.join(ASSET_DIR, SETS[set_id]["dir"], BARS[key]["file"]))


def choices(set_id, slot):
    return [k for k in SLOTS[slot][1] if has(set_id, k) and not (is27(set_id) and k in ("note_tag", "pulpit_one"))]


def pick(set_id, slot, settings, alt=None):
    """자리에 쓸 바 열쇠: 항목에서 고른 것 → 설정에서 고른 것 → 구성 기본."""
    for k in (alt, ((settings.get("church_bars") or {}).get(set_id) or {}).get(slot),
              SETS[set_id]["bible"] if slot == "bible" else DEFAULT[slot]):
        if k and k in BARS and k in SLOTS[slot][1] and has(set_id, k):
            return k
    return SLOTS[slot][1][0]


def color(set_id, c):
    d = SETS[set_id]
    return {"white": d.get("body", WHITE), "gold": d.get("lab", GOLD), "deep": d["deep"], "soft": d["soft"], "full": d.get("full", WHITE), "acc": d.get("acc", GOLD)}.get(c, c)


def light(c):
    return sum(int(c[i:i + 2], 16) for i in (1, 3, 5)) >= 600


class Bars:
    """묶음에 맞는 바 자리: Bars(set)[열쇠]. geo가 있으면 그 칸만 바꾼다."""
    def __init__(self, set_id):
        self.geo = SETS[set_id].get("geo", {})

    def __getitem__(self, key):
        b = BARS[key]
        g = self.geo.get(key)
        return {**b, **{r: {**b[r], **v} for r, v in g.items()}} if g else b


def full_box(set_id, spec, role, text, font):
    """전체화면 글자칸. 색이 white면 늘 흰색(그림 위 글씨), 밝은 글씨에는 그림자."""
    b = dict(spec[role]); c = WHITE if b["color"] == "white" else color(set_id, b["color"])
    return dict(b, color=c, text=text, role={"main": "main"}.get(role, role), font=font, shadow=light(c))


def box(set_id, key, role, text, font, shadow=False):
    b = dict(Bars(set_id)[key][role])
    b["color"] = WHITE if key == "bible_full" and b["color"] == "white" else color(set_id, b["color"])
    return dict(b, text=text, role={"name_": "name", "label": "main" if role == "label" else role}.get(role, role),
                font=font, shadow=shadow or bool(BARS[key].get("shadow")) or (is27(set_id) and light(b["color"])),
                **({"color": WHITE} if BARS[key].get("shadow") else {}))


THEMES = church_theme.THEMES  # 12/8 구성 전체에 입히는 디자인


def theme_of(set_id, settings, item=None):
    if is27(set_id):   # 2027은 한 묶음에 한 디자인
        return "original"
    t = (item or {}).get("church_theme") or ((settings.get("church_theme") or {}).get(set_id)) or "original"
    return t if t in THEMES else "original"


def bar_value(set_id, key, theme="original"):
    if theme and theme != "original" and church_theme.themable(BARS[key]):
        return f"church:{set_id}:{key}:{theme}"
    return f"church:{set_id}:{key}"


def parse(value):
    """「church:sun12:lyric_v7」 → (구성, 바 열쇠). 테마가 붙은 「…:glow」도 같은 (구성, 바)."""
    p = (value or "").split(":")
    return (p[1], p[2]) if len(p) in (3, 4) and p[1] in SETS and p[2] in BARS else (None, None)


def theme_in(value):
    p = (value or "").split(":")
    return p[3] if len(p) == 4 and p[3] in THEMES and p[3] != "original" else None


def file_name(value):
    s, k = parse(value)
    if not s:
        return None
    if is27(s):   # 방송 PC에서 한글 이름 그림이 말썽이라 영문 이름
        return f"{s}__{BARS[k]['file']}"
    t = theme_in(value)
    stem = os.path.splitext(BARS[k]["file"])[0]
    return f"{SETS[s]['dir'].replace(' ', '_')}__{stem}__{t}.png" if t else f"{SETS[s]['dir'].replace(' ', '_')}__{BARS[k]['file']}"


def render(value):
    """테마가 붙은 바 그림(RGBA). 테마가 없으면 원본."""
    s, k = parse(value)
    return church_theme.render(src_path(value), theme_in(value) or "original", BARS[k])


def src_path(value):
    s, k = parse(value)
    return os.path.join(ASSET_DIR, SETS[s]["dir"], BARS[k]["file"]) if s else None


def ensure(folder, value, motion=False):
    """바 그림을 folder로(같은 크기면 그대로). motion이면 자막 도구 모션 영상(<이름>_in/_out.mov)도 같이."""
    src, name = src_path(value), file_name(value)
    if not src or not os.path.exists(src):
        return None
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, name)
    if theme_in(value):  # 테마: 원본 자리·색으로 새로 그림(모션은 스튜디오가 만듦)
        if not os.path.exists(dst):
            render(value).save(dst)
        return name
    if not (os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src)):
        shutil.copy2(src, dst)
    if motion:
        stem = os.path.splitext(name)[0]
        for m in ("in", "out"):
            s, k = parse(value)
            ms = os.path.join(PP_MOTION, f"{SETS[s]['clip']}__{os.path.splitext(BARS[k]['file'])[0]}_{m}.mov") if is27(s) else os.path.join(MOTION_DIR, f"{stem}_{m}.mov")
            md = os.path.join(folder, f"{stem}_{m}.mov")
            if os.path.exists(ms) and not (os.path.exists(md) and os.path.getsize(md) == os.path.getsize(ms)):
                shutil.copy2(ms, md)
    return name


def info():
    """화면용: 구성·자리·바 목록."""
    if not os.path.isdir(ASSET_DIR):   # 다른 교회(그림 폴더 없음): 화면에 「우리 교회」가 보이지 않게
        return {"sets": {}, "slots": {}, "bars": {}, "themes": {}, "boxes": {}, "defaults": {}}
    sets = {k: SETS[k] for k in sorted(SETS, key=lambda k: not is27(k)) if os.path.isdir(os.path.join(ASSET_DIR, SETS[k]["dir"]))}   # 2027을 먼저
    return {"sets": {k: dict({kk: v[kk] for kk in ("name", "sub", "accent", "deep")}, y27=is27(k), full=sorted(x for x in FULL.get(k, {}) if full(k, x))) for k, v in sets.items()},
            "slots": {k: {"name": n, "choices": {s: choices(s, k) for s in sets}} for k, (n, _) in SLOTS.items()},
            "bars": {k: v["name"] for k, v in BARS.items()},
            "themes": THEMES,
            # 견본용 글상자(구성 색 적용): {구성: {바: [글상자…]}}
            "boxes": {s: {k: [box(s, k, r, "", "") for r in ("tag", "main", "num", "label", "name_", "sub") if r in b]
                          for k, b in BARS.items() if has(s, k)} for s in sets},
            "defaults": {s: {slot: pick(s, slot, {}) for slot in SLOTS} for s in sets}}
