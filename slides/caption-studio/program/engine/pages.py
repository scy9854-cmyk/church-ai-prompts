"""대기·마침 화면(표지)과 전체화면 글(교회소식·신앙고백) 배경 그림, 자막바 등장·퇴장 모션 영상.

- 표지 배경: 대표 색으로 그린 1920×1080 그림(깊은 빛 · 밝은 빛 · 검정). 배경 영상을 고르면 그림 대신 영상.
- 전체화면 글: 밝은 배경 + 아이보리 판 + 금테(한 교회 11/24 v3), 글자는 짙은 색.
- 모션: 바 그림 → 아래에서 올라오며 나타남(1.2초) / 내려가며 사라짐(0.47초), ProRes 4444 투명 .mov.
"""
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter

from .bars import _mix, _rgb

W, H = 1920, 1080
COVER_STYLES = {"deep": "깊은 빛", "light": "밝은 빛", "black": "검정"}
GOLD = (196, 160, 92)
IVORY = (251, 247, 238)
INK = "#2b2622"
PANEL = (150, 110, 1770, 990)   # 전체화면 글 판 자리


def _radial(size, center, radius, color, alpha):
    m = Image.new("L", size, 0)
    cx, cy = center
    ImageDraw.Draw(m).ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=alpha)
    m = m.filter(ImageFilter.GaussianBlur(radius * 0.45))
    layer = Image.new("RGBA", size, color + (0,))
    layer.putalpha(m)
    return layer


def _vgrad(c1, c2):
    im = Image.new("RGB", (W, H), c1)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(c1[i] * (1 - t) + c2[i] * t) for i in range(3)))
    return im.convert("RGBA")


def cover(style, accent):
    acc = _rgb(accent)
    if style == "black":
        return Image.new("RGBA", (W, H), (0, 0, 0, 255))
    if style == "light":
        top = tuple(round(v * 0.18 + 255 * 0.82) for v in acc)
        bot = tuple(round(v * 0.40 + 255 * 0.60) for v in acc)
        im = _vgrad(top, bot)
        im.alpha_composite(_radial((W, H), (W // 2, 330), 620, (255, 255, 255), 200))
        return im
    deep, deeper = _mix(acc, 0.34), _mix(acc, 0.12)
    im = _vgrad(deep, deeper)
    im.alpha_composite(_radial((W, H), (W // 2, 360), 640, _mix(acc, 1.25), 120))
    im.alpha_composite(_radial((W, H), (W // 2, 240), 300, (255, 248, 230), 70))
    # 가장자리 어둡게
    v = Image.new("L", (W, H), 0)
    ImageDraw.Draw(v).ellipse((-300, -260, W + 300, H + 260), fill=255)
    v = v.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dark.putalpha(v.point(lambda x: round((255 - x) * 0.55)))
    im.alpha_composite(dark)
    return im


def page(accent):
    """전체화면 글 배경: 밝은 배경 + 아이보리 판 + 금테."""
    acc = _rgb(accent)
    top = tuple(round(v * 0.30 + 255 * 0.70) for v in acc)
    bot = tuple(round(v * 0.50 + 255 * 0.50) for v in acc)
    im = _vgrad(top, bot)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0, x1, y1 = PANEL
    ImageDraw.Draw(sh).rounded_rectangle((x0 + 8, y0 + 14, x1 - 8, y1 + 18), 26, fill=(0, 0, 0, 70))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(PANEL, 26, fill=IVORY + (255,), outline=GOLD + (255,), width=4)
    d.rounded_rectangle((x0 + 14, y0 + 14, x1 - 14, y1 - 14), 18, outline=GOLD + (150,), width=2)
    return im


def draw(kind, style, accent):
    if kind == "screen":
        from . import screen
        return screen.render(style, accent)
    return cover(style, accent) if kind == "cover" else page(accent)


def file_name(kind, style, accent):
    return f"{kind}_{style}_{accent.lstrip('#').lower()}.png"


def ensure(folder, kind, style, accent):
    """kind: cover | page | screen(화면 가득) | church(2027 전체화면 그림을 복사). 파일 이름을 돌려준다."""
    if kind == "church":
        import shutil
        from . import church
        src, name = church.full_path(style), style.replace("/", "__")
        dst = os.path.join(folder, name)
        if src and not (os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src)):
            os.makedirs(folder, exist_ok=True)
            shutil.copy2(src, dst)
        return name if src else None
    if kind == "screen":
        from . import screen
        name = screen.file_name(style, accent)
    else:
        name = file_name(kind, style, accent)
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        os.makedirs(folder, exist_ok=True)
        draw(kind, style, accent).convert("RGB").save(path)
    return name


IN_DUR, OUT_DUR = 1.2, 0.466667


def motion_clips(folder, bar_name, ffmpeg):
    """바 그림(folder/bar_name) → 같은 폴더에 <이름>_in.mov / _out.mov. 이미 있으면 그대로. 못 만들면 None."""
    stem = os.path.splitext(bar_name)[0]
    out = (f"{stem}_in.mov", f"{stem}_out.mov")
    if all(os.path.exists(os.path.join(folder, x)) for x in out):
        return out
    if not ffmpeg:
        return None
    png = os.path.join(folder, bar_name)
    for name, dur, fx, y in ((out[0], IN_DUR, "fade=t=in:st=0:d=0.3:alpha=1", "25*pow(1-min(t/0.35\\,1)\\,3)"),
                             (out[1], OUT_DUR, "fade=t=out:st=0:d=0.3:alpha=1", "15*min(t/0.3\\,1)")):
        r = subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black@0:s=1920x1080:r=30:d={dur},format=rgba",
                            "-loop", "1", "-framerate", "30", "-t", str(dur), "-i", png, "-filter_complex",
                            f"[1]format=rgba,{fx}[b];[0][b]overlay=x=0:y='{y}':eval=frame:format=rgb,format=yuva444p12le",
                            "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p12le", "-t", str(dur),
                            os.path.join(folder, name)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0:
            return None
    return out
