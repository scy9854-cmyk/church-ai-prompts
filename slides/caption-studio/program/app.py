"""자막 스튜디오 — 예배 순서를 넣으면 ProPresenter 자막(.pro)과 재생목록을 만든다.
이 컴퓨터에서만 열린다(127.0.0.1). 인터넷·AI 없이 돌아가고,
「AI로 순서 만들기」(주보·악보·원고·레퍼런스 영상)만 이 컴퓨터에 로그인한 AI(Claude·Codex)를 쓴다. API 키는 쓰지 않는다."""
import io
import json
import os
import re
import shutil
import sys
import time
import webbrowser

from flask import Flask, abort, jsonify, render_template, request, send_file

from engine import ai, bars, check, church, fonts, importer, layout, library, local, pages, ppfind, pro, render, sources

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SETTINGS = os.path.join(DATA, "settings.json")
SERVICES = os.path.join(DATA, "services")
PORT = int(os.environ.get("CAPTION_STUDIO_PORT", 5070))
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 900 * 1024 * 1024  # 영상 파일까지
app.json.sort_keys = False  # 자막바 목록 등 정한 순서 그대로


def _default_pp():
    found, _ = ppfind.detect()  # ProPresenter 설정에 적힌 위치를 먼저
    if found:
        return found
    home = os.path.expanduser("~")
    for c in (os.path.join(home, "Documents", "ProPresenter"), os.path.join(home, "OneDrive", "문서", "ProPresenter"),
              os.path.join(home, "OneDrive", "Documents", "ProPresenter")):
        if os.path.isdir(c):
            return c
    return os.path.join(home, "Documents", "ProPresenter")


DEFAULTS = {"church": "우리 교회", "accent": "#5e5ce6", "font": fonts.DEFAULT_FONT, "bar_style": "glass",
            "pp_folder": _default_pp(), "target_path": "", "library": "자막 스튜디오",
            "playlist_folder": "자막 스튜디오", "export_mode": "folder", "ai_provider": "claude",
            "pro_sections": False,
            # 11/30 추가: 교회 마크 · 룩(ProPresenter 네트워크에서 불러옴) · 자막바 모션 · 예배 양식
            "logo": "", "logo_size": None, "pp_api": "", "looks": {"list": [], "lyrics": "", "other": "", "cover": ""},
            "bar_motion": False, "presets": [], "easy_opts": {},
            "pc_api": "",   # 방송 PC ProPresenter 주소(도착 확인, 읽기만)
            "screen_pick": "",   # 처음에 고른 화면 용도: camera(카메라 위 자막) | full(화면 가득, 프로젝터·TV). 새 예배에 붙는다
            "church_bars": {}, "church_theme": {}}  # 12/7 우리 교회 구성: {구성: {자리: 바}}
ASSETS = os.path.join(DATA, "자료")  # 교회 마크·소리 파일
PICS = os.path.join(ASSETS, "그림")  # 12/7 그림 장(1920×1080으로 맞춘 jpg)


def load_settings():
    s = dict(DEFAULTS)
    if os.path.exists(SETTINGS):
        with open(SETTINGS, encoding="utf-8") as f:
            s.update(json.load(f))
    return s


def settings_for(x):
    """설정 + 이 예배의 화면 용도(예배마다 다름). x: 예배 또는 {screen, screen_opt}가 든 요청"""
    s = load_settings()
    x = x or {}
    s["screen"], s["screen_opt"] = ("full" if x.get("screen") == "full" else "camera"), x.get("screen_opt") or {}
    s["screen_set"] = x.get("screen_set") or next((i["bar"] for i in x.get("items") or [] if church.is_church(i.get("bar"))), "")   # 바를 따로 정하지 않은 항목도 같은 디자인으로
    return s


@app.before_request
def _only_here():
    """다른 웹사이트가 브라우저를 통해 이 프로그램을 부르지 못하게(주소를 바꿔치기하는 것도 막음)."""
    host = (request.host or "").rsplit(":", 1)[0]
    origin = request.headers.get("Origin")
    if host not in ("127.0.0.1", "localhost") or (origin and origin not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")):
        abort(403)


if local.ready:  # 12/22 우리 교회 전용(local_church 폴더가 있을 때만): 찬송가·성경·교독문·순서 글
    local.CFG.update(pics=PICS, settings=load_settings, services=SERVICES)
    from engine import weekly
    app.register_blueprint(local.bp)


def _safe(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "이름 없음"


@app.get("/")
def index():
    d = os.path.join(HERE, "static")   # 프로그램을 바꾼 뒤 브라우저가 옛 화면 코드를 쓰지 않게
    return render_template("index.html", v=int(max(os.path.getmtime(os.path.join(d, f)) for f in os.listdir(d) if f.endswith((".js", ".css")))))


@app.route("/api/settings", methods=["GET", "PUT"])
def settings():
    if request.method == "PUT":
        s = load_settings()
        s.update({k: v for k, v in request.json.items() if k in DEFAULTS})
        os.makedirs(DATA, exist_ok=True)
        with open(SETTINGS, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    s = load_settings()
    return jsonify(settings=s, fonts=fonts.available(), bar_styles=bars.STYLES, church=church.info(),
                   pp_found=os.path.isdir(os.path.expanduser(s["pp_folder"])))


@app.get("/api/pp")
def pp_info():
    """보내기 창용: ProPresenter 폴더·라이브러리 목록·켜져 있는지."""
    s = load_settings()
    folder = os.path.expanduser(request.args.get("folder") or s["pp_folder"])
    how = "설정한 폴더"
    if not os.path.isdir(os.path.join(folder, "Libraries")):
        found, how2 = ppfind.detect()
        if found:
            folder, how = found, how2
    libs = ppfind.libraries(folder)
    return jsonify(folder=folder, how=how, found=os.path.isdir(os.path.join(folder, "Libraries")), libraries=libs,
                   library=s["library"], running=ppfind.running())


@app.post("/api/slides")
def slides():
    return jsonify(layout.slides_for(request.json.get("item", {}), settings_for(request.json), review=bool(request.json.get("review"))))


@app.post("/api/samples")
def samples():
    """디자인 고르기: 화면 가득일 때의 견본(바마다 한 장)."""
    s, text = settings_for(request.json), (request.json.get("text") or "주님의 은혜가 넘치는\n이 자리에 함께해요")
    s["screen_opt"] = {k: v for k, v in s["screen_opt"].items() if k != "design"}
    keys = [f"church:{k}" for k in church.info()["sets"] if church.is27(k)] + [k for k in bars.STYLES if k not in ("fade", "none")]
    return jsonify({k: layout.slides_for({"kind": "lyrics", "title": request.json.get("title") or "찬양", "text": text}, {**s, "bar_style": k})[0] for k in keys})


@app.get("/bar.png")
def bar_png():
    style = request.args.get("style", "glass")
    accent = request.args.get("accent", DEFAULTS["accent"])
    if church.is_church(style):
        path = church.src_path(style)
        if not path or not os.path.exists(path):
            abort(404)
        if church.theme_in(style):
            buf = io.BytesIO()
            church.render(style).save(buf, "PNG")
            buf.seek(0)
            return send_file(buf, mimetype="image/png", max_age=3600)
        return send_file(path, mimetype="image/png", max_age=3600)
    if style == "none" or not re.fullmatch(r"#?[0-9a-fA-F]{6}", accent):
        abort(404)
    im = bars.render(style, "#" + accent.lstrip("#"), request.args.get("tag") == "1")
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png", max_age=3600)


@app.get("/api/ai/status")
def ai_status():
    """고른 AI(없으면 설정값)의 연결 상태 + 고를 수 있는 AI 목록."""
    prov = request.args.get("provider") or load_settings()["ai_provider"]
    return jsonify(status=ai.status(prov), providers=ai.PROVIDERS, found={k: bool(ai.find_cli(k)) for k in ai.PROVIDERS})


@app.route("/api/ai/login", methods=["GET", "POST", "DELETE"])
def ai_login():
    """프로그램 안 로그인: POST 시작(브라우저에 로그인 창), GET 진행 상태, DELETE 취소."""
    prov = (request.json or {}).get("provider") if request.method == "POST" else request.args.get("provider")
    prov = prov or load_settings()["ai_provider"]
    try:
        if request.method == "POST":
            ai.start_login(prov, (request.json or {}).get("way", ""))
        elif request.method == "DELETE":
            ai.cancel_login()
    except RuntimeError as e:
        return jsonify(error=str(e)), 400
    st = ai.login_state()
    if not st["running"]:
        st["status"] = ai.status(prov)
    return jsonify(st)


@app.post("/api/ai/login/code")
def ai_login_code():
    try:
        ai.send_login_code(request.json.get("code", ""))
    except RuntimeError as e:
        return jsonify(error=str(e)), 400
    return jsonify(ok=True)


@app.post("/api/ai/build")
def ai_build():
    """multipart: files[](주보·악보·설교 원고·영상) + note + link(레퍼런스 영상) + provider → 예배 순서 초안."""
    files = [(f.filename, f.read()) for f in request.files.getlist("files")
             if os.path.splitext(f.filename or "")[1].lower() in importer.ACCEPT]
    note, link = request.form.get("note", ""), request.form.get("link", "").strip()
    prov = request.form.get("provider") or load_settings()["ai_provider"]
    if not files and not note.strip() and not link:
        return jsonify(error="주보·악보 파일을 넣거나, 레퍼런스 영상 링크나 메모를 적어 주세요."), 400
    if link and not re.match(r"https?://(www\.|m\.)?(youtube\.com|youtu\.be)/", link):
        return jsonify(error="레퍼런스 영상은 유튜브 링크를 넣어 주세요."), 400
    if sum(len(d) for _, d in files) > 800 * 1024 * 1024:
        return jsonify(error="파일이 너무 커요(모두 합쳐 800MB까지)."), 400
    t0 = time.time()
    try:
        out = importer.build(files, note, link, prov)
    except ai.NeedLogin as e:
        return jsonify(error=str(e), need_login=True), 401
    except RuntimeError as e:
        return jsonify(error=str(e)), 502
    except Exception as e:  # 파일·영상 읽기 실패 등
        return jsonify(error=f"자료를 읽지 못했어요: {e}"), 400
    out["seconds"] = round(time.time() - t0)
    return jsonify(out)


@app.post("/api/ai/song_text")
def ai_song_text():
    """화면에서 진행을 고치면 가사 글을 다시 만든다(AI 안 씀)."""
    b = request.json
    return jsonify(text=importer.song_text(b.get("song", {}), b.get("order")))


@app.get("/api/services")
def services():
    os.makedirs(SERVICES, exist_ok=True)
    out = []
    for f in sorted(os.listdir(SERVICES), key=lambda n: -os.path.getmtime(os.path.join(SERVICES, n))):
        if f.endswith(".json"):
            out.append({"name": f[:-5], "updated": time.strftime("%m/%d %H:%M", time.localtime(os.path.getmtime(os.path.join(SERVICES, f))))})
    return jsonify(out)


KEEP_GAP = 300   # 저장본은 5분에 한 번(항목이 줄거나 통째로 바뀔 때는 바로)


def _versions_dir(name):
    return os.path.join(SERVICES, "_보관", _safe(name))


def _keep_version(name, path, now=False):
    """덮어쓰기 전 모습을 services/_보관/<예배>/<시각>.json 으로 남긴다(지우지 않음)."""
    d = _versions_dir(name)
    old = sorted(f for f in os.listdir(d) if f.endswith(".json")) if os.path.isdir(d) else []
    if old and not now and time.time() - time.mktime(time.strptime(old[-1][:13], "%y%m%d_%H%M%S")) < KEEP_GAP:
        return
    os.makedirs(d, exist_ok=True)
    shutil.copy2(path, os.path.join(d, time.strftime("%y%m%d_%H%M%S") + ".json"))


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@app.route("/api/services/<name>", methods=["GET", "PUT"])
def service(name):
    """PUT ?from=<전 이름>: 이름·날짜를 바꾼 것(전 파일은 새 이름으로 옮김) · ?fresh=1: 새로 만든 예배(같은 이름이 있으면 전 것을 저장본으로)."""
    path = os.path.join(SERVICES, _safe(name) + ".json")
    if request.method == "PUT":
        body, prev, kept = request.json, request.args.get("from", ""), False
        os.makedirs(SERVICES, exist_ok=True)
        if prev and _safe(prev) != _safe(name):
            if os.path.exists(path):
                return jsonify(error="같은 이름의 예배가 이미 있어요."), 409
            was = os.path.join(SERVICES, _safe(prev) + ".json")
            if os.path.exists(was):
                os.replace(was, path)
                if os.path.isdir(_versions_dir(prev)) and not os.path.exists(_versions_dir(name)):
                    os.replace(_versions_dir(prev), _versions_dir(name))
        if os.path.exists(path):
            try:
                had = _read_json(path)
            except ValueError:
                had = {}
            if had != body:
                fresh = request.args.get("fresh") == "1"
                _keep_version(name, path, now=fresh or request.args.get("keep") == "1" or len(had.get("items", [])) > len(body.get("items", [])))
                kept = fresh
        tmp = path + ".tmp"   # 쓰다가 꺼져도 전 파일이 남게
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(body, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return jsonify(ok=True, kept=kept)
    if not os.path.exists(path):
        abort(404)
    return jsonify(_read_json(path))


@app.get("/api/services/<name>/versions")
def service_versions(name):
    d, out = _versions_dir(name), []
    for f in sorted(os.listdir(d), reverse=True) if os.path.isdir(d) else []:
        if f.endswith(".json"):
            try:
                n = len(_read_json(os.path.join(d, f)).get("items", []))
            except ValueError:
                continue
            out.append({"id": f[:-5], "when": f"{int(f[2:4])}월 {int(f[4:6])}일 {f[7:9]}:{f[9:11]}", "items": n})
    return jsonify(out)


@app.get("/api/services/<name>/versions/<vid>")
def service_version(name, vid):
    path = os.path.join(_versions_dir(name), _safe(vid) + ".json")
    if not os.path.exists(path):
        abort(404)
    return jsonify(_read_json(path))


def _svc_short(title):
    """파일 이름에 쓸 짧은 예배 이름: 「주일 2부 예배」 → 「2부」, 「금요기도회」 → 「금요」."""
    m = re.search(r"([1-9])\s*부", title)
    return f"{m.group(1)}부" if m else next((s for w, s in (("금요", "금요"), ("특새", "특새"), ("특별새벽", "특새"), ("청년부", "청년부"), ("성탄 발표회", "성탄")) if w in title), title)


def _ref_name(ref):
    """「누가복음 2:36-39 (신약 90쪽)」 → 「누가복음 2장 36-39절」 (파일 이름에 「:」를 못 씀)."""
    ref = re.sub(r"\s*\([^()]*쪽\)\s*$", "", ref or "")
    ref = re.sub(r"(\d+)\s*:\s*(\d+)\s*[-~]\s*(\d+)\s*:\s*(\d+)", r"\1장 \2절-\3장 \4절", ref)   # 장을 넘는 본문
    return re.sub(r"(\d+)\s*:\s*(\d+(?:\s*[-~]\s*\d+)?)", r"\1장 \2절", ref)


def _item_title(it):
    """항목 → 파일 이름 뒷부분. 「대표기도 · 홍길동 장로」 「찬양 · 곡」 「말씀 · 제목」"""
    k, text = it.get("kind"), (it.get("text") or "").strip()
    two = lambda a, b: f"{a} · {b}" if a and b else a or b
    if it.get("file"):   # 자동 동작이나 방송실에서 쓰는 이름이 정해진 것
        return it["file"]
    if k == "cover":
        return two("마침", text or "한 주간 승리하세요") if it.get("mode") == "outro" else "대기화면"
    if k == "bible":
        return _ref_name(it.get("ref") or it.get("title")) or "성경"
    if k == "label":
        return two((it.get("label") or "").strip(), _ref_name(text)) or "순서"
    if k == "title":
        return two("말씀", text)
    if k == "lyrics":
        return two(it.get("part") or "찬양", it.get("title")) if not it.get("join") else (it.get("title") or "")
    return it.get("title") or {"sermon": "말씀", "picture": "그림", "page": "전체화면 글", "prayer": "기도 명단", "video": "영상"}.get(k, "순서")


def _groups(items):
    """「앞 항목과 한 파일로」(join)를 묶는다 → [[항목…]…]"""
    out = []
    for it in items:
        if it.get("join") and out:
            out[-1].append(it)
        else:
            out.append([it])
    song = lambda g: len(g) == 1 and g[0].get("kind") == "lyrics" and (g[0].get("part") or "찬양") == "찬양" and not g[0].get("wide")
    for a, b in zip(out, out[1:] + [None]):   # 이어 부르는 찬양 사이, 마침 뒤에는 빈 장을 두지 않음
        a[-1]["_tight"] = bool(b and song(a) and song(b)) or b is None and a[-1].get("kind") == "cover" and a[-1].get("mode") == "outro"
    return out


def _file_names(svc, date, title):
    """→ (묶음들, 파일 이름들)"""
    groups = _groups([it for it in svc.get("items", []) if it.get("enabled", True)])
    names = []
    for i, g in enumerate(groups, 1):
        tail = _item_title(g[0])
        song = "" if g[0].get("file") else next((x.get("title") for x in g[1:] if x.get("kind") == "lyrics" and x.get("title")), "")   # 특송 · 이름 · 곡
        names.append(_safe(f"{date} {_svc_short(title)} {i:02d} {tail}{' · ' + song if song else ''}")[:120].strip())
    return groups, names


def build_group(g, n, s, media, target, bundle=False):
    """묶음 하나 → 프레젠테이션 하나."""
    p, sl, used, notes = build_item(g[0], n, s, media, target, bundle)
    for it in g[1:]:
        q, sl2, used2, notes2 = build_item(it, n, s, media, target, bundle, joined=True)
        pro.join(p, q)
        sl, used, notes = sl + sl2, used + used2, notes | notes2
    return p, sl, used, notes


def _look(s, it):
    """항목 첫 장 룩: 항목에 따로 정한 것 → 설정(찬양 / 대기·마침 / 그 밖). 「none」이면 넣지 않음."""
    lk = s.get("looks") or {}
    if s.get("screen") == "full":   # 화면 가득은 룩(현장·온라인 나눔)을 쓰지 않음
        return None
    want = it.get("look")
    if want == "none":
        return None
    if not want and it.get("look_set"):   # 우리 교회 양식이 정해 둔 룩(방송 PC의 룩 번호)
        return it["look_set"]
    if not want:
        kind = it.get("kind")
        want = lk.get("lyrics") if kind == "lyrics" else lk.get("cover") if kind == "cover" else lk.get("other")
    hit = next((x for x in lk.get("list", []) if x.get("uuid") == want), None)
    return {"uuid": hit["uuid"], "name": hit["name"]} if hit else None


_sizes = {}


def _video_size(path):
    """영상의 실제 가로·세로(모르면 None)."""
    key = (path, os.path.getmtime(path))
    if key not in _sizes:
        ff = sources.find_ffmpeg()
        info = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stderr if ff else ""
        m = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", info)
        _sizes[key] = (int(m[1]), int(m[2])) if m else None
    return _sizes[key]


def _copy_in(src, media, sub):
    """자료 파일을 ProPresenter 미디어 폴더(Media/Assets/CaptionStudio/<sub>/)로. 같은 이름·크기면 그대로.
    그림·영상의 한글 이름은 영문으로(윈도우 ProPresenter 21.4 전 판에서 한글 이름 그림이 사라지는 일이 있음)."""
    name = os.path.basename(src)
    if not name.isascii() and sub != "소리":
        import hashlib
        name = f"m_{hashlib.sha1(f'{name}{os.path.getsize(src)}'.encode()).hexdigest()[:12]}{os.path.splitext(name)[1].lower()}"
    dst = os.path.join(media, sub, name)
    if not (os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src)):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    return f"{sub}/{name}"


def build_item(it, n, s, media, target, bundle=False, joined=False):
    """항목 하나 → (프레젠테이션, 슬라이드, 쓴 미디어 파일 이름들, 알림)."""
    sl = layout.slides_for(it, s)
    kind = it.get("kind")
    mo = kind in ("label", "title") and (bool(s.get("bar_motion")) or church.is27(church.set_of(it.get("bar") or s.get("bar_style"))))   # 2027 묶음은 늘 모션
    bar_files = {id(x): bars.ensure(media, x["bar"], s["accent"], x.get("tag", False), motion=mo) for x in sl}
    files, notes = {}, set()
    for x in sl:
        f = {}
        if x.get("bg"):
            f["bg"] = pages.ensure(media, x["bg"]["kind"], x["bg"].get("style", ""), s["accent"])
        if x.get("logo") and s.get("logo") and os.path.exists(os.path.join(ASSETS, s["logo"])):
            f["logo"] = _copy_in(os.path.join(ASSETS, s["logo"]), media, "로고")
            try:
                from PIL import Image
                with Image.open(os.path.join(ASSETS, s["logo"])) as im:
                    f["logo_size"] = im.size
            except OSError:
                pass
        if x.get("picture"):
            src = os.path.join(PICS, x["picture"])
            if os.path.exists(src):
                f["pic"] = _copy_in(src, media, "그림")
            else:
                notes.add(f"그림 「{x['picture']}」을 찾지 못해 빠졌어요")
        if x.get("video"):
            src = _video_path(x["video"])
            there = "" if bundle or x["video"].startswith("church/") else f"Media/Assets/배경영상/{os.path.basename(x['video'])}"
            if there and local.ready and weekly.shared_video(x["video"]):   # 방송실에 이미 있는 배경 영상은 그 자리를 가리킴
                f["video"] = "PP:" + there
            elif src:
                f["video"] = _copy_in(src, media, "배경영상")
            else:
                notes.add(f"배경 영상 「{x['video']}」을 찾지 못해 빠졌어요")
            if src and not x["video"].startswith("church/"):
                f["video_size"] = _video_size(src)
        if f:
            files[id(x)] = f
    extra = {"files": files, "look": None if joined else _look(s, it)}
    if it.get("audio"):
        src = os.path.join(ASSETS, "소리", it["audio"])
        if os.path.exists(src):
            extra["audio"] = _copy_in(src, media, "소리")
            extra["audio_name"] = os.path.splitext(it["audio"])[0]
        else:
            notes.add(f"소리 「{it['audio']}」을 찾지 못해 빠졌어요")
    # 자막바 모션: 순서 자막·설교 제목만(찬양 가사·말씀 구절은 바로)
    if mo:
        ff = sources.find_ffmpeg()
        motion = {}
        for bf in {v for v in bar_files.values() if v}:
            clip = pages.motion_clips(media, bf, ff)
            if clip:
                motion[bf] = clip
            else:
                notes.add("자막바 모션 영상을 만들지 못해 그림으로 넣었어요(ffmpeg 확인)")
        extra["motion"] = motion
    extra["keep_bg"] = kind == "lyrics" and it.get("layout") == "middle" and not it.get("video")   # 가운데 가사는 ProPresenter에서 깔아 둔 영상 위에
    extra["no_blank"] = bool(it.get("_tight")) or s.get("screen") == "full"   # 화면 가득은 항목 사이에 검은 화면이 없게
    extra["group"] = re.sub(r"^\d{6} \S+ \d{2} ", "", n) if local.ready else n
    p = pro.presentation(n, kind, sl, bar_files, target, sections=s.get("pro_sections", False), bundle=bundle, extra=extra)
    used = [v for v in bar_files.values() if v]
    for f in files.values():
        used += [f[k] for k in ("bg", "logo", "video", "pic") if f.get(k) and not f[k].startswith("PP:")]
    if extra.get("audio"):
        used.append(extra["audio"])
    for clip in (extra.get("motion") or {}).values():
        used += list(clip)
    return p, sl, used, notes


def _write_files(items, names, s, root, lib, target):
    """묶음마다 .pro 하나와 그림·영상을 root에 쓰고 다시 읽어 본다. → (장 수, 알림, 빠진 것, 가리키는 미디어)"""
    media = os.path.join(root, *pro.MEDIA_DIR.split("/"))
    os.makedirs(lib, exist_ok=True)
    pp = os.path.expanduser(s["pp_folder"])
    total, notes, missing, refs = 0, set(), [], set()
    for it, n in zip(items, names):
        p, sl, used, note = build_group(it, n, s, media, target)
        notes.update(note)
        pro.place_flat(root, media, used)  # 12/7 그림은 Media/Assets/<UUID>이름 으로(방송 PC 썸네일)
        with open(os.path.join(lib, n + ".pro"), "wb") as f:
            f.write(p.SerializeToString())
        total += len(sl)
        bad = check.read_back(os.path.join(lib, n + ".pro"), sl)
        if bad:
            notes.add(f"「{n}」 {bad}")
        # 보낸 뒤 점검: 이 항목이 가리키는 그림·영상·소리가 ProPresenter 폴더에 다 있는지
        mine = set(pro.media_refs(p)); refs |= mine
        miss = sorted(r for r in mine if not os.path.exists(os.path.join(root, *r.split("/"))) and not os.path.exists(os.path.join(pp, *r.split("/"))))
        if miss:
            missing.append({"item": n, "files": miss})
    return total, notes, missing, refs


@app.post("/api/export")
def export():
    body = request.json
    svc, s = body["service"], settings_for(body["service"])
    remember = {}
    if body.get("library"):
        s["library"] = remember["library"] = _safe(body["library"])
    if body.get("pp_folder"):
        s["pp_folder"] = remember["pp_folder"] = body["pp_folder"]
    if body.get("mode"):
        remember["export_mode"] = body["mode"]
    if remember:  # 다음에도 같은 곳으로
        cur = load_settings(); cur.update(remember)
        os.makedirs(DATA, exist_ok=True)
        with open(SETTINGS, "w", encoding="utf-8") as f:
            json.dump(cur, f, ensure_ascii=False, indent=2)
    date, title = svc.get("date", "").replace("-", "")[2:], svc.get("title") or "예배"
    mode = body.get("mode", s["export_mode"])
    if mode == "bundle":
        return _export_bundles(svc, s, date, title)
    if mode == "ppt":
        return _export_ppt(svc, s, date, title, body.get("ppt") or {})
    if mode == "direct":
        root = os.path.expanduser(s["pp_folder"])
    else:
        root = os.path.join(DATA, "내보내기", _safe(f"{date} {title}"), "ProPresenter")
    target = s["target_path"].strip() or root
    lib = os.path.join(root, "Libraries", s["library"])
    items, names = _file_names(svc, date, title)
    exist = [n for n in names if os.path.exists(os.path.join(lib, n + ".pro"))]
    if exist and not body.get("overwrite"):
        return jsonify(conflict=exist, folder=lib), 409
    stamp = time.strftime("%y%m%d_%H%M%S")
    keep = os.path.join(root, "_보관", f"자막스튜디오_{stamp}")
    for n in exist:  # 지우지 않고 보관으로 옮김
        os.makedirs(keep, exist_ok=True)
        shutil.move(os.path.join(lib, n + ".pro"), os.path.join(keep, n + ".pro"))
    total, notes, missing, _ = _write_files(items, names, s, root, lib, target)
    checked = f"보낸 뒤 점검: {len(items)}개 파일을 다시 읽어 글과 그림·영상을 확인 " + ("빠진 것 없음" if not missing else f"{sum(len(m['files']) for m in missing)}개 빠짐")
    theme_new = pro.write_lyric_theme(root, s.get("font"))  # 11/30 가사 테마 4종(없을 때만)
    pl, pl_skip = None, ""
    if body.get("playlist", True) and root == os.path.expanduser(s["pp_folder"]) and ppfind.running():
        pl_skip = "ProPresenter가 켜져 있어 재생목록은 건너뜀(켜진 채로 쓰면 ProPresenter가 덮어써요)"
    elif body.get("playlist", True) and root == os.path.expanduser(s["pp_folder"]):
        src = os.path.join(root, "Playlists", "Library")
        if os.path.exists(src):
            os.makedirs(keep, exist_ok=True)
            shutil.copy2(src, os.path.join(keep, "재생목록_Library"))
        pl = pro.add_playlist(root, s["playlist_folder"], f"{date} {title}", names, s["library"], target)
    return jsonify(ok=True, folder=root, library=lib, library_name=s["library"], items=names, slides=total, playlist=pl, playlist_skip=pl_skip,
                   backup=keep if os.path.isdir(keep) else None, lyric_theme=theme_new, notes=sorted(notes),
                   missing=missing, checked=checked)


def _room_build(svc, root, target, library_name):
    """「방송실로 보내기」용: 따로 만든 폴더에 모두 써 보고 결과를 돌려준다."""
    s = settings_for(svc)
    items, names = _file_names(svc, svc.get("date", "").replace("-", "")[2:], svc.get("title") or "예배")
    n, notes, missing, refs = _write_files(items, names, s, root, os.path.join(root, "Libraries", library_name), target)
    return {"names": names, "slides": n, "notes": sorted(notes), "missing": missing, "refs": refs}


if local.ready:
    weekly.APP.update(build=_room_build, short=_svc_short, data=DATA,
                      names=lambda svc: _file_names(svc, svc.get("date", "").replace("-", "")[2:], svc.get("title") or "예배")[1])


@app.post("/api/overview")
def overview():
    """예배 전체를 그림 몇 장(또는 PDF)으로: 방송실에 보여 주거나 휴대폰으로 확인할 때."""
    svc, s = request.json["service"], settings_for(request.json["service"])
    date, title = svc.get("date", "").replace("-", "")[2:], svc.get("title") or "예배"
    groups, names = _file_names(svc, date, title)
    folder = os.path.join(DATA, "내보내기", _safe(f"{date} {title}"))
    os.makedirs(folder, exist_ok=True)
    data = [(re.sub(r"^\d{6} .+? (?=\d{2})", "", n), [x for it in g for x in layout.slides_for(it, s)]) for n, g in zip(names, groups)]
    files = render.overview(data, s["accent"], os.path.join(folder, _safe(f"{date} {title} 전체보기")), f"{title}  {date}", sources.find_ffmpeg(), pdf=bool(request.json.get("pdf")))
    return jsonify(folder=folder, files=files, slides=sum(len(x) for _, x in data))


@app.post("/api/preflight")
def preflight():
    """보내기 전 점검. 자료 확인 창에서도 쓴다."""
    svc = request.json["service"]
    return jsonify(issues=check.preflight(svc, settings_for(svc), {"pic": _pic_path, "video": _video_path, "sound": _sound_path}, local.rules_for if local.ready else None),
                   names=_file_names(svc, svc.get("date", "").replace("-", "")[2:], svc.get("title") or "예배")[1],
                   missing={it["id"]: m for it in svc.get("items", []) if it.get("enabled", True) and it.get("id") for m in [check.missing(it, svc.get("screen") == "full")] if m})


@app.post("/api/compare")
def compare():
    """자막 가사 ↔ 악보 가사. 악보 그림·PDF면 AI가 가사를 읽고, 글이면 그대로 비교."""
    text, score = request.form.get("text", ""), request.form.get("score", "")
    files = [(f.filename, f.read()) for f in request.files.getlist("files") if os.path.splitext(f.filename or "")[1].lower() in importer.ACCEPT]
    if files:
        try:
            got = importer.build(files, f"이 악보는 「{request.form.get('title', '')}」 한 곡이에요. 이 곡에 적힌 가사만 글자 그대로 옮겨 주세요. 다른 순서는 만들지 마세요.", "", load_settings()["ai_provider"])
        except ai.NeedLogin as e:
            return jsonify(error=str(e), need_login=True), 401
        except RuntimeError as e:
            return jsonify(error=str(e)), 502
        except Exception as e:
            return jsonify(error=f"악보를 읽지 못했어요: {e}"), 400
        songs = [x for x in got.get("items", []) if x.get("kind") == "lyrics"]
        secs = [l for x in songs for y in (x.get("ai") or {}).get("sections", []) for l in y.get("lines", [])]
        score = "\n".join(secs) or "\n".join(x.get("text", "") for x in songs)
    if not score.strip():
        return jsonify(error="악보에서 가사를 찾지 못했어요. 악보 가사를 붙여넣어 비교할 수도 있어요."), 400
    return jsonify(score=score, **check.compare(text, score))


@app.post("/api/pc_check")
def pc_check():
    """방송 PC에 도착했는지: ProPresenter 네트워크로 라이브러리 이름만 읽는다."""
    addr = (request.json.get("addr") or load_settings().get("pc_api") or "").strip()
    if not re.fullmatch(r"[\w.\-]+:\d{2,5}", addr):
        return jsonify(error="방송 PC 주소를 「컴퓨터 주소:포트」로 적어 주세요. 예: 192.168.0.20:1025"), 400
    try:
        return jsonify(check.pc_arrived(addr, request.json.get("names") or []))
    except Exception as e:
        return jsonify(error=f"방송 PC에 연결하지 못했어요. PC와 ProPresenter가 켜져 있는지, 설정 → 네트워크가 켜져 있는지 봐 주세요. ({type(e).__name__})"), 502


def _export_ppt(svc, s, date, title, opt):
    """파워포인트 파일 하나. 같은 이름이 있으면 이전 것은 _보관으로."""
    try:
        from engine import ppt
    except ImportError:
        return jsonify(error="파워포인트를 만드는 부품(python-pptx)이 없어요. 프로그램을 껐다가 실행 파일로 다시 켜면 설치돼요."), 400
    groups, names = _file_names(svc, date, title)
    folder = os.path.join(DATA, "내보내기", _safe(f"{date} {title}"))
    os.makedirs(folder, exist_ok=True)
    path, keep = os.path.join(folder, _safe(f"{date} {title}") + ".pptx"), None
    if os.path.exists(path):
        keep = os.path.join(folder, "_보관", time.strftime("%y%m%d_%H%M%S"))
        os.makedirs(keep, exist_ok=True)
        shutil.move(path, keep)
    data, notes = [], []
    for nm, g in zip(names, groups):
        row = []
        for it in g:
            sl = layout.slides_for(it, s)
            if it.get("audio") and sl:   # 소리는 정해진 장(없으면 첫 장)에. 대기·마침 화면이면 되풀이
                src = _sound_path(it["audio"])
                if src:
                    at = next((x for x in sl if x.get("audio_here")), sl[0])
                    at["audio_file"], at["audio_loop"] = src, it.get("kind") == "cover"
                else:
                    notes.append(f"소리 파일을 찾지 못해 빠졌어요: {it['audio']}")
            row += sl
        data.append((nm, row))
    n = ppt.write(path, data, s["accent"], "image" if opt.get("text") == "image" else "text", opt.get("back") or "black", opt.get("blank") is not False, sources.find_ffmpeg())
    return jsonify(ok=True, ppt=True, folder=folder, library=path, library_name="", items=names, slides=n, playlist=None, playlist_skip="", backup=keep,
                   notes=notes)


def _export_bundles(svc, s, date, title):
    """항목마다 .probundle 하나(그림 포함). 어느 PC의 ProPresenter에서도 더블클릭·가져오기로 들어가고 경로 설정이 필요 없다."""
    folder = os.path.join(DATA, "내보내기", _safe(f"{date} {title}"), "ProPresenter 번들")
    media = os.path.join(DATA, "내보내기", "_그림")
    os.makedirs(folder, exist_ok=True)
    items, names = _file_names(svc, date, title)
    stamp = time.strftime("%y%m%d_%H%M%S")
    keep = os.path.join(folder, "_보관", stamp)
    total = 0
    for it, n in zip(items, names):
        path = os.path.join(folder, n + ".probundle")
        if os.path.exists(path):  # 지우지 않고 보관으로
            os.makedirs(keep, exist_ok=True)
            shutil.move(path, os.path.join(keep, n + ".probundle"))
        p, sl, used, _ = build_group(it, n, s, media, "", bundle=True)
        pro.write_bundle(path, p, media, used)
        total += len(sl)
    return jsonify(ok=True, folder=folder, library=folder, library_name="", items=names, slides=total, playlist=None,
                   playlist_skip="", bundle=True, backup=keep if os.path.isdir(keep) else None)


# ---------- 11/30 추가: 라이브러리 곡 찾기 · 교회 마크 · 소리 · 배경 영상 목록 · 표지 그림 · 룩 ----------
@app.get("/api/library/find")
def library_find():
    s = load_settings()
    return jsonify(library.find(os.path.expanduser(s["pp_folder"]), request.args.get("q", "")))


@app.post("/api/library/lyrics")
def library_lyrics():
    root = os.path.realpath(os.path.join(os.path.expanduser(load_settings()["pp_folder"]), "Libraries"))
    path = os.path.realpath(request.json.get("path", ""))
    if not path.startswith(root + os.sep) or not path.endswith(".pro") or not os.path.exists(path):
        return jsonify(error="라이브러리 안의 곡만 열 수 있어요"), 400
    return jsonify(library.lyrics(path))


@app.post("/api/logo")
def logo_upload():
    f = request.files.get("file")
    if not f:
        return jsonify(error="그림 파일을 골라 주세요"), 400
    from PIL import Image
    try:
        im = Image.open(f.stream).convert("RGBA")
    except OSError:
        return jsonify(error="그림 파일(PNG·JPG)만 넣을 수 있어요"), 400
    bbox = im.getchannel("A").getbbox()  # 투명한 가장자리는 잘라냄
    if bbox:
        im = im.crop(bbox)
    im.thumbnail((1200, 1200))
    os.makedirs(ASSETS, exist_ok=True)
    name = f"교회마크_{time.strftime('%y%m%d_%H%M%S')}.png"
    im.save(os.path.join(ASSETS, name))
    cur = load_settings(); cur["logo"] = name; cur["logo_size"] = list(im.size)
    with open(SETTINGS, "w", encoding="utf-8") as fp:
        json.dump(cur, fp, ensure_ascii=False, indent=2)
    return jsonify(logo=name)


@app.post("/api/pictures")
def picture_upload():
    """그림 장용 그림 → 1920×1080 png. PDF(파워포인트에서 PDF로 저장한 것)는 쪽마다 한 장. 화면 비율과 다르면(세로 사진 등) 같은 사진을 흐리게 깔고 가운데에 온전히(12/6 첨성대 사진 방식)."""
    f = request.files.get("file")
    if not f:
        return jsonify(error="그림 파일을 골라 주세요"), 400
    raw, stem = f.read(), _safe(os.path.splitext(os.path.basename(f.filename or "그림"))[0])[:40]
    if raw[:5] == b"%PDF-":
        import pypdfium2 as pdfium
        try:
            doc = pdfium.PdfDocument(raw)
        except pdfium.PdfiumError:
            return jsonify(error="PDF를 열지 못했어요"), 400
        out = []
        for i in range(min(len(doc), 60)):
            buf = io.BytesIO()
            doc[i].render(scale=1920 / doc[i].get_width()).to_pil().convert("RGB").save(buf, "PNG")
            out.append(_one_picture(buf.getvalue(), f"{stem} {i + 1}"))
        return jsonify(pics=out)
    if raw[:4] in (b"\xd0\xcf\x11\xe0", b"PK\x03\x04"):   # 악보 파워포인트(장마다 그림 한 장)
        from engine import score
        try:
            imgs = score.pages(raw)
        except score.Unreadable as e:
            return jsonify(error=str(e)), 400
        out = []
        for i, im in enumerate(imgs[:80], 1):
            buf = io.BytesIO(); im.save(buf, "PNG"); out.append(_one_picture(buf.getvalue(), f"{stem} {i}"))
        return jsonify(pics=out)
    d = _one_picture(raw, stem, request.form.get("white") == "1")
    return jsonify(d) if d else (jsonify(error="그림(JPG·PNG), PDF, 악보 파워포인트만 넣을 수 있어요"), 400)


def _one_picture(raw, stem, white=False):
    import hashlib
    from PIL import Image, ImageFilter, ImageOps
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    except OSError:
        return None
    W, H = 1920, 1080
    r = im.width / im.height
    if abs(r - W / H) / (W / H) < 0.03:
        out = im.resize((W, H), Image.LANCZOS)
        filled = False
    else:
        if white:   # 악보는 흰 바탕에
            out = Image.new("RGB", (W, H), "white")
        else:
            out = ImageOps.fit(im, (W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
            out = Image.blend(out, Image.new("RGB", (W, H), (0, 0, 0)), 0.35)
        fg = im.copy()
        fg.thumbnail((W, H), Image.LANCZOS)
        if fg.width < W and fg.height < H:  # 작은 그림은 화면 높이(또는 폭)에 맞춰 키움
            k = min(W / fg.width, H / fg.height)
            fg = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        out.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
        filled = True
    os.makedirs(PICS, exist_ok=True)
    name = f"pic_{hashlib.sha1(raw).hexdigest()[:10]}.png"  # 내용이 바뀌면 이름도 바뀜. 12/22 영문 이름 PNG로(방송실 PC에서 JPG·한글 이름이 검게 나옴, 12/13)
    out.save(os.path.join(PICS, name), "PNG")
    return {"name": name, "filled": filled, "caption": stem}


@app.get("/picture/<path:name>")
def picture_file(name):
    path = os.path.realpath(os.path.join(PICS, name))
    if not path.startswith(os.path.realpath(PICS) + os.sep) or not os.path.exists(path):
        abort(404)
    return send_file(path, max_age=3600)


@app.get("/logo.png")
def logo_png():
    name = load_settings().get("logo")
    path = os.path.join(ASSETS, name) if name else ""
    if not name or not os.path.exists(path):
        abort(404)
    return send_file(path, mimetype="image/png", max_age=0)


@app.route("/api/sounds", methods=["GET", "POST"])
def sounds():
    d = os.path.join(ASSETS, "소리")
    if request.method == "POST":
        f = request.files.get("file")
        if not f or os.path.splitext(f.filename or "")[1].lower() not in (".mp3", ".wav", ".m4a", ".aif", ".aiff"):
            return jsonify(error="mp3·wav·m4a 소리 파일을 골라 주세요"), 400
        os.makedirs(d, exist_ok=True)
        name = _safe(os.path.basename(f.filename))
        if os.path.exists(os.path.join(d, name)):  # 이름이 같으면 덮어쓰지 않고 시각을 붙임
            stem, ext = os.path.splitext(name)
            name = f"{stem}_{time.strftime('%H%M%S')}{ext}"
        f.save(os.path.join(d, name))
        return jsonify(name=name)
    return jsonify(sorted(x for x in os.listdir(d) if not x.startswith(".")) if os.path.isdir(d) else [])


@app.post("/api/backgrounds")
def background_upload():
    """가지고 있는 영상 넣기. 이름이 같으면 덮어쓰지 않고 시각을 붙인다."""
    f = request.files.get("file")
    stem, ext = os.path.splitext(os.path.basename((f.filename if f else "") or ""))
    if ext.lower() not in (".mp4", ".mov", ".m4v"):
        return jsonify(error="mp4·mov 영상을 골라 주세요."), 400
    os.makedirs(MOTION_DIR, exist_ok=True)
    name = _safe(stem) + ext.lower()
    if os.path.exists(os.path.join(MOTION_DIR, name)):
        name = f"{_safe(stem)}_{time.strftime('%y%m%d_%H%M%S')}{ext.lower()}"
    path = os.path.join(MOTION_DIR, name)
    f.save(path)
    ff, note = sources.find_ffmpeg(), ""
    if ff:
        info = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stderr
        if "Video:" not in info:
            os.replace(path, path + ".못읽음")
            return jsonify(error="영상이 아니거나 파일이 깨졌어요."), 400
        size = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", info)
        if size and abs(int(size[1]) / int(size[2]) - 16 / 9) > .03:
            note = f"영상을 넣었어요. 화면 비율이 16:9가 아니라({size[1]}×{size[2]}) 위아래나 옆이 비거나 잘릴 수 있어요"
    return jsonify(name=name, note=note)


@app.get("/api/backgrounds")
def backgrounds():
    d = MOTION_DIR
    out = []
    if os.path.isdir(d):
        for x in sorted(os.listdir(d), key=lambda n: -os.path.getmtime(os.path.join(d, n))):
            if x.lower().endswith((".mp4", ".mov", ".m4v")):
                out.append(x)
    return jsonify(out + [x for x in (weekly.videos() if local.ready else []) if x not in out])


def _video_path(name):
    """영상 이름 → 파일. 「church/y27_12/…」는 교회 디자인 영상, 그 밖은 data/배경영상."""
    if name.startswith("church/"):
        return church.full_path(name[7:])
    path = os.path.realpath(os.path.join(MOTION_DIR, name))
    if path.startswith(os.path.realpath(MOTION_DIR) + os.sep) and os.path.exists(path):
        return path
    return weekly.video_path(name) if local.ready else None


def _pic_path(name):
    path = os.path.realpath(os.path.join(PICS, name or ""))
    return path if path.startswith(os.path.realpath(PICS) + os.sep) and os.path.isfile(path) else None


def _sound_path(name):
    path = os.path.realpath(os.path.join(ASSETS, "소리", name or ""))
    return path if path.startswith(os.path.realpath(os.path.join(ASSETS, "소리")) + os.sep) and os.path.isfile(path) else None


def _logo_path():
    name = load_settings().get("logo")
    path = os.path.join(ASSETS, name) if name else ""
    return path if name and os.path.exists(path) else None


render.FIND.update(pic=_pic_path, video=_video_path, logo=_logo_path)


@app.get("/bgthumb/<path:name>")
def bg_thumb(name):
    """영상 한 장면(작은 그림). data/배경영상/_썸네일에 두고 다시 쓴다."""
    import hashlib
    path = _video_path(name)
    if not path:
        abort(404)
    d = os.path.join(MOTION_DIR, "_썸네일")
    out = os.path.join(d, hashlib.sha1(f"{name}{os.path.getsize(path)}".encode()).hexdigest()[:16] + ".jpg")
    if not os.path.exists(out):
        im = render.frame(path, sources.find_ffmpeg())
        if im is None:
            abort(404)
        os.makedirs(d, exist_ok=True)
        im.convert("RGB").resize((640, 360)).save(out, quality=85)
    return send_file(out, max_age=3600)


@app.get("/bgvideo/<path:name>")
def bg_video(name):
    path = _video_path(name)
    if not path:
        abort(404)
    return send_file(path, conditional=True)


@app.get("/page.png")
def page_png():
    kind = request.args.get("kind", "cover")
    style = request.args.get("style", "deep")
    accent = request.args.get("accent", DEFAULTS["accent"])
    if kind == "church":
        path = church.full_path(style)
        if not path:
            abort(404)
        return send_file(path, max_age=3600)
    from engine import screen
    if kind not in ("cover", "page", "screen") or (kind == "screen" and not screen.parse(style)) or not re.fullmatch(r"#?[0-9a-fA-F]{6}", accent) or (kind == "cover" and style not in pages.COVER_STYLES):
        abort(404)
    im = pages.draw(kind, style, "#" + accent.lstrip("#"))
    buf = io.BytesIO()
    im.convert("RGB").resize((960, 540)).save(buf, "JPEG", quality=88)
    buf.seek(0)
    return send_file(buf, mimetype="image/jpeg", max_age=3600)


@app.get("/api/looks")
def looks():
    """ProPresenter 네트워크(설정 → 네트워크 켬)에서 룩 목록을 읽어 설정에 저장. addr 예: 127.0.0.1:1025"""
    import urllib.request
    addr = (request.args.get("addr") or load_settings().get("pp_api") or "").strip()
    if not re.fullmatch(r"[\w.\-]+:\d{2,5}", addr):
        return jsonify(error="ProPresenter 주소를 「컴퓨터 주소:포트」로 적어 주세요. 예: 127.0.0.1:1025"), 400
    try:
        with urllib.request.urlopen(f"http://{addr}/v1/looks", timeout=4) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:  # 연결 안 됨·네트워크 꺼짐
        return jsonify(error=f"ProPresenter에 연결하지 못했어요 ({e}). ProPresenter 설정 → 네트워크가 켜져 있는지, 포트가 맞는지 확인해 주세요."), 502
    lst = [{"uuid": x["id"]["uuid"], "name": x["id"]["name"]} for x in data if x.get("id", {}).get("uuid")]
    cur = load_settings()
    cur["pp_api"] = addr
    cur["looks"] = {**cur.get("looks", {}), "list": lst}
    with open(SETTINGS, "w", encoding="utf-8") as fp:
        json.dump(cur, fp, ensure_ascii=False, indent=2)
    return jsonify(looks=lst)


# ---------- 배경 만들기(11/30): 브라우저가 장마다 그린 JPEG를 ffmpeg에 넣어 mp4로 ----------
import subprocess  # noqa: E402
import uuid  # noqa: E402

from engine import sources  # noqa: E402

MOTION_DIR = os.path.join(DATA, "배경영상")
MOTION_JOBS = {}


@app.get("/motion")
def motion_page():
    return render_template("motion.html")


@app.post("/api/motion/start")
def motion_start():
    b = request.json or {}
    ff = sources.find_ffmpeg()
    if not ff:
        return jsonify(error="ffmpeg가 없어요. ffmpeg를 설치하거나 pip install imageio-ffmpeg 를 해 주세요."), 400
    os.makedirs(MOTION_DIR, exist_ok=True)
    name = _safe(b.get("name") or "배경")
    out = os.path.join(MOTION_DIR, f"{name}_{time.strftime('%y%m%d_%H%M%S')}.mp4")
    fps = int(b.get("fps") or 30)
    proc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                             "-vf", "scale=in_range=full:out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                             "-color_range", "tv", "-movflags", "+faststart", out],
                            stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    job = uuid.uuid4().hex[:12]
    MOTION_JOBS[job] = dict(proc=proc, out=out, to_pp=bool(b.get("to_pp")), n=0)
    return jsonify(job=job)


@app.post("/api/motion/frame/<job>")
def motion_frame(job):
    j = MOTION_JOBS.get(job)
    if not j:
        return jsonify(error="작업이 없어요"), 404
    try:
        j["proc"].stdin.write(request.get_data())
        j["n"] += 1
    except (BrokenPipeError, OSError):
        err = j["proc"].stderr.read().decode("utf-8", "ignore")[-300:]
        MOTION_JOBS.pop(job, None)
        return jsonify(error=f"ffmpeg가 멈췄어요 {err}"), 500
    return jsonify(ok=True)


@app.post("/api/motion/finish/<job>")
def motion_finish(job):
    j = MOTION_JOBS.pop(job, None)
    if not j:
        return jsonify(error="작업이 없어요"), 404
    p = j["proc"]
    p.stdin.close()
    try:
        p.wait(timeout=600)
    except subprocess.TimeoutExpired:
        p.kill()
        return jsonify(error="영상 묶기가 너무 오래 걸려 멈췄어요"), 500
    if p.returncode != 0 or not os.path.exists(j["out"]):
        return jsonify(error=p.stderr.read().decode("utf-8", "ignore")[-300:] or "ffmpeg 실패"), 500
    pp_path = None
    if j["to_pp"]:  # ProPresenter 미디어 폴더(Media/Assets/CaptionStudio/배경영상)에도 — 이름에 시각이 붙어 덮어쓰지 않음
        root = os.path.expanduser(load_settings()["pp_folder"])
        if os.path.isdir(root):
            d = os.path.join(root, *pro.MEDIA_DIR.split("/"), "배경영상")
            os.makedirs(d, exist_ok=True)
            pp_path = os.path.join(d, os.path.basename(j["out"]))
            shutil.copy2(j["out"], pp_path)
    return jsonify(ok=True, path=j["out"], folder=os.path.dirname(j["out"]), pp_path=pp_path, frames=j["n"],
                   size_mb=round(os.path.getsize(j["out"]) / 1e6, 1))


@app.post("/api/reveal")
def reveal():
    path = request.json.get("path", "")
    if os.path.exists(path):
        if sys.platform == "darwin":
            os.system(f'open "{path}"')
        elif os.name == "nt":
            os.startfile(path)  # noqa
    return jsonify(ok=True)


if __name__ == "__main__":
    if "--open" in sys.argv:
        webbrowser.open(f"http://127.0.0.1:{PORT}")
    from waitress import serve
    print(f"자막 스튜디오: http://127.0.0.1:{PORT}")
    serve(app, host="127.0.0.1", port=PORT)
