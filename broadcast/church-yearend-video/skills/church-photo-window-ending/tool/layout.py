"""church.json을 읽어 건물의 면과 사진 칸 자리를 계산한다. 블렌더와 일반 파이썬이 함께 쓴다(추가 설치 없음).

좌표: 단위 m. x = 오른쪽, y = 뒤쪽(깊이), z = 위. 정면은 y가 작은 쪽이다.
"""
import json
import math
from pathlib import Path

PHOTO_ASPECT = 1.5          # 사진 칸의 가로/세로
FACES = ("front", "right", "back", "left")


def load(path):
    c = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = [b["id"] for b in c["blocks"]]
    if len(set(ids)) != len(ids):
        raise SystemExit("church.json: blocks의 id가 겹칩니다.")
    return c


def block(c, bid):
    for b in c["blocks"]:
        if b["id"] == bid:
            return b
    raise SystemExit(f"church.json: '{bid}'라는 건물 덩어리가 없습니다.")


def turn_point(b, x, y):
    """덩어리를 제자리에서 돌린 뒤의 자리(turn = 시계 반대 방향 각도)"""
    a = math.radians(b.get("turn", 0))
    cx, cy = sum(b["x"]) / 2, sum(b["y"]) / 2
    dx, dy = x - cx, y - cy
    return cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)


def face(b, name):
    """바깥에서 볼 때 왼쪽 아래 모서리, 오른쪽 방향, 바깥 방향, 너비"""
    (x0, x1), (y0, y1) = b["x"], b["y"]
    ends = {"front": ((x0, y0), (x1, y0)), "right": ((x1, y0), (x1, y1)),
            "back": ((x1, y1), (x0, y1)), "left": ((x0, y1), (x0, y0))}[name]
    p, q = (turn_point(b, *e) for e in ends)
    w = math.dist(p, q)
    r = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
    return p, r, (r[1], -r[0]), w


def on_face(b, name, u, z, out=0.0):
    """면 위의 점: u = 왼쪽 끝에서 잰 거리, z = 땅에서 잰 높이, out = 벽에서 나온 거리"""
    p, r, n, _ = face(b, name)
    return p[0] + r[0] * u + n[0] * out, p[1] + r[1] * u + n[1] * out, z


def grid(w, h, photo_width):
    """창 하나를 사진 비율에 가깝게 몇 칸으로 나눌지"""
    def cost(cr):
        cw, ch = w / cr[0], h / cr[1]
        return 2.2 * abs(math.log(cw / ch / PHOTO_ASPECT)) + abs(math.log(cw / photo_width))
    return min(((c, r) for c in range(1, 25) for r in range(1, 41)), key=cost)


def cells(c):
    """사진이 들어갈 칸 목록과 시작 칸 번호. 칸마다 네 귀퉁이(왼아래, 오른아래, 오른위, 왼위)"""
    out = []
    for wi, win in enumerate(c["windows"]):
        if win.get("kind", "photo") != "photo":
            continue
        b = block(c, win["block"])
        u0, u1 = win["u"]
        z0, z1 = win["z"]
        nc, nr = (win["cols"], win["rows"]) if "cols" in win else grid(u1 - u0, z1 - z0, c.get("photo_width", 3.6))
        cw, ch = (u1 - u0) / nc, (z1 - z0) / nr
        for r in range(nr):
            for k in range(nc):
                a, e = u0 + k * cw, z0 + r * ch
                out.append(dict(win=wi, col=k, row=r, cols=nc, rows=nr, w=cw, h=ch,
                                n=face(b, win["face"])[2],
                                P=[on_face(b, win["face"], u, z, .06) for u, z in
                                   ((a, e), (a + cw, e), (a + cw, e + ch), (a, e + ch))]))
    if not out:
        raise SystemExit("church.json: 사진이 들어갈 창(windows의 kind가 photo)이 하나도 없습니다.")
    s = c.get("start", {})
    wi = s.get("window", out[0]["win"])
    own = [i for i, k in enumerate(out) if k["win"] == wi]
    col = s.get("col", out[own[0]]["cols"] // 2)
    row = s.get("row", out[own[0]]["rows"] // 2)
    hero = next((i for i in own if (out[i]["col"], out[i]["row"]) == (col, row)), own[0])
    return out, hero


def order(cs, hero):
    """사진을 앉히는 차례: 시작 칸 둘레부터(가까이서 크게 보이는 자리)"""
    h = cs[hero]
    near = sorted((i for i, k in enumerate(cs) if k["win"] == h["win"] and i != hero),
                  key=lambda i: math.hypot(cs[i]["col"] - h["col"], cs[i]["row"] - h["row"]))
    return near, [i for i, k in enumerate(cs) if k["win"] != h["win"]]


def bounds(c):
    P = [turn_point(b, x, y) for b in c["blocks"] for x in b["x"] for y in b["y"]]
    top = max([b["z"][1] for b in c["blocks"]] + [c["cross"]["z"] + c["cross"]["h"]] if "cross" in c else [b["z"][1] for b in c["blocks"]])
    return min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P), top


if __name__ == "__main__":
    import sys
    c = load(sys.argv[1])
    cs, hero = cells(c)
    print("사진 칸", len(cs), "· 시작 칸", hero, "· 건물 크기(m)", [round(v, 1) for v in bounds(c)])
    for wi, w in enumerate(c["windows"]):
        n = [k for k in cs if k["win"] == wi]
        print(f"  창 {wi}: {w['block']} {w['face']}", f"{n[0]['cols']}칸 x {n[0]['rows']}줄, 한 칸 {n[0]['w']:.1f} x {n[0]['h']:.1f}m" if n else "따뜻한 불빛")
