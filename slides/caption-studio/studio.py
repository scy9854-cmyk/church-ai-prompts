#!/usr/bin/env python3
"""자막 스튜디오를 클로드 코드 세션이 부를 때 쓰는 도구(파이썬 기본 기능만 씀).

  python3 studio.py install                     처음 한 번: 필요한 것을 program/.venv 안에만 설치(파이썬 3.10 이상이 있어야 함)
  python3 studio.py start                       꺼져 있으면 켠다
  python3 studio.py status                      켜져 있는지 · 교회 설정 · 프로프리젠터 폴더
  python3 studio.py designs                     자막바 모양 12가지를 번호 붙인 그림 한 장으로
  python3 studio.py colors                      고른 모양에 색 10가지를 입힌 그림 한 장으로
  python3 studio.py set church=새빛교회 accent=#2b63f0 bar_style=noble
  python3 studio.py preview 이번주/예배.json     점검 결과 + 예배 전체를 그림 한 장으로(휴대폰 확인용)
  python3 studio.py save 이번주/예배.json --to pp|bundle|folder|ppt [--overwrite]
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.environ.get("CAPTION_STUDIO_DIR") or os.path.join(HERE, "program")
PORT = os.environ.get("CAPTION_STUDIO_PORT", "5070")
BASE = f"http://127.0.0.1:{PORT}"
KEYS = ("church", "accent", "font", "bar_style", "library", "pp_folder", "playlist_folder", "bar_motion", "logo")


def call(path, body=None, method=None, wait=300):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"}, method=method or ("POST" if data else "GET"))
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
    try:
        call("/api/settings", wait=3)
        return True
    except (urllib.error.URLError, OSError):
        return False


def need():
    if not alive():
        sys.exit("자막 스튜디오가 꺼져 있습니다. 먼저: python3 studio.py start")


def python():
    """program을 설치할 때 생긴 파이썬."""
    return next((p for p in (os.path.join(PROGRAM, ".venv", "bin", "python"), os.path.join(PROGRAM, ".venv", "Scripts", "python.exe")) if os.path.exists(p)), None)


def install():
    """run.command가 하는 일과 같다: program 안에 .venv를 만들고 requirements.txt를 설치한다."""
    if python():
        print("이미 설치되어 있습니다.")
        return
    names = ["python3.14", "python3.13", "python3.12", "python3.11", "python3.10", "/opt/homebrew/bin/python3", "/usr/local/bin/python3", "python3", "python"]
    test = "import sys; sys.exit(sys.version_info < (3, 10))"
    found = next((p for p in map(shutil.which, names) if p and subprocess.run([p, "-c", test], capture_output=True).returncode == 0), None)
    if not found:
        sys.exit("파이썬 3.10 이상이 없습니다. https://www.python.org/downloads/ 에서 받아 설치한 뒤 다시 해 주세요.")
    print("설치하는 중입니다. 1~2분 걸립니다.")
    subprocess.run([found, "-m", "venv", os.path.join(PROGRAM, ".venv")], check=True)
    req = os.path.join(PROGRAM, "requirements.txt")
    subprocess.run([python(), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", req], check=True)
    shutil.copy(req, os.path.join(PROGRAM, ".venv", "ok.txt"))
    print("설치했습니다. 이제: python3 studio.py start")


def start():
    if alive():
        print("이미 켜져 있습니다:", BASE)
        return
    py = python()
    if not py:
        sys.exit("아직 설치하지 않았습니다. 먼저: python3 studio.py install (또는 program 폴더의 run.command를 엽니다)")
    log = open(os.path.join(PROGRAM, "server.log"), "a", encoding="utf-8")
    subprocess.Popen([py, "app.py"], cwd=PROGRAM, stdout=log, stderr=log, start_new_session=True)
    for _ in range(40):
        time.sleep(0.5)
        if alive():
            print("켰습니다:", BASE)
            return
    sys.exit("켜지지 않았습니다. program/server.log 마지막 줄을 확인하세요.")


def status():
    need()
    d, pp = call("/api/settings"), call("/api/pp")
    s = d["settings"]
    print("켜져 있음:", BASE)
    for k in KEYS:
        print(f"  {k}: {s.get(k)}")
    print("  고를 수 있는 자막바:", ", ".join(f"{k}({v})" for k, v in d["bar_styles"].items()))
    print("  고를 수 있는 글꼴:", ", ".join(f"{f['key']}({f['name']}, {'설치됨' if f['installed'] else '설치 안 됨'})" for f in d["fonts"]))
    if not any(f["installed"] for f in d["fonts"]):
        print("  ⚠ 쓸 수 있는 글꼴이 하나도 없습니다. 나눔스퀘어를 먼저 설치해야 합니다(README의 「설치」).")
    print("프로프리젠터 폴더:", pp["folder"], "/ 찾음" if pp["found"] else "/ 못 찾음(설정 pp_folder에 적기)")
    print("라이브러리:", ", ".join(map(str, pp["libraries"])) or "-", "| 프로프리젠터 켜짐:", "예" if pp["running"] else "아니오")


def picture(service):
    r = call("/api/overview", {"service": service})
    if not r.get("files"):
        sys.exit(f"그림을 만들지 못했습니다: {r}")
    return r["files"]


def designs(color=False):
    """모양 고르기(또는 고른 모양으로 색 고르기) 그림. 지금 폴더에 저장한다."""
    need()
    c = call("/api/settings")["settings"]
    out = os.path.abspath("디자인_색고르기.jpg" if color else "디자인_모양고르기.jpg")
    cmd = [python() or sys.executable, os.path.join(HERE, "design_sheet.py"), PROGRAM, out, c["font"], c["accent"]] + ([c["bar_style"]] if color else [])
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
        print(f"  [{'고칠 것' if i['level'] == 'error' else '볼 것'}] {i.get('title') or ''} {i['text']}")
    print("전체 그림:", *picture(svc), sep="\n  ")


def save(path, to, overwrite):
    need()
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


if __name__ == "__main__":
    a = sys.argv[1:]
    cmd = a[0] if a else ""
    if cmd == "install":
        install()
    elif cmd == "start":
        start()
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
    else:
        print(__doc__)
