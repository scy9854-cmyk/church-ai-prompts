"""예배 → 파워포인트(.pptx). ProPresenter가 없는 곳에서 쓰거나 그대로 보여 줄 때.
- text: 자막바는 그림, 글자는 고칠 수 있는 글상자(여는 컴퓨터에 같은 글꼴이 있어야 모양이 같다)
- image: 장마다 글자까지 한 그림(글꼴이 없어도 똑같다)
바탕이 없는 자막(하단 바)은 고른 색을 깐다. 화면 가득으로 만든 예배는 장마다 배경이 있다. 소리(대기 화면 음악·반주)도 저절로 나온다. 배경 영상은 장마다 넣고 저절로 재생되게 한다(장이 바뀌면 처음부터)."""
import io
import os
import re
import subprocess

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

from . import fonts, render

PX = 6350   # 1920px = 12192000 EMU (16:9 와이드)
BACKS = {"black": "000000", "green": "00B140", "white": "FFFFFF"}
SOUND = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aac": "audio/aac", ".wav": "audio/wav", ".aif": "audio/aiff", ".aiff": "audio/aiff"}
MIME = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime"}


def _png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    b.seek(0)
    return b


def _text(slide, t):
    box = slide.shapes.add_textbox(Emu(round(t["x"] * PX)), Emu(round(t["y"] * PX)), Emu(round(t["w"] * PX)), Emu(round(t["h"] * PX)))
    box.name = t.get("role") or "글"
    tf = box.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP if t.get("valign") == "top" else MSO_ANCHOR.MIDDLE
    family = fonts.FONTS.get(t.get("font"), fonts.FONTS[fonts.DEFAULT_FONT])[1]
    for i, line in enumerate(t["text"].split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}.get(t.get("align"), PP_ALIGN.LEFT)
        p.line_spacing = Pt(t["size"] * t.get("lh", 1.2) / 2)
        p.space_before = p.space_after = Pt(0)
        r = p.add_run()
        r.text = line
        r.font.size, r.font.name = Pt(t["size"] / 2), family
        r.font.color.rgb = RGBColor.from_string((t.get("color") or "#ffffff").lstrip("#").upper())
        rp = r._r.get_or_add_rPr()
        for tag in ("a:ea", "a:cs"):   # 한글에도 같은 글꼴
            etree.SubElement(rp, qn(tag)).set("typeface", family)
        if t.get("shadow"):
            fx = etree.fromstring('<a:effectLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:outerShdw blurRad="63500" dist="25400" dir="2700000" algn="tl" rotWithShape="0">'
                                  '<a:srgbClr val="000000"><a:alpha val="85000"/></a:srgbClr></a:outerShdw></a:effectLst>')
            rp.find(qn("a:solidFill")).addnext(fx)


def _movie(slide, path, poster, loop, sound):
    m = slide.shapes.add_movie(path, 0, 0, Emu(1920 * PX), Emu(1080 * PX), poster_frame_image=_png(poster), mime_type=MIME.get(os.path.splitext(path)[1].lower(), "video/mp4"))
    return {"id": m.shape_id, "kind": "video", "loop": loop, "sound": sound, "path": path}


def _audio(slide, path, loop):
    """소리 파일(12/23, 다른 교회 PPT 도구의 방법). 화면 밖에 보이지 않는 표시를 두고 장이 뜨면 저절로 나온다."""
    m = slide.shapes.add_movie(path, Emu(1960 * PX), Emu(40 * PX), Emu(60 * PX), Emu(60 * PX), poster_frame_image=_png(Image.new("RGBA", (8, 8), (0, 0, 0, 0))),
                               mime_type=SOUND.get(os.path.splitext(path)[1].lower(), "audio/mpeg"))
    m.name = "소리"
    v = m._element.find(".//" + qn("a:videoFile"))   # 동영상으로 들어간 것을 소리로 바꾼다
    rid = v.get(qn("r:link"))
    part = slide.part.rels[rid].target_part
    v.tag = qn("a:audioFile")
    v.set(qn("r:link"), slide.part.relate_to(part, RT.AUDIO))
    slide.part.drop_rel(rid)
    return {"id": m.shape_id, "kind": "audio", "loop": loop, "sound": True, "path": path}


def _length(path, ffmpeg):
    """길이(1/1000초). 모르면 1."""
    if path not in _len:
        r = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stderr if ffmpeg else ""
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
        _len[path] = round((int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])) * 1000) if m else 1
    return _len[path]


_len = {}


def _autoplay(slide, media, ffmpeg):
    """장이 뜨면 영상·소리가 저절로 나오게. 파워포인트가 「자동 실행」으로 알아듣는 모양(mainSeq 안에 onBegin + afterEffect)으로 쓴다."""
    ids = iter(range(3, 999))
    a, b = next(ids), next(ids)
    fx, nodes = "", ""
    for i, m in enumerate(media):
        x, y = next(ids), next(ids)
        fx += (f'<p:par><p:cTn id="{x}" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="{"withEffect" if i else "afterEffect"}"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
               f'<p:childTnLst><p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="{y}" dur="{_length(m["path"], ffmpeg)}" fill="hold"/><p:tgtEl><p:spTgt spid="{m["id"]}"/></p:tgtEl></p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>')
        sound, k = m["kind"] == "audio", next(ids)
        nodes += (f'<p:{m["kind"]}><p:cMediaNode vol="80000"{"" if m["sound"] else " mute=" + chr(34) + "1" + chr(34)}{" showWhenStopped=" + chr(34) + "0" + chr(34) if sound else ""}>'
                  f'<p:cTn id="{k}"{" repeatCount=" + chr(34) + "indefinite" + chr(34) if m["loop"] else ""} fill="hold" display="0"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
                  + ('<p:endCondLst><p:cond evt="onStopAudio" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:endCondLst>' if sound else "")
                  + f'</p:cTn><p:tgtEl><p:spTgt spid="{m["id"]}"/></p:tgtEl></p:cMediaNode></p:{m["kind"]}>')
    turn = lambda tag, evt: f'<p:{tag}><p:cond evt="{evt}" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:{tag}>'
    xml = ('<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
           '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
           f'<p:par><p:cTn id="{a}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>'
           f'<p:par><p:cTn id="{b}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{fx}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>'
           f'</p:childTnLst></p:cTn>{turn("prevCondLst", "onPrev")}{turn("nextCondLst", "onNext")}</p:seq>{nodes}</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')
    sld = slide._element
    for old in sld.findall(qn("p:timing")):
        sld.remove(old)
    el, ext = etree.fromstring(xml), sld.find(qn("p:extLst"))
    ext.addprevious(el) if ext is not None else sld.append(el)


def _sections(prs, groups):
    """왼쪽 목록에서 항목마다 접히게(구역). groups: [(이름, [슬라이드 id…])…]"""
    import uuid
    ns14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
    ext = etree.SubElement(prs.part._element.get_or_add_extLst() if hasattr(prs.part._element, "get_or_add_extLst") else _ext_list(prs.part._element), qn("p:ext"))
    ext.set("uri", "{521415D9-36F7-43E2-AB2F-B90AF26B5E84}")
    lst = etree.SubElement(ext, f"{{{ns14}}}sectionLst", nsmap={"p14": ns14})
    for name, ids in groups:
        s = etree.SubElement(lst, f"{{{ns14}}}section", name=name, id="{" + str(uuid.uuid4()).upper() + "}")
        il = etree.SubElement(s, f"{{{ns14}}}sldIdLst")
        for i in ids:
            etree.SubElement(il, f"{{{ns14}}}sldId", id=str(i))


def _ext_list(root):
    x = root.find(qn("p:extLst"))
    return x if x is not None else etree.SubElement(root, qn("p:extLst"))


def write(path, groups, accent, mode="text", back="black", blank=True, ffmpeg=None):
    """groups: [(항목 이름, [슬라이드…])…] → 장 수."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(1920 * PX), Emu(1080 * PX)
    layout = prs.slide_layouts[6]
    full = (0, 0, Emu(1920 * PX), Emu(1080 * PX))
    cache, secs, n = {}, [], 0

    def pic(slide, x, name):
        key = x if isinstance(x, str) else None
        if key is None or key not in cache:
            im = Image.open(x) if key else x
            if key and im.size[0] > 1920:
                im = im.resize((1920, 1080), Image.LANCZOS)
            data = _png(im).getvalue()
            if key:
                cache[key] = data
        else:
            data = cache[key]
        slide.shapes.add_picture(io.BytesIO(data), *full).name = name

    def new(name, ids):
        s = prs.slides.add_slide(layout)
        f = s.background.fill
        f.solid()
        f.fore_color.rgb = RGBColor.from_string(BACKS.get(back, "000000"))
        ids.append(s.slide_id)
        return s
    for name, slides in groups:
        ids, video = [], None
        for s in slides:
            sl, media = new(name, ids), []
            n += 1
            if s.get("video"):
                src = render.FIND["video"](s["video"])
                if src:
                    video = (src, s.get("still"), s.get("play") or {"loop": True, "sound": False})
            if video:   # 배경 영상은 항목이 끝날 때까지 장마다
                src, still, play = video
                if src not in cache:
                    from . import church
                    cache[src] = (Image.open(church.full_path(still)) if still else render.frame(src, ffmpeg) or Image.new("RGB", (1920, 1080))).convert("RGB").resize((960, 540))
                media.append(_movie(sl, src, cache[src], play["loop"], play["sound"]))
            if s.get("audio_file"):
                media.append(_audio(sl, s["audio_file"], bool(s.get("audio_loop"))))
            one = {**s, "video": None}
            if mode == "image":
                im = render.slide(one, accent, ffmpeg)
                if im.getbbox():
                    pic(sl, im, "자막")
            else:
                for nm, x in render.layers(one, accent, ffmpeg):
                    pic(sl, x, nm)
                for t in s.get("texts", []):
                    if t.get("text", "").strip():
                        _text(sl, t)
            if media:
                _autoplay(sl, media, ffmpeg)
        if blank:
            new(name, ids)
            n += 1
        if ids:
            secs.append((name, ids))
    _sections(prs, secs)
    prs.save(path)
    return n
