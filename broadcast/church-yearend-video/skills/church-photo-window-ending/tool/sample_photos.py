"""얼굴이 없는 연습용 그림을 만든다. 진짜 사진을 넣기 전에 도구가 도는지 볼 때 쓴다.

사용: python3 sample_photos.py 만들폴더 [장수]
"""
import math
import random
import sys
from pathlib import Path
from PIL import Image, ImageDraw

BG = [("#F6D9B0", "#E8A87C"), ("#CFE3D4", "#8FB9A8"), ("#D6E0F2", "#92A8D1"), ("#F3D3D8", "#D98E99"), ("#EADFC8", "#C2A878"), ("#DCD3EC", "#A08BC4")]
WEAR = ["#C8553D", "#588B8B", "#F28F3B", "#2D3047", "#93B7BE", "#E0A458", "#7A9E7E", "#8E5572", "#FFFFFF"]
SKIN = ["#F1C9A5", "#E8B796", "#F5D3B3"]
HAIR = ["#2B2118", "#4A3728", "#1D1A1A", "#8C8C8C"]


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def one(n, w=1200, h=800):
    r = random.Random(n)
    a, b = map(rgb, r.choice(BG))
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        d.line((0, y, w, y), fill=tuple(round(p + (q - p) * y / h) for p, q in zip(a, b)))
    many = 13 if n == 0 else r.choice([2, 3, 4, 5, 7])
    for row in range(2 if many > 4 else 1):
        k = many - many // 2 if row else (many // 2 if many > 4 else many)
        s = min(150, 760 / k) * (1 if many > 4 else 1.05)
        for i in range(k):
            x = w * (i + .5 + r.uniform(-.06, .06)) / k
            y = h * (.44 + .24 * row if many > 4 else .52) + r.uniform(-18, 18)
            d.rounded_rectangle((x - s * .95, y + s * .72, x + s * .95, h + 60), radius=s * .55, fill=rgb(r.choice(WEAR)))
            d.ellipse((x - s * .60, y - s * .74, x + s * .60, y + s * .50), fill=rgb(r.choice(HAIR)))
            d.ellipse((x - s * .50, y - s * .52, x + s * .50, y + s * .62), fill=rgb(r.choice(SKIN)))
            d.arc((x - s * .22, y - s * .02, x + s * .22, y + s * .36), 20, 160, fill=(150, 84, 70), width=max(3, round(s * .05)))
    return im


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    for i in range(n):
        one(i).save(out / f"{i:03d}.jpg", quality=88)
    print("연습용 그림", n, "장 →", out)
