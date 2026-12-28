# scene.py 안에서 실행된다: 눈밭, 이웃집, 나무, 밤하늘, 벽을 비추는 불빛, 눈송이
RS = np.random.RandomState(C.get("town_seed", 7))


def snowfield(name, a, b, k=.10):
    m = Mat(name)
    c = m.rgb(m.ramp(m.noise(k, 5.), .3, .7), lin(a), lin(b))
    x = m.dif(c)
    bump = m.n("Bump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .5, .25
    m.set(bump.inputs["Height"], m.noise(.55, 5.))
    m.set(x.node.inputs["Normal"], bump.outputs[0])
    return m.out(m.fog(m.mix(.05, x, m.emit(c))))


L = SIZE * 20
mesh("land", [(-L, -L, -.05), (L, -L, -.05), (L, L, -.05), (-L, L, -.05)], [(0, 1, 2, 3)], snowfield("snow", "#C9D3EC", "#F2F5FC"))

# ---------------- 이웃집: 교회를 가리지 않는 낮은 집만 ----------------
SHOTS = [(t, camera(t)[0]) for t in np.arange(0, T["length"], .5)]
HALF = math.hypot(X1 - X0, Y1 - Y0) / 2


def clear(x, y, h, half):
    """카메라에 너무 가깝거나 교회 앞을 가리는 것은 뺀다"""
    for t, e in SHOTS:
        d = math.hypot(x - e.x, y - e.y)
        if d < half + 14 and h > e.z - 9:
            return False
        if t > OA * .93:
            D = math.hypot(CX - e.x, CY - e.y)
            a = abs((math.atan2(y - e.y, x - e.x) - math.atan2(CY - e.y, CX - e.x) + math.pi) % math.tau - math.pi)
            if d < 48 and a < 1.0:                                  # 화면 앞쪽에 지붕이 걸리지 않게
                return False
            if a < math.atan(HALF * 1.1 / D) and d < D - HALF and e.z - (e.z - h) * (D - HALF) / max(d, 1) > 5:
                return False
    return True


STEP, LANE = 27., 9.
houses = []
R = SIZE * 3.2
for gx in np.arange(-R, R, STEP):
    for gy in np.arange(-R, R, STEP * .82):
        x, y = CX + gx + RS.uniform(-3, 3), CY + gy + RS.uniform(-2.5, 2.5)
        if X0 - 24 < x < X1 + 24 and Y0 - 40 < y < Y1 + 24 or math.hypot(gx, gy) > R or RS.rand() < .16:
            continue
        w, d, fl = RS.uniform(8.5, 15.5), RS.uniform(8, 13), RS.choice([1, 2, 2, 3, 3, 4])
        if clear(x, y, fl * 3.1 + 2, max(w, d) / 2):
            houses.append((x, y, w, d, fl, RS.uniform(-6, 6), RS.rand() < .4))

WALLS = ["#8B8794", "#A39A98", "#7C8499", "#B0A79E", "#96908F"]
wv, wf, wc, rv, rf = [], [], [], [], []                             # 벽, 지붕
pv, pf, pa = [], [], []                                             # 창(불 켜지는 때, 일찍 켜진 집, 빛깔)


def add(V, F, pts):
    F.append(tuple(range(len(V), len(V) + len(pts))))
    V.extend(pts)


for x, y, w, d, fl, tilt, gable in houses:
    b = dict(id="h", x=[x - w / 2, x + w / 2], y=[y - d / 2, y + d / 2], turn=tilt)
    top, col = fl * 3.1 + .6, lin(WALLS[RS.randint(len(WALLS))])
    arrive = max(0., math.hypot(x - CX, y - CY) - HALF - 14) / (SIZE * .34) + RS.uniform(0, .9)      # 가까운 집부터 사방으로
    for f in layout.FACES:
        wide = layout.face(b, f)[3]
        add(wv, wf, [layout.on_face(b, f, u, z) for u, z in ((0, 0), (wide, 0), (wide, top), (0, top))])
        wc += [col] * 4
        n = max(1, int(wide / 2.9))
        for k in range(fl):
            for i in range(n):
                if RS.rand() < .30:
                    continue
                u, z = wide * (i + .5) / n, .9 + k * 3.1
                add(pv, pf, [layout.on_face(b, f, a, e, .06) for a, e in ((u - .62, z), (u + .62, z), (u + .62, z + 1.35), (u - .62, z + 1.35))])
                pa += [(min(arrive, 7.5) + RS.uniform(0, 1), float(RS.rand() < .10), RS.rand())] * 4
    e = dict(b, x=[b["x"][0] - .4, b["x"][1] + .4], y=[b["y"][0] - .4, b["y"][1] + .4])
    c4 = [layout.turn_point(e, *p) for p in ((e["x"][0], e["y"][0]), (e["x"][1], e["y"][0]), (e["x"][1], e["y"][1]), (e["x"][0], e["y"][1]))]
    if gable:
        r0, r1 = layout.turn_point(e, e["x"][0], y), layout.turn_point(e, e["x"][1], y)
        h = top + d * .26
        add(rv, rf, [(*c4[0], top), (*c4[1], top), (*r1, h), (*r0, h)])
        add(rv, rf, [(*c4[2], top), (*c4[3], top), (*r0, h), (*r1, h)])
        add(wv, wf, [(*c4[1], top), (*c4[2], top), (*r1, h)])
        add(wv, wf, [(*c4[3], top), (*c4[0], top), (*r0, h)])
        wc += [col] * 6
    else:
        for i in range(4):
            p, q = c4[i], c4[(i + 1) % 4]
            add(rv, rf, [(*p, top - .1), (*q, top - .1), (*q, top + .45), (*p, top + .45)])
        add(rv, rf, [(*p, top + .45) for p in c4])

m = Mat("house")
c = m.attr("col", "Color")
o = mesh("houses", wv, wf, m.out(m.fog(m.mix(.05, m.dif(c), m.emit(c)))))
o.data.color_attributes.new("col", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.array([(*c, 1) for c in wc], np.float32).ravel())
mesh("house_roofs", rv, rf, plain("house_roof", "#6E7690"), None, False)
m = Mat("pane")
on = m.ramp(m.math("SUBTRACT", m.val("spread", -99.), m.attr("arr")), 0., .7)
k = m.math("MAXIMUM", on, m.attr("early"))
c = m.rgb(m.attr("hue"), lin("#FFB04E"), lin("#FFE2A8"))
o = mesh("panes", pv, pf, m.out(m.fog(m.mix(k, m.dif(lin("#1B2540")), m.emit(c, 1.5)))), None, False)
for i, nm in enumerate(("arr", "early", "hue")):
    o.data.attributes.new(nm, "FLOAT", "POINT").data.foreach_set("value", np.array([p[i] for p in pa], np.float32))
print("이웃집", len(houses), "창", len(pf))

# ---------------- 가로등 아래 눈 위의 따뜻한 빛 ----------------
spots = [(CX + a * STEP + STEP / 2, CY + b * STEP * .82 + STEP * .41) for a in range(-9, 9) for b in range(-9, 9) if (a + b) % 2 == 0]
spots = [(x, y) for x, y in spots if not (X0 - 6 < x < X1 + 6 and Y0 - 6 < y < Y1 + 6)]
m = Mat("pool")
d = m.n("VectorMath", operation="DISTANCE")
d.inputs[1].default_value = (.5, .5, 0)
m.set(d.inputs[0], m.n("UVMap", uv_map="uv").outputs[0])
f = m.math("MULTIPLY", m.math("POWER", m.math("SUBTRACT", 1., m.ramp(d.outputs["Value"], 0., .5)), 1.8), .55)
pool = m.out(m.mix(f, m.n("BsdfTransparent").outputs[0], m.emit(lin("#FFBE74"))))
pool.surface_render_method = "BLENDED"
mesh("pools", [(x + i * 10, y + j * 10, .2) for x, y in spots for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
     [tuple(range(4 * n, 4 * n + 4)) for n in range(len(spots))], pool, [(0, 0), (1, 0), (1, 1), (0, 1)] * len(spots), False)

# ---------------- 겨울나무(가지 위에 눈) ----------------
m = Mat("bark")
BARK = m.out(m.fog(m.dif(lin("#5A4A42"))))
m = Mat("frost")
FROST = m.out(m.fog(m.mix(.12, m.dif(lin("#F0F4FF")), m.emit(lin("#C9D6FF")))))


def tree(seed):
    """높이 1인 나무. 가지가 갈라지고 가지마다 눈이 얹힌다"""
    rs, made = random.Random(seed), []
    for mt in (BARK, FROST):
        cu = bpy.data.curves.new("tree", "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 1, 0
        cu.materials.append(mt)
        made.append(cu)

    def seg(cu, a, b, r0, r1, dz=0.):
        s = cu.splines.new("POLY")
        s.points.add(1)
        for pt, p, r in zip(s.points, (a, b), (r0, r1)):
            pt.co, pt.radius = (p.x, p.y, p.z + dz, 1), r

    def grow(p, d, size, r, n):
        q = p + d * size
        seg(made[0], p, q, r, r * .72)
        if n < 5:
            seg(made[1], p, q, r * .85 + .0014, r * .62 + .0014, r * .55)
        for _ in range(0 if n == 0 else 3 if n > 2 else 2):
            e = Vector((rs.gauss(0, 1), rs.gauss(0, 1), rs.gauss(0, .55))).normalized()
            grow(q, (d + e * .72 + Vector((0, 0, .16))).normalized(), size * rs.uniform(.66, .84), r * .66, n - 1)

    grow(Vector((0, 0, 0)), Vector((0, 0, 1)), .27, .022, 5)
    return made


KINDS = [tree(s) for s in (3, 11, 19, 27)]
near = [(X0 - 7, Y0 - 9), (X0 - 15, Y0 + 3), (X1 + 8, Y0 - 8), (X1 + 14, Y0 + 9), (X1 + 9, Y1 + 8), (X0 - 9, Y1 + 8), (CX - 16, Y0 - 24), (CX + 17, Y0 - 25)]
far = [(CX + RS.uniform(-R, R) * .75, CY + RS.uniform(-R, R) * .75) for _ in range(170)]
far = [p for p in far if not (X0 - 14 < p[0] < X1 + 14 and Y0 - 34 < p[1] < Y1 + 14)
       and all(abs(p[0] - h[0]) > h[2] / 2 + 2.5 or abs(p[1] - h[1]) > h[3] / 2 + 2.5 for h in houses)]
for n, (x, y) in enumerate(near + far):
    h = RS.uniform(7, 10)
    if not clear(x, y, h, 3):
        continue
    for cu in KINDS[n % 4]:
        o = bpy.data.objects.new("tree", cu)
        o.location, o.scale, o.rotation_euler = (x, y, 0), (h,) * 3, (0, 0, n * 1.3)
        o.visible_shadow = False
        sc.collection.objects.link(o)

# ---------------- 밤하늘 ----------------
w = bpy.data.worlds.new("sky")
sc.world = w
w.use_nodes = True
nt = w.node_tree
tc, sp, rp = (nt.nodes.new("ShaderNode" + k) for k in ("TexCoord", "SeparateXYZ", "ValToRGB"))
nt.links.new(tc.outputs["Generated"], sp.inputs[0])
nt.links.new(sp.outputs[2], rp.inputs[0])
nt.links.new(rp.outputs[0], nt.nodes["Background"].inputs[0])
nt.nodes["Background"].inputs[1].default_value = .85
el = rp.color_ramp.elements
el[0].position, el[0].color = 0., (*lin("#4E5689"), 1)
el[1].position, el[1].color = .75, (*lin("#0C1536"), 1)
for p, h in ((.10, "#36457F"), (.32, "#1C2C5E")):
    el.new(p).color = (*lin(h), 1)


# ---------------- 빛 ----------------
def light(typ, loc, energy, color, size=.3, to=None, spot=None, shadow=False):
    ld = bpy.data.lights.new("light", typ)
    ld.energy, ld.color, ld.use_shadow = energy, lin(color), shadow
    if typ == "SPOT":
        ld.shadow_soft_size, ld.spot_size, ld.spot_blend = size, math.radians(spot), 1
    o = bpy.data.objects.new("light", ld)
    o.location = loc
    if to is not None:
        o.rotation_euler = (Vector(to) - o.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)
    return o


moon = light("SUN", (0, 0, 80), 1.0, "#9FB4FF", shadow=True)
moon.rotation_euler = Euler((math.radians(50), 0, math.radians(-34)))
for b in C["blocks"]:                                               # 벽 아래에서 벽을 타고 올라가는 따뜻한 조명
    for f in layout.FACES:
        wide = layout.face(b, f)[3]
        n = max(1, round(wide / 9))
        for i in range(n):
            u = wide * (i + .5) / n
            light("SPOT", layout.on_face(b, f, u, .5, 5.5), 4300, "#FFB878", .25, layout.on_face(b, f, u, min(15., b["z"][1] * .75)), 66)

# ---------------- 눈송이: 세상에 고정되어 내리고, 카메라 둘레 상자 안에서만 되풀이된다 ----------------
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
ball = bpy.context.object
IV = np.array([v.co[:] for v in ball.data.vertices])
IF = np.array([tuple(p.vertices) for p in ball.data.polygons])
bpy.data.objects.remove(ball)
NF, BOX = 7000, np.array([120., 120., 76.])
B0, R0, VZ, WX = RS.uniform(0, 1, (NF, 3)) * BOX, RS.uniform(.020, .050, NF), RS.uniform(1.1, 1.9, NF), RS.uniform(0, 6.28, NF)
m = Mat("flake")
FLK = mesh("flakes", np.zeros((NF * len(IV), 3)), (IF[None] + np.arange(NF)[:, None, None] * len(IV)).reshape(-1, 3), m.out(m.emit(lin("#EDF2FF"))), None, False)


def update_town(t, e, rot):
    for v in VAL["spread"]:
        v.default_value = t - T["spread"]
    FLK.hide_render = t < .8                                        # 첫 사진 위에는 눈이 내리지 않는다
    if t < .8:
        return
    c = np.array(e + rot @ Vector((0, 0, -46)))
    q = B0 + np.stack([.5 * np.sin(t * .8 + WX) + .35 * t, .4 * np.cos(t * .7 + WX * 2), -VZ * t], 1)
    P = c + (q - c + BOX / 2) % BOX - BOX / 2
    d = np.linalg.norm(P - np.array(e), axis=1)
    s = np.minimum(R0, d * .00105) * np.clip((d - 3.5) / 7, 0, 1) * min(1., (t - .8) / 1.5)
    s[P[:, 2] < .1] = 0
    FLK.data.vertices.foreach_set("co", (P[:, None] + IV[None] * s[:, None, None]).astype(np.float32).ravel())
    FLK.data.update()
