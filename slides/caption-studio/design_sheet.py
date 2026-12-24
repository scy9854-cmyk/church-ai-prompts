"""자막바 모양·색을 번호 붙인 그림 한 장으로 그린다. studio.py가 program의 파이썬으로 부른다(직접 부를 일 없음).
사용: <program/.venv 파이썬> design_sheet.py <program 폴더> <내보낼 그림> <글꼴> <색> [모양 — 적으면 색 고르기 판]"""
import sys

sys.path.insert(0, sys.argv[1])
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from engine import bars, layout, render  # noqa: E402

OUT, FONT, ACCENT, STYLE = sys.argv[2], sys.argv[3], sys.argv[4], (sys.argv + [""])[5]
COLORS = [("남색", "#1f3b73"), ("파랑", "#0a84ff"), ("청록", "#1f8a8a"), ("초록", "#2f8f5b"), ("올리브", "#7d8a4a"), ("금색", "#b98a2f"),
          ("주황", "#e07b18"), ("자주", "#8e2f4f"), ("보라", "#5e5ce6"), ("먹색", "#3a3f4a")]
ROWS = [(COLORS[i][0], STYLE, COLORS[i][1]) for i in range(len(COLORS))] if STYLE else [(n, k, ACCENT) for k, n in bars.STYLES.items()]


def stage():
    """예배당 느낌의 흐린 바탕(그려서 만든 것, 사진 아님)."""
    im = Image.new("RGB", (1920, 1080), "#2a2320")
    d = ImageDraw.Draw(im)
    for x, c in ((260, "#7a5a36"), (760, "#a57a45"), (1240, "#8c6a44"), (1700, "#5f4a38")):
        d.ellipse((x - 330, -260, x + 330, 620), fill=c)
    d.rectangle((0, 700, 1920, 1080), fill="#4b382a")
    for x in range(60, 1920, 170):
        d.ellipse((x, 640 + (x * 7) % 60, x + 120, 780 + (x * 7) % 60), fill=("#d9c4a8", "#5a4636", "#8fa0b5", "#b9998a")[x // 170 % 4])
    return im.filter(ImageFilter.GaussianBlur(46)).convert("RGBA")


BACK, CW, CH, GAP, HEAD = stage(), 780, 330, 26, 150
rows = -(-len(ROWS) // 2)
sheet = Image.new("RGB", (2 * CW + 3 * GAP, HEAD + rows * (CH + 70 + GAP)), "#f4f5f7")
d, big, mid = ImageDraw.Draw(sheet), render._font("NanumSquareEB", 54), render._font("NanumSquareEB", 40)
d.text((GAP, 44), "색을 번호로 골라 주세요" if STYLE else "자막바 모양을 번호로 골라 주세요", font=big, fill="#14202c")
for i, (name, style, accent) in enumerate(ROWS):
    s = layout.slides_for({"kind": "lyrics", "title": "", "text": "주님의 은혜가 넘치는\n이 자리에 함께해요"}, {"font": FONT, "accent": accent, "bar_style": style, "screen": "camera", "screen_opt": {}})[0]
    im = BACK.copy()
    im.alpha_composite(render.slide(s, accent))
    x, y = GAP + (i % 2) * (CW + GAP), HEAD + (i // 2) * (CH + 70 + GAP)
    d.ellipse((x, y, x + 56, y + 56), fill="#14202c")
    n = str(i + 1)
    d.text((x + 28 - big.getlength(n) * 0.37, y + 7), n, font=mid, fill="#ffffff")
    d.text((x + 72, y + 6), name, font=mid, fill="#14202c")
    sheet.paste(im.convert("RGB").crop((0, 1080 - round(1920 * CH / CW), 1920, 1080)).resize((CW, CH), Image.LANCZOS), (x, y + 66))
sheet.save(OUT, quality=90)
print("번호:", ", ".join(f"{i}={a if STYLE else k}({n})" for i, (n, k, a) in enumerate(ROWS, 1)))
print("그림:", OUT)
