"""사진 한 장에서 줌아웃하면 그 사진이 교회 유리창 한 칸이었고, 눈 오는 밤의 교회를 드론처럼 한 바퀴 돈다.

직접 부르지 말고 run.py로 돌린다. 직접 쓸 때:
  blender -b -P scene.py -- church.json 작업폴더 그림폴더 "처음:끝" 배율% 표본
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import layout  # noqa: E402

CFG, WORK, OUT, SPAN, PCT, SAMPLES = sys.argv[sys.argv.index("--") + 1:][:6]
C = layout.load(CFG)
WORK, OUT = Path(WORK), Path(OUT)
OUT.mkdir(parents=True, exist_ok=True)
FRAMES = range(*map(int, SPAN.split(":"))) if ":" in SPAN else [int(f) for f in SPAN.split(",")]
FPS = 30

# ---------------- 시간표(초). church.json의 "timing"으로 바꿀 수 있다 ----------------
T = dict(go=.45, wide=12.2, cross=9.6, orbit=[8.6, 27.0], spread=14.6, length=40.0)
k = C.get("timing", {}).get("length", 40.0) / 40.0              # 길이만 바꾸면 나머지 시각도 같은 비율로 따라간다
T = {n: [x * k for x in v] if isinstance(v, list) else v * k for n, v in T.items()}
T.update(C.get("timing", {}))
OA, OB = T["orbit"]
ORB = OB - OA
X0, X1, Y0, Y1, TOP = layout.bounds(C)
CX, CY = (X0 + X1) / 2, (Y0 + Y1) / 2
SIZE = max(1.75 * math.hypot(X1 - X0, Y1 - Y0), 3.1 * TOP)          # 교회가 화면에 알맞게 들어오는 거리
CAM = dict(far=SIZE, end=SIZE * 1.22, high=TOP * 1.15, low=TOP * .72, look=TOP * .54, shift=(X1 - X0) * .36, angle=8.0)
CAM.update(C.get("camera", {}))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rd = sc.render
try:
    rd.engine = "BLENDER_EEVEE"
except TypeError:                             # 블렌더 4.2~4.5에서는 이름이 다르다
    rd.engine = "BLENDER_EEVEE_NEXT"
rd.resolution_x, rd.resolution_y, rd.resolution_percentage, rd.fps = 1920, 1080, int(PCT), FPS
rd.image_settings.file_format = "PNG"
rd.use_persistent_data = True
sc.view_settings.view_transform = "Standard"
ev = sc.eevee
ev.taa_render_samples = int(SAMPLES)
for k, v in dict(shadow_pool_size="1024", use_shadows=True, use_raytracing=False, shadow_ray_count=1, shadow_step_count=4).items():
    try:
        setattr(ev, k, v)
    except Exception as e:
        print("이 블렌더에는 없는 설정:", k, e)


# ---------------- 재질 만드는 도구 ----------------
def lin(h):
    """#RRGGBB → 블렌더가 쓰는 선형 색"""
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(((x + .055) / 1.055) ** 2.4 if x > .04 else x / 12.92 for x in c)


HAZE = lin("#46507F")
VAL = {}                                      # 시간에 따라 바꿀 값


class Mat:
    def __init__(s, name):
        s.m = bpy.data.materials.new(name)
        s.m.use_nodes = True
        s.t = s.m.node_tree
        s.t.nodes.clear()
        s.o = s.n("OutputMaterial")

    def n(s, typ, **kw):
        x = s.t.nodes.new("ShaderNode" + typ)
        for k, v in kw.items():
            setattr(x, k, v)
        return x

    def set(s, i, v):
        if hasattr(v, "node"):
            s.t.links.new(v, i)
        else:
            i.default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 and len(i.default_value) == 4 else v

    def val(s, key, v=0.):
        x = s.n("Value").outputs[0]
        x.default_value = v
        VAL.setdefault(key, []).append(x)
        return x

    def math(s, op, a, b=0.):
        x = s.n("Math", operation=op)
        s.set(x.inputs[0], a)
        s.set(x.inputs[1], b)
        return x.outputs[0]

    def rgb(s, f, a, b, mode="MIX"):
        x = s.n("Mix", data_type="RGBA", blend_type=mode)
        s.set(x.inputs[0], f)
        s.set(x.inputs[6], a)
        s.set(x.inputs[7], b)
        return x.outputs[2]

    def mix(s, f, a, b):
        x = s.n("MixShader")
        s.set(x.inputs[0], f)
        s.t.links.new(a, x.inputs[1])
        s.t.links.new(b, x.inputs[2])
        return x.outputs[0]

    def emit(s, c, k=1.):
        e = s.n("Emission")
        s.set(e.inputs[0], c)
        s.set(e.inputs[1], k)
        return e.outputs[0]

    def dif(s, c):
        d = s.n("BsdfDiffuse")
        s.set(d.inputs[0], c)
        return d.outputs[0]

    def gloss(s, c, rough):
        d = s.n("BsdfGlossy")
        s.set(d.inputs[0], c)
        s.set(d.inputs[1], rough)
        return d.outputs[0]

    def attr(s, name, out="Fac"):
        return s.n("Attribute", attribute_name=name).outputs[out]

    def geo(s, o="Position"):
        return s.n("NewGeometry").outputs[o]

    def ramp(s, v, a, b, c=0., d=1.):
        x = s.n("MapRange", interpolation_type="SMOOTHSTEP")
        for i, q in enumerate((v, a, b, c, d)):
            s.set(x.inputs[i], q)
        return x.outputs[0]

    def noise(s, k, det=3.):
        x = s.n("TexNoise")
        x.inputs["Scale"].default_value = k
        x.inputs["Detail"].default_value = det
        s.set(x.inputs[0], s.geo())
        return x.outputs[0]

    def snow(s, c, a=.55, b=.85):
        """위를 보는 면에는 눈이 쌓인다"""
        x = s.n("SeparateXYZ")
        s.set(x.inputs[0], s.geo("Normal"))
        return s.rgb(s.ramp(x.outputs[2], a, b), c, lin("#E8EEFA"))

    def fog(s, x):
        return s.mix(s.ramp(s.n("CameraData").outputs["View Distance"], SIZE, SIZE * 6.5, 0., .93), x, s.emit(HAZE))

    def out(s, x):
        s.t.links.new(x, s.o.inputs[0])
        return s.m


def mesh(name, V, F, m, uv=None, shadow=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    me.materials.append(m)
    if uv is not None:
        me.uv_layers.new(name="uv").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    me.update()
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    o.visible_shadow = shadow
    return o


def stone(name, color):
    m = Mat(name)
    b = m.n("TexBrick", offset=0., squash=1.)
    m.set(b.inputs[0], m.n("UVMap", uv_map="uv").outputs[0])
    c = np.array(lin(color))
    for i, k in ((1, 1.), (2, .90), (3, .52)):
        b.inputs[i].default_value = (*(c * k), 1)
    for k, v in (("Scale", 1.), ("Mortar Size", .018), ("Mortar Smooth", .3), ("Bias", 0.), ("Brick Width", 1.7), ("Row Height", .85)):
        b.inputs[k].default_value = v
    c = m.snow(m.rgb(m.math("MULTIPLY", m.noise(.25, 4.), .25), b.outputs[0], tuple(c * .72)))
    return m.out(m.fog(m.mix(.04, m.dif(c), m.emit(c))))


def plain(name, color, glow=.04):
    m = Mat(name)
    c = m.snow(lin(color))
    return m.out(m.fog(m.mix(glow, m.dif(c), m.emit(c))))


def warm_glass():
    """사진이 들어가지 않는 창: 안에서 새어 나오는 따뜻한 불빛"""
    m = Mat("warm")
    sn = m.n("VectorMath", operation="SNAP")
    sn.inputs[1].default_value = (.95, .95, 1.12)
    m.set(sn.inputs[0], m.geo())
    wn = m.n("TexWhiteNoise", noise_dimensions="3D")
    m.set(wn.inputs[0], sn.outputs[0])
    f = wn.outputs[0]
    c = m.rgb(f, lin("#F2A548"), lin("#FFD58E"))
    return m.out(m.fog(m.mix(.14, m.emit(c, m.math("ADD", .34, m.math("MULTIPLY", f, .55))), m.gloss((.6, .75, 1.), .08))))


# ---------------- 교회 ----------------
TRIM, WARM, FRAME = plain("trim", "#5C6468"), warm_glass(), plain("frame", "#46565F", .45)


def box(name, b, z0, z1, m, grow=0.):
    """덩어리 하나(turn만큼 돌아간 상자). 벽마다 m 단위의 무늬 자리를 넣는다"""
    q = dict(b, x=[b["x"][0] - grow, b["x"][1] + grow], y=[b["y"][0] - grow, b["y"][1] + grow])
    V, F, U = [], [], []
    for f in layout.FACES:
        w = layout.face(q, f)[3]
        k = len(V)
        V += [layout.on_face(q, f, u, z) for u, z in ((0, z0), (w, z0), (w, z1), (0, z1))]
        U += [(0, z0), (w, z0), (w, z1), (0, z1)]
        F.append((k, k + 1, k + 2, k + 3))
    top = [layout.turn_point(q, x, y) for x, y in ((q["x"][0], q["y"][0]), (q["x"][1], q["y"][0]), (q["x"][1], q["y"][1]), (q["x"][0], q["y"][1]))]
    k = len(V)
    V += [(*p, z1) for p in top]
    U += top
    F.append((k, k + 1, k + 2, k + 3))
    return mesh(name, V, F, m, U)


def roof(b):
    """roof: {"type": "flat" | "gable" | "pyramid", "height": m, "along": "x" | "y"}"""
    r = b.get("roof", {"type": "flat"})
    z = b["z"][1]
    if r["type"] == "flat":
        box("trim_" + b["id"], b, z - .25, z + .55, TRIM, .28)
        return
    (x0, x1), (y0, y1), h, e = b["x"], b["y"], r.get("height", 5), .5
    x0, x1, y0, y1 = x0 - e, x1 + e, y0 - e, y1 + e
    base = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if r["type"] == "pyramid":
        P = base + [((x0 + x1) / 2, (y0 + y1) / 2)]
        Z, F = [z] * 4 + [z + h], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    elif r.get("along", "y") == "y":
        P = base + [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)]
        Z, F = [z] * 4 + [z + h] * 2, [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)]
    else:
        P = base + [(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)]
        Z, F = [z] * 4 + [z + h] * 2, [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)]
    mesh("roof_" + b["id"], [(*layout.turn_point(b, *p), q) for p, q in zip(P, Z)], F, plain("roof", r.get("color", "#6B5B55")))


for b in C["blocks"]:
    box(b["id"], b, b["z"][0], b["z"][1], stone("stone_" + b["id"], b.get("color", "#DED0C5")))
    roof(b)

CELLS, HERO = layout.cells(C)
UV = {int(k): v for k, v in json.loads((WORK / "uv.json").read_text()).items()}
GAP = .09                                     # 사진 사이 창틀 굵기(m)


def inset(k, gap, out):
    P, n = np.array(k["P"], float), np.array([*k["n"], 0.])
    e1, e2 = (P[1] - P[0]) / np.linalg.norm(P[1] - P[0]), (P[3] - P[0]) / np.linalg.norm(P[3] - P[0])
    s = np.array([(1, 1), (-1, 1), (-1, -1), (1, -1)]) * gap
    return P + s[:, :1] * e1 + s[:, 1:] * e2 + n * out


def picture(name, img, V, F, U, fog=True):
    m = Mat(name)
    t = m.n("TexImage", image=bpy.data.images.load(str(WORK / img)), extension="EXTEND")
    m.set(t.inputs[0], m.n("UVMap", uv_map="uv").outputs[0])
    e = m.emit(t.outputs[0], C.get("photo_glow", 1.0))
    mesh(name, V, F, m.out(m.fog(e) if fog else e), U, False)


for g in (0, 1):
    ids = [i for i in UV if UV[i]["g"] == g]
    if ids:
        picture(f"photos{g}", f"sheet{g}.jpg", [p for i in ids for p in inset(CELLS[i], GAP, .06)],
                [tuple(range(4 * n, 4 * n + 4)) for n in range(len(ids))], [q for i in ids for q in UV[i]["uv"]])
mesh("frames", [p for k in CELLS for p in inset(k, -.02, .02)], [tuple(range(4 * n, 4 * n + 4)) for n in range(len(CELLS))], FRAME, None, False)
H4 = inset(CELLS[HERO], GAP, .06)
picture("hero", "hero.jpg", H4, [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], False)

for w in C["windows"]:                          # 따뜻한 창과 창살
    if w.get("kind", "photo") == "photo":
        continue
    b, (u0, u1), (z0, z1) = layout.block(C, w["block"]), w["u"], w["z"]
    q = lambda a, e, c, d, o: [layout.on_face(b, w["face"], u, z, o) for u, z in ((a, e), (c, e), (c, d), (a, d))]
    mesh("warm", q(u0, z0, u1, z1, .05), [(0, 1, 2, 3)], WARM, None, False)
    nu, nz = max(1, round((u1 - u0) / 1.3)), max(1, round((z1 - z0) / 1.6))
    bars = [q(u0 + (u1 - u0) * i / nu - .05, z0, u0 + (u1 - u0) * i / nu + .05, z1, .10) for i in range(nu + 1)]
    bars += [q(u0, z0 + (z1 - z0) * i / nz - .05, u1, z0 + (z1 - z0) * i / nz + .05, .10) for i in range(nz + 1)]
    mesh("bars", [p for r in bars for p in r], [tuple(range(4 * n, 4 * n + 4)) for n in range(len(bars))], TRIM, None, False)

# ---------------- 십자가와 간판 ----------------
XC, halo = Vector((CX, CY, TOP)), None
if "cross" in C:
    x, y, z, h = (C["cross"][k] for k in "xyzh")
    t, arm = h * .055, z + h * .68
    V, F = [], []
    for x0, x1, z0, z1 in ((x - t, x + t, z, z + h), (x - h * .30, x + h * .30, arm - t, arm + t)):
        k = len(V)
        V += [(a, b, c) for c in (z0, z1) for a, b in ((x0, y - t), (x1, y - t), (x1, y + t), (x0, y + t))]
        F += [tuple(k + i for i in f) for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7))]
    m = Mat("cross")
    mesh("cross", V, F, m.out(m.emit(lin("#FFE7B4"), m.val("cross", 1.))), None, False)
    XC = Vector((x, y, arm))
    m = Mat("halo")
    d = m.n("VectorMath", operation="DISTANCE")
    d.inputs[1].default_value = (.5, .5, 0)
    m.set(d.inputs[0], m.n("UVMap", uv_map="uv").outputs[0])
    f = m.math("POWER", m.math("SUBTRACT", 1., m.ramp(d.outputs["Value"], 0., .5)), 2.2)
    hm = m.out(m.mix(m.math("MULTIPLY", f, m.val("halo", 0.)), m.n("BsdfTransparent").outputs[0], m.emit(lin("#FFE2A0"))))
    hm.surface_render_method = "BLENDED"
    halo = mesh("halo", np.zeros((4, 3)), [(0, 1, 2, 3)], hm, [(0, 0), (1, 0), (1, 1), (0, 1)], False)

if C.get("sign"):
    s = C["sign"]
    b = layout.block(C, s["block"])
    n = Vector((*layout.face(b, s["face"])[2], 0))
    cu = bpy.data.curves.new("sign", "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x = s["text"], s.get("size", 1.4), .08, "CENTER"
    cu.space_character = 1.25
    cu.font = bpy.data.fonts.load(str((Path(CFG).parent / s["font"]) if "font" in s else HERE / "fonts/NanumSquareEB.ttf"))
    m = Mat("sign")
    cu.materials.append(m.out(m.emit(lin("#FFDF9A"), 1.25)))
    o = bpy.data.objects.new("sign", cu)
    sc.collection.objects.link(o)
    up = Vector((0, 0, 1))
    M = Matrix((up.cross(n), up, n)).transposed().to_4x4()
    M.translation = Vector(layout.on_face(b, s["face"], s["u"], s["z"], .12))
    o.matrix_world = M

# ---------------- 카메라: 사진 한 장 → 줌아웃 → 한 바퀴 → 오른쪽에 교회, 왼쪽 하늘에 글자 자리 ----------------
cd = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cd)
sc.collection.objects.link(cam)
sc.camera = cam
cd.lens, cd.sensor_width, cd.sensor_fit, cd.clip_start, cd.clip_end = 40, 36, "HORIZONTAL", .4, SIZE * 40
P0, N0 = H4.mean(0), np.array(CELLS[HERO]["n"])
D0 = .93 * float(np.linalg.norm(H4[1] - H4[0])) * 40 / 36        # 시작 사진이 화면을 꽉 채우는 거리


def ease(x):
    x = max(0., min(1., x))
    return x * x * (3 - 2 * x)


def turn(x, a, b):
    """0→1. 앞 a만큼 서서히 빨라지고 뒤 b만큼 서서히 멈춘다"""
    x = max(0., min(1., x))
    v = 1 / (1 - a / 2 - b / 2)
    if x < a:
        return v * x * x / (2 * a)
    if x < 1 - b:
        return v * (x - a / 2)
    return 1 - v * (1 - x) ** 2 / (2 * b)


def camera(t):
    s = turn((t - T["go"]) / (T["wide"] - T["go"]), .45, .45)
    d1 = CAM["far"] + (CAM["end"] - CAM["far"]) * ease((t - OA - ORB * .2717) / (ORB * .7283))
    dist = D0 * (d1 / D0) ** s                                    # 같은 비율로 멀어져야 고르게 느껴진다
    q = ease((dist - 6) / (d1 * .8 - 6)) ** .85
    a0 = math.atan2(N0[0], -N0[1])
    ang = a0 * (1 - q) + math.radians(CAM["angle"]) * q + math.tau * turn((t - OA) / (OB - OA), .30, .42)
    ang -= math.radians(2.6) * max(0., t - OB + 2) / 12            # 멈춘 뒤에도 아주 천천히 움직인다
    shift = CAM["shift"] * ease((t - OB + ORB * .462) / (ORB * .4348))
    up = ease((t - T["wide"] * .5328) / (OA + ORB * .4022 - T["wide"] * .5328))
    down = ease((t - OB + ORB * .5163) / (ORB * .5163))
    tx, ty, tz = P0[0] * (1 - q) + CX * q, P0[1] * (1 - q) + CY * q, P0[2] * (1 - q) + CAM["look"] * q
    cz = P0[2] + (CAM["high"] - P0[2]) * up + (CAM["low"] - CAM["high"]) * down
    dx, dy, rx, ry = math.sin(ang), -math.cos(ang), math.cos(ang), math.sin(ang)
    flat = math.sqrt(max(dist ** 2 - (cz - tz) ** 2, dist ** 2 * .5))
    return Vector((tx - rx * shift + dx * flat, ty - ry * shift + dy * flat, cz)), Vector((tx - rx * shift, ty - ry * shift, tz))


exec(compile((HERE / "town.py").read_text(encoding="utf-8"), "town.py", "exec"))      # 이웃집·나무·하늘·눈 → update_town(t)

rd.use_motion_blur, rd.motion_blur_shutter = True, .2             # 도는 동안 사진 무늬가 떨려 보이지 않게
cam.rotation_mode = "QUATERNION"
last = None
for f in range(-1, round(T["length"] * FPS) + 2):
    e, to = camera(f / FPS)
    q = (to - e).to_track_quat("-Z", "Y")
    if last:
        q.make_compatible(last)
    last = q
    cam.location, cam.rotation_quaternion = e, q
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)


def update(t):
    e, to = camera(t)
    rot = (to - e).to_track_quat("-Z", "Y").to_matrix()
    on = ease((t - T["cross"] + .6) / 1.6)
    pulse = math.exp(-((t - T["cross"] - .9) / 1.1) ** 2)          # 십자가가 켜지는 순간 한 번 밝아진다
    for v in VAL.get("cross", []):
        v.default_value = .85 + .5 * on + .9 * pulse
    if halo:
        glow = .30 * on + .55 * pulse
        for v in VAL["halo"]:
            v.default_value = glow
        halo.hide_render = bool(glow < .003)
        r = C["cross"]["h"] * 2.1
        back = rot @ Vector((0, 0, -1))
        co = [XC + back * 1.2 + rot @ Vector((i * r, j * r, 0)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        halo.data.vertices.foreach_set("co", np.array(co, np.float32).ravel())
        halo.data.update()
    update_town(t, e, rot)


for f in FRAMES:
    p = OUT / f"f{f:05d}.png"
    if p.exists() and ":" in SPAN:                                 # 멈췄다가 다시 돌리면 남은 것만 뽑는다
        continue
    sc.frame_set(f)
    update(f / FPS)
    tmp = OUT / f"_{f:05d}.png"                                    # 다 쓴 뒤에 이름을 바꿔, 도중에 끊겨도 깨진 그림이 남지 않게
    rd.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    tmp.replace(p)
