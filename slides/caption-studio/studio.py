#!/usr/bin/env python3
"""자막 스튜디오를 클로드 코드 세션이 부를 때 쓰는 도구. 처음 한 번은 bash setup.sh.

  ./studio start | stop                 켠다 · 끈다
  ./studio test                         지어낸 교회 자막으로 되는지 시험(프로프리젠터 폴더에는 쓰지 않음)
  ./studio status                       켜져 있는지 · 교회 설정 · 프로프리젠터 폴더
  ./studio designs                      자막바 모양 12가지를 번호 붙인 그림 한 장으로
  ./studio colors                       고른 모양에 색 10가지를 입힌 그림 한 장으로
  ./studio set church=새빛교회 accent=#2b63f0 bar_style=noble
  ./studio preview 이번주/예배.json      점검 결과 + 예배 전체를 그림 한 장으로(휴대폰 확인용)
  ./studio save 이번주/예배.json --to pp|bundle|folder|ppt [--overwrite]

쓰던 자막 디자인을 그대로 쓸 때(글자만 바꿈)
  ./studio learn <자막 파일이나 폴더> …   쓰던 .pro·.probundle을 「본」으로 읽어 목록과 그림으로
  ./studio frames <예배 영상 파일> [초]   방송에서 자막 자리가 바뀐 순간을 시각과 함께 그림으로(기본 10초마다)
  ./studio make 이번주/자막.json [--to pp|folder] [--overwrite]   본에서 글자만 바꿔 만들기(--to가 없으면 그림만)
  쓰던 예배 PPT도 됨: learn에 .pptx를 주고, 자막.json의 from에 그 이름을 적어 make --to folder
  ./studio same <자막> <자막>            두 자막을 맞대어 글이 다른 장 보기
"""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.environ.get("CAPTION_STUDIO_DIR") or os.path.join(HERE, "program")
RUN = os.path.join(PROGRAM, "server.run")   # 이 폴더가 켠 프로그램의 「번호 자리」. 다른 폴더의 자막 스튜디오를 건드리지 않으려고 둔다
try:
    with open(RUN) as f:
        PID, PORT = map(int, f.read().split())
except (OSError, ValueError):
    PID, PORT = 0, 0
KEYS = ("church", "accent", "font", "bar_style", "library", "pp_folder", "playlist_folder", "bar_motion", "logo")


def call(path, body=None, method=None, wait=300):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data, headers={"Content-Type": "application/json"}, method=method or ("POST" if data else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=wait) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            out = json.loads(e.read().decode("utf-8"))
        except ValueError:
            out = {}
        return {**out, "http": e.code}


def alive():
    """이 폴더가 켠 프로그램이 살아 있는지. 같은 자리를 쓰는 다른 프로그램은 우리 것으로 보지 않는다."""
    try:
        if not PID:
            return False
        os.kill(PID, 0)
        call("/api/settings", wait=3)
        return True
    except (urllib.error.URLError, OSError):
        return False


def taken(port):
    with socket.socket() as k:
        return k.connect_ex(("127.0.0.1", port)) == 0


def need():
    if not alive():
        sys.exit("자막 스튜디오가 꺼져 있습니다. 먼저: ./studio start")


def start():
    global PID, PORT
    if alive():
        print(f"이미 켜져 있습니다: http://127.0.0.1:{PORT}")
        return
    first = int(os.environ.get("CAPTION_STUDIO_PORT", 5070))
    PORT = next((n for n in range(first, first + 20) if not taken(n)), None) or sys.exit("빈 자리가 없습니다. 맥을 껐다 켠 뒤 다시 해 주세요.")
    log = open(os.path.join(PROGRAM, "server.log"), "a", encoding="utf-8")
    PID = subprocess.Popen([sys.executable, "app.py"], cwd=PROGRAM, stdout=log, stderr=log, start_new_session=True, env=dict(os.environ, CAPTION_STUDIO_PORT=str(PORT))).pid
    with open(RUN, "w") as f:
        f.write(f"{PID} {PORT}")
    for _ in range(40):
        time.sleep(0.5)
        if alive():
            print(f"켰습니다: http://127.0.0.1:{PORT}")
            return
    sys.exit("켜지지 않았습니다. program/server.log 마지막 줄을 확인하세요.")


def stop():
    if not alive():
        print("이미 꺼져 있습니다.")
        return
    os.kill(PID, signal.SIGTERM)
    print("껐습니다.")


def test():
    """설치가 제대로 됐는지 끝까지 한 번 해 본다: 켜기 → 글꼴 → 자막 그리기 → 파일로 묶기 → 다시 열어 세기."""
    ok, see = [], []

    def good(t):
        ok.append(t)
        print("✅", t)

    def look(t):
        see.append(t)
        print("⚠️ ", t)

    if alive():   # 방금 넣은 글꼴을 읽도록 껐다 켠다
        stop()
        time.sleep(1)
    start()
    good("프로그램이 켜집니다(이 맥 안에서만 열립니다)")
    d = call("/api/settings")
    have = [f for f in d["fonts"] if f["installed"]]
    if not have:
        sys.exit("❌ 쓸 수 있는 글꼴이 없습니다. bash setup.sh를 다시 해 주세요.\n결과: 멈춤")
    font = next((f for f in have if f["key"] == d["settings"]["font"]), have[0])
    call("/api/settings", {"font": font["key"]}, "PUT")
    good(f"글꼴: {font['name']}")
    svc = load(os.path.join(HERE, "예시", "시험_예배.json"))
    bad = [i for i in call("/api/preflight", {"service": svc}).get("issues", []) if i["level"] == "bad"]
    r = call("/api/export", {"service": svc, "mode": "bundle"})
    if bad or not r.get("ok"):
        sys.exit(f"❌ 견본 자막을 만들지 못했습니다: {bad or r}\n결과: 멈춤")
    good(f"견본 자막 {r['slides']}장을 만들었습니다")
    sample = os.path.join(HERE, "시험_열어보기.probundle")
    shutil.copy(os.path.join(r["folder"], r["items"][0] + ".probundle"), sample)
    sys.path.insert(0, PROGRAM)
    from engine import pro
    doc = pro.presentation_pb2.Presentation()
    with zipfile.ZipFile(sample) as z:
        doc.ParseFromString(z.read(next(n for n in z.namelist() if n.endswith(".pro"))))
    n = sum(c.name != "빈 화면" for c in doc.cues)   # 마지막 빈 화면 한 장은 프로그램이 일부러 넣는다
    if n != r["slides"]:
        sys.exit(f"❌ 파일을 다시 열었더니 {n}장입니다(만든 것은 {r['slides']}장).\n결과: 멈춤")
    good(f"프로프리젠터 파일로 묶고 다시 읽었습니다: {n}장 그대로")
    pp = call("/api/pp")
    if pp["found"]:
        call("/api/settings", {"pp_folder": pp["folder"]}, "PUT")
        good(f"프로프리젠터 자료 폴더: {pp['folder']}")
    else:
        look("프로프리젠터 자료 폴더를 찾지 못했습니다. 프로프리젠터를 한 번 켠 뒤 다시 보거나, 위치를 물어 ./studio set pp_folder=<위치>")
    designs()
    print(f"\n결과: 통과 {len(ok)} · 볼 것 {len(see)}")
    print("사람이 해 볼 것: 시험_열어보기.probundle을 프로프리젠터에서 더블클릭 → 자막 다섯 장이 보이면 됩니다.")
    if not os.path.exists(os.path.join(HERE, "설정.md")):
        print("다음: SKILL.md 「0-2. 우리 교회는 어느 쪽인가」의 네 가지를 보여 주고 번호를 묻습니다.")


def status():
    need()
    d, pp = call("/api/settings"), call("/api/pp")
    s = d["settings"]
    print(f"켜져 있음: http://127.0.0.1:{PORT}")
    for k in KEYS:
        print(f"  {k}: {s.get(k)}")
    print("  고를 수 있는 자막바:", ", ".join(f"{k}({v})" for k, v in d["bar_styles"].items()))
    print("  고를 수 있는 글꼴:", ", ".join(f"{f['key']}({f['name']}, {'설치됨' if f['installed'] else '설치 안 됨'})" for f in d["fonts"]))
    if not any(f["installed"] for f in d["fonts"]):
        print("  ⚠ 쓸 수 있는 글꼴이 하나도 없습니다. bash setup.sh를 다시 해 주세요.")
    print("프로프리젠터 폴더:", pp["folder"], "/ 찾음" if pp["found"] else "/ 못 찾음(설정 pp_folder에 적기)")
    print("라이브러리:", ", ".join(map(str, pp["libraries"])) or "-", "| 프로프리젠터 켜짐:", "예" if pp["running"] else "아니오")


def picture(service):
    r = call("/api/overview", {"service": service})
    if not r.get("files"):
        sys.exit(f"그림을 만들지 못했습니다: {r}")
    return r


def designs(color=False):
    """모양 고르기(또는 고른 모양으로 색 고르기) 그림. 지금 폴더에 저장한다."""
    need()
    c = call("/api/settings")["settings"]
    out = os.path.abspath("디자인_색고르기.jpg" if color else "디자인_모양고르기.jpg")
    cmd = [sys.executable, os.path.join(HERE, "design_sheet.py"), PROGRAM, out, c["font"], c["accent"]] + ([c["bar_style"]] if color else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout.strip() if r.returncode == 0 else f"그림을 만들지 못했습니다: {r.stderr[-400:]}")


def settings(pairs):
    need()
    new = {}
    for p in pairs:
        k, _, v = p.partition("=")
        if k not in KEYS:
            sys.exit(f"모르는 설정입니다: {k} (쓸 수 있는 것: {', '.join(KEYS)})")
        new[k] = v == "true" if k == "bar_motion" else v
    s = call("/api/settings", new, "PUT")["settings"]
    print("바꿈:", {k: s[k] for k in new})


def load(path):
    with open(path, encoding="utf-8") as f:
        svc = json.load(f)
    for x in svc.get("items", []):
        x.setdefault("enabled", True)
    if not svc.get("items"):
        sys.exit("항목이 하나도 없습니다.")
    return svc


def keep(svc):
    """화면(브라우저)에서도 열어 고칠 수 있게 저장해 둔다."""
    name = f"{svc.get('date', '').replace('-', '')[2:]} {svc.get('title') or '예배'}".strip()
    call("/api/services/" + urllib.parse.quote(name), svc, "PUT")
    return name


def preview(path):
    need()
    svc = load(path)
    name, r = keep(svc), call("/api/preflight", {"service": svc})
    print("예배:", name, "| 항목", len(r.get("names", [])))
    print("점검:", "고칠 것 없음" if not r.get("issues") else "")
    for i in r.get("issues", []):
        print(f"  [{'고칠 것' if i['level'] == 'bad' else '볼 것'}] {i.get('title') or ''} {i['text']}")
    pic = picture(svc)
    print("자막:", pic["slides"], "장")
    print("전체 그림:", *pic["files"], sep="\n  ")


def save(path, to, overwrite):
    need()
    root = os.path.expanduser(call("/api/settings")["settings"]["pp_folder"])
    if to == "pp" and not os.path.isdir(os.path.join(root, "Libraries")):
        sys.exit(f"프로프리젠터 폴더가 아닙니다: {root}\n프로프리젠터를 한 번 켠 뒤 다시 하거나, 위치를 물어 ./studio set pp_folder=<위치>")
    svc = load(path)
    keep(svc)
    r = call("/api/export", {"service": svc, "mode": {"pp": "direct"}.get(to, to), "overwrite": overwrite})
    if r.get("conflict"):
        print("같은 이름의 자막이 이미 있습니다. 사람에게 물어본 뒤 --overwrite를 붙이세요(전 것은 지우지 않고 _보관으로 옮깁니다).")
        print("  " + "\n  ".join(r["conflict"]))
        sys.exit(2)
    if not r.get("ok"):
        sys.exit(f"저장하지 못했습니다: {r.get('error') or r}")
    print("저장함:", r.get("library") or r.get("folder"))
    print("항목", len(r.get("items", [])), "개 · 슬라이드", r.get("slides"), "장")
    for k in ("checked", "playlist", "playlist_skip", "backup"):
        if r.get(k):
            print(f"  {k}: {r[k]}")
    for n in r.get("notes", []):
        print("  볼 것:", n)


def _from_ppt(path):
    with open(path, encoding="utf-8") as f:
        return str(json.load(f).get("from", "")).lower().endswith(".pptx")


def ppt(cmd, a):
    """쓰던 예배 PPT에서 글자만 바꾸기(프로프리젠터가 없어도 됨)"""
    import reuse
    import reuse_ppt
    try:
        if cmd == "learn":
            reuse_ppt.learn(a[1:])
        else:
            where = a[a.index("--to") + 1] if "--to" in a else "preview"
            if where not in ("folder", "preview"):
                sys.exit("쓰던 PPT에서 만든 것은 --to folder로 저장합니다.")
            reuse_ppt.make(a[1], where, "--overwrite" in a, next(filter(None, map(reuse.fonts.font_file, reuse.fonts.FONTS)), None))
    except ValueError as e:
        sys.exit(f"❌ {e}")


if __name__ == "__main__":
    a = sys.argv[1:]
    cmd = a[0] if a else ""
    if cmd == "start":
        start()
    elif cmd == "stop":
        stop()
    elif cmd == "test":
        test()
    elif cmd == "status":
        status()
    elif cmd in ("designs", "colors"):
        designs(cmd == "colors")
    elif cmd == "set" and len(a) > 1:
        settings(a[1:])
    elif cmd == "preview" and len(a) == 2:
        preview(a[1])
    elif cmd == "save" and len(a) >= 2:
        where = a[a.index("--to") + 1] if "--to" in a else ""
        if where not in ("pp", "bundle", "folder", "ppt"):
            sys.exit("어디에 저장할지 적어 주세요: --to pp | bundle | folder | ppt")
        save(a[1], where, "--overwrite" in a)
    elif len(a) > 1 and (cmd == "learn" and all(x.lower().endswith(".pptx") for x in a[1:]) or cmd == "make" and _from_ppt(a[1])):
        ppt(cmd, a)
    elif cmd in ("learn", "make", "same", "frames") and len(a) > 1:
        import reuse
        if cmd == "same" and len(a) == 3:
            reuse.same(a[1], a[2])
        elif cmd == "frames":
            reuse.frames(a[1], int(a[2]) if len(a) > 2 else 10)
        else:
            need()
            conf = call("/api/settings")["settings"]
            if cmd == "learn":
                reuse.learn(a[1:], os.path.expanduser(conf["pp_folder"]))
            else:
                where = a[a.index("--to") + 1] if "--to" in a else "preview"
                if where not in ("pp", "folder", "preview"):
                    sys.exit("어디에 저장할지 적어 주세요: --to pp | folder")
                reuse.make(a[1], where, "--overwrite" in a, conf)
    else:
        print(__doc__)
