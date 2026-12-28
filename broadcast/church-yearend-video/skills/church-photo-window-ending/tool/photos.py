"""사진 폴더 → 창에 붙일 묶음 그림. 사진은 이 컴퓨터 안에서만 다룬다(인터넷을 쓰지 않음).

사용: python3 photos.py church.json 사진폴더 작업폴더
필요: Pillow (pip install pillow)
"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageOps
import layout

EXT = {".jpg", ".jpeg", ".png", ".webp"}
IN = .93                                     # 첫 화면 폭 = 시작 칸 폭의 93%


def fit(path, w, h):
    """세워 찍은 사진까지 바로 세우고, 얼굴이 많은 위쪽을 조금 더 남기며 칸 비율로 자른다"""
    im = Image.open(path)
    im.draft("RGB", (w * 2, h * 2))
    return ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (w, h), Image.LANCZOS, centering=(.5, .40))


def main(cfg, folder, work):
    c, work = layout.load(cfg), Path(work)
    work.mkdir(parents=True, exist_ok=True)
    cs, hero = layout.cells(c)
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in EXT and not p.name.startswith("."))
    if not files:
        raise SystemExit(f"{folder}에 JPG·PNG 사진이 없습니다. HEIC는 JPG로 바꿔 넣어 주세요.")
    hf = next((p for p in files if p.name == c.get("start", {}).get("photo")), files[0])
    rest = [p for p in files if p != hf] or [hf]
    near, far = layout.order(cs, hero)
    seat = {i: rest[n % len(rest)] for n, i in enumerate(near + far)}
    k = cs[hero]
    fit(hf, 2160, round(2160 * k["h"] / k["w"])).save(work / "hero.jpg", quality=95)
    uv = {}
    for g, (ids, cw, nc) in enumerate(((near, 900, 8), (far, 480, 16))):
        ch = round(cw / layout.PHOTO_ASPECT)
        sheet = Image.new("RGB", (nc * cw, max(1, -(-len(ids) // nc)) * ch))
        for n, i in enumerate(ids):
            x, y = n % nc * cw, n // nc * ch
            sheet.paste(fit(seat[i], cw, ch), (x, y))
            W, H = sheet.size
            uv[i] = dict(g=g, uv=[(a / W, 1 - b / H) for a, b in
                                  ((x + 1, y + ch - 1), (x + cw - 1, y + ch - 1), (x + cw - 1, y + 1), (x + 1, y + 1))])
        sheet.save(work / f"sheet{g}.jpg", quality=92)
    (work / "uv.json").write_text(json.dumps(uv))
    print(f"사진 {len(files)}장, 칸 {len(cs)}개", "" if len(rest) >= len(cs) - 1 else f"(모자라서 {len(cs) - 1 - len(rest)}칸은 같은 사진을 다시 씀)", "· 시작 사진", hf.name)


if __name__ == "__main__":
    main(*sys.argv[1:4])
