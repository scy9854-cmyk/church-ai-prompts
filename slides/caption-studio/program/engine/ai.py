"""AI 연결 — 사용자가 이 컴퓨터에 직접 설치한 공식 프로그램을 불러 쓴다(선택 기능. 없어도 나머지는 다 된다).
- Claude Code(`claude -p`) · Codex CLI(`codex exec`) · Antigravity CLI(`agy -p`)
지키는 것(12/22 공식 문서 확인):
- 프로그램은 고치지도, 함께 넣어 나눠 주지도 않는다. 설치는 각 회사 홈페이지에서.
- 로그인은 각 프로그램의 로그인 명령이 연 브라우저에서 사용자가 자기 계정으로 한다. 토큰·비밀번호·API 키를 읽거나 저장하지 않는다.
- 로그인 방법을 막지 않는다(구독 계정, API 결제 계정, 환경변수의 키 모두 그 프로그램이 정한 대로).
- 쓰는 양은 각자 계정에서 빠진다. 한 계정을 여러 사람이 나눠 쓰지 않는다.
AI에는 그때 넣은 자료만 보내고, 빈 임시 폴더에서 읽기만 하게 부른다."""
import base64
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading

TIMEOUT_SEC = 420
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

PROVIDERS = {
    "claude": {"name": "Claude Code", "plan": "Claude 유료 요금제 또는 API 결제 계정", "site": "https://code.claude.com/docs/en/setup",
               "ways": [["", "Claude 계정으로 로그인"], ["console", "API 결제 계정으로 로그인"]]},
    "codex": {"name": "Codex CLI", "plan": "ChatGPT 계정 또는 OpenAI API 키", "site": "https://developers.openai.com/codex/cli",
              "ways": [["", "ChatGPT 계정으로 로그인"]]},
    "agy": {"name": "Antigravity CLI", "plan": "Google 계정", "site": "https://antigravity.google/product/antigravity-cli",
            "ways": [["", "Google 계정으로 로그인"]]},
}
OLD_NAMES = {"antigravity": "agy"}   # 예전 설정값


class NeedLogin(RuntimeError):
    pass


def _find(name):
    path = shutil.which(name)
    if path:
        return path
    home, local = os.path.expanduser("~"), os.environ.get("LOCALAPPDATA", "")
    pats = [os.path.join(home, ".local", "bin", name), f"/opt/homebrew/bin/{name}", f"/usr/local/bin/{name}",
            os.path.join(home, ".local", "bin", name + ".exe"), os.path.join(os.environ.get("APPDATA", ""), "npm", name + ".cmd")]
    if name == "agy":
        pats.append(os.path.join(local, "agy", "bin", "agy.exe"))
    if name == "claude":
        pats += [os.path.join(home, ".claude", "local", "claude"),
                 os.path.join(local, "Microsoft", "WinGet", "Packages", "Anthropic.ClaudeCode_*", "claude.exe"),
                 os.path.join(local, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude", "claude-code", "*", "*", "claude.exe")]
    for p in pats:
        found = glob.glob(p)
        if found:
            return max(found, key=os.path.getmtime)
    return None


def find_cli(provider="claude"):
    return _find(provider) if provider in PROVIDERS else None


def _env():
    """사용자의 환경을 그대로 물려준다(API 키로 쓰는 사람도 있음).
    다만 Claude 데스크톱 앱·Claude Code 안에서 이 프로그램을 켰을 때는, 그 앱이 자기용으로 넣은 값이 로그인을 깨뜨려 그것만 뺀다."""
    if "CLAUDECODE" not in os.environ and "CLAUDE_CODE_ENTRYPOINT" not in os.environ:
        return dict(os.environ)
    drop = ("ANTHROPIC_", "CLAUDE_CODE")
    return {k: v for k, v in os.environ.items() if not k.startswith(drop) and k not in ("CLAUDECODE", "CLAUDE_AGENT_SDK_VERSION")}


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_env(),
                          cwd=kw.pop("cwd", tempfile.gettempdir()), creationflags=NOWIN, **kw)


def status(provider="claude"):
    """{'provider','found','logged_in','plan'} — 화면에 보여 줄 연결 상태."""
    provider = OLD_NAMES.get(provider, provider)
    provider = provider if provider in PROVIDERS else "claude"
    base = {"provider": provider, "name": PROVIDERS[provider]["name"], "found": False, "logged_in": False}
    cli = find_cli(provider)
    if not cli:
        return base
    base["found"] = True
    try:
        if provider == "claude":
            d = json.loads(_run([cli, "auth", "status"], timeout=20).stdout or "{}")
            base.update(logged_in=bool(d.get("loggedIn")), plan=d.get("subscriptionType") or "")
        elif provider == "agy":
            base["logged_in"] = _run([cli, "login", "--status"], timeout=30).returncode == 0
        else:
            r = _run([cli, "login", "status"], timeout=20)
            txt = (r.stdout + r.stderr).strip()
            base.update(logged_in=r.returncode == 0 and "not logged" not in txt.lower(), plan=txt.splitlines()[0] if txt else "")
    except Exception:
        pass
    return base


# ---- 로그인: 로그인 명령을 뒤에서 띄우면 브라우저에 로그인 창이 열린다. 마치면 저절로 연결된다.
_login = {"proc": None, "out": "", "provider": None}


def _read_login(proc):
    for line in iter(proc.stdout.readline, ""):
        _login["out"] = (_login["out"] + line)[-4000:]


def start_login(provider="claude", way=""):
    provider = OLD_NAMES.get(provider, provider)
    if provider not in PROVIDERS:
        raise RuntimeError("알 수 없는 AI예요.")
    cli = find_cli(provider)
    if not cli:
        raise RuntimeError(f"{PROVIDERS[provider]['name']} 프로그램을 찾지 못했어요. 먼저 설치해 주세요.")
    p = _login["proc"]
    if p and p.poll() is None:
        if _login["provider"] == (provider, way):
            return
        p.terminate()
    cmd = [cli, "auth", "login"] + (["--console"] if way == "console" else []) if provider == "claude" else [cli, "login"]
    _login.update(out="", provider=(provider, way))
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", env=_env(), cwd=tempfile.gettempdir(), creationflags=NOWIN)
    _login["proc"] = p
    threading.Thread(target=_read_login, args=(p,), daemon=True).start()


def login_state():
    p, out = _login["proc"], _login["out"]
    url = re.findall(r"https://\S+", out)
    return {"provider": (_login["provider"] or [None])[0], "running": bool(p and p.poll() is None), "exit": None if not p else p.poll(),
            "url": url[-1] if url else "", "asks_code": bool(re.search(r"(?i)paste|code", out)),
            "tail": "\n".join(out.strip().splitlines()[-4:])}


def send_login_code(code):
    p = _login["proc"]
    if not (p and p.poll() is None):
        raise RuntimeError("로그인 창이 닫혔어요. 「로그인」을 다시 눌러 주세요.")
    p.stdin.write(code.strip() + "\n")
    p.stdin.flush()


def cancel_login():
    p = _login["proc"]
    if p and p.poll() is None:
        p.terminate()


# ---- 묻기. content: [{"type":"text","text"} | {"type":"image","name","data"} | {"type":"pdf","name","data"}]
def _login_error(msg):
    low = msg.lower()
    if any(k in low for k in ("authentic", "oauth", "not logged", "log in", "login", "unauthorized", "401")):
        raise NeedLogin("로그인이 필요하거나 만료됐어요. 「로그인」 버튼으로 다시 로그인한 뒤 「순서 만들기」를 눌러 주세요.")
    if "limit" in low or "quota" in low:
        raise RuntimeError("사용 한도에 걸렸어요. 잠시 뒤 다시 하거나 다른 AI를 골라 주세요. (" + msg[:120] + ")")


def _claude(system, schema, content):
    cli = find_cli("claude")
    blocks = []
    for b in content:
        if b["type"] == "text":
            blocks.append({"type": "text", "text": b["text"]})
        else:
            ext = os.path.splitext(b["name"])[1].lower()
            mt = "application/pdf" if b["type"] == "pdf" else {".png": "image/png", ".gif": "image/gif", ".webp": "image/webp"}.get(ext, "image/jpeg")
            blocks.append({"type": "document" if b["type"] == "pdf" else "image",
                           "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(b["data"]).decode()}})
    cmd = [cli, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
           "--system-prompt", system, "--json-schema", json.dumps(schema, ensure_ascii=False),
           "--model", os.environ.get("CAPTION_STUDIO_MODEL", "sonnet"), "--tools", "", "--strict-mcp-config",
           "--setting-sources", "", "--no-session-persistence"]
    msg = {"type": "user", "message": {"role": "user", "content": blocks}}
    proc = _run(cmd, input=json.dumps(msg, ensure_ascii=False) + "\n", timeout=TIMEOUT_SEC)
    result = None
    for line in proc.stdout.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "result":
            result = ev
    if result is None:
        tail = (proc.stderr or proc.stdout or "").strip()[-300:]
        _login_error(tail)
        raise RuntimeError("AI가 응답하지 않았어요. " + tail)
    if result.get("is_error"):
        msg = str(result.get("result") or result.get("subtype"))
        _login_error(msg)
        raise RuntimeError("AI 오류: " + msg[:300])
    out = result.get("structured_output")
    if out is None:
        out = _parse_json(result.get("result") or "")
    return out


def _strict(schema):
    """OpenAI 구조화 출력 규칙: 모든 객체에 additionalProperties=false, 모든 속성 required."""
    s = json.loads(json.dumps(schema))

    def walk(n):
        if isinstance(n, dict):
            if n.get("type") == "object" and "properties" in n:
                n["additionalProperties"] = False
                n["required"] = list(n["properties"])
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(s)
    return s


def _codex(system, schema, content):
    from . import sources
    cli = find_cli("codex")
    d = tempfile.mkdtemp(prefix="cs_codex_")
    try:
        texts, images = [system, ""], []
        for b in content:
            if b["type"] == "text":
                texts.append(b["text"])
                continue
            pages = sources.pdf_pages(b["data"]) if b["type"] == "pdf" else [b["data"]]
            for i, data in enumerate(pages, 1):
                ext = ".jpg" if b["type"] == "pdf" else (os.path.splitext(b["name"])[1].lower() or ".jpg")
                path = os.path.join(d, f"img{len(images) + 1:02d}{ext}")
                with open(path, "wb") as f:
                    f.write(data)
                images.append(path)
                texts.append(f"(첨부 그림 {len(images)}번 = {b['name']}" + (f" {i}쪽)" if b["type"] == "pdf" else ")"))
        sf, of = os.path.join(d, "schema.json"), os.path.join(d, "out.json")
        with open(sf, "w", encoding="utf-8") as f:
            json.dump(_strict(schema), f, ensure_ascii=False)
        cmd = [cli, "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "--output-schema", sf, "-o", of]
        for p in images:
            cmd += ["-i", p]
        cmd += ["--", "-"]  # 질문은 표준입력으로(길어도 됨). -i가 뒤 낱말을 먹지 않게 -- 로 끊음
        proc = _run(cmd, input="\n\n".join(texts), timeout=TIMEOUT_SEC, cwd=d)
        if not os.path.exists(of) or not open(of, encoding="utf-8").read().strip():
            tail = (proc.stderr or proc.stdout or "").strip()[-400:]
            _login_error(tail)
            raise RuntimeError("AI가 응답하지 않았어요. " + tail[-200:])
        return _parse_json(open(of, encoding="utf-8").read())
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _agy(system, schema, content):
    """Antigravity CLI: 자료를 새 임시 폴더에 파일로 두고 그 폴더 안에서 읽게 한다(명령줄 길이 제한·따옴표 문제 없음).
    작업 폴더 안 파일 읽기는 따로 허락 없이 되고, 그 밖의 일은 허락하지 않은 채로 둔다(모든 허락을 건너뛰는 옵션은 쓰지 않음).
    임시 폴더는 컴퓨터가 알아서 정리하는 자리(tempfile)에 만든다."""
    from . import sources
    cli = find_cli("agy")
    d = tempfile.mkdtemp(prefix="cs_agy_")
    texts, n = [], 0
    for b in content:
        if b["type"] == "text":
            texts.append(b["text"])
            continue
        for i, data in enumerate(sources.pdf_pages(b["data"]) if b["type"] == "pdf" else [b["data"]], 1):
            n += 1
            ext = ".jpg" if b["type"] == "pdf" else (os.path.splitext(b["name"])[1].lower() or ".jpg")
            with open(os.path.join(d, f"img{n:02d}{ext}"), "wb") as f:
                f.write(data)
            texts.append(f"(첨부 그림 img{n:02d}{ext} = {b['name']}" + (f" {i}쪽)" if b["type"] == "pdf" else ")"))
    with open(os.path.join(d, "materials.txt"), "w", encoding="utf-8") as f:
        f.write(system + "\n\n===== 자료 =====\n\n" + "\n\n".join(texts))
    with open(os.path.join(d, "schema.json"), "w", encoding="utf-8") as f:
        json.dump(_strict(schema), f, ensure_ascii=False)
    ask = ("Read materials.txt in the current folder" + (f" and look at all {n} image files (img01 ... img{n:02d})" if n else "")
           + ". Follow the instructions in materials.txt and answer in the given JSON schema. Do not change any file and do not run commands.")
    proc = _run([cli, "-p", ask, "--output-format", "json", "--json-schema", "schema.json", "--sandbox", "--print-timeout", f"{TIMEOUT_SEC // 60}m"],
                timeout=TIMEOUT_SEC + 30, cwd=d, stdin=subprocess.DEVNULL)
    out = None
    for line in reversed(proc.stdout.strip().splitlines()):
        try:
            out = json.loads(line)
            break
        except json.JSONDecodeError:
            continue
    if not isinstance(out, dict):
        tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        _login_error(tail)
        raise RuntimeError("AI가 응답하지 않았어요. " + (tail[-200:] or "Antigravity CLI를 최신 판으로 올려 보세요(agy update)."))
    if out.get("status") != "SUCCESS":
        msg = str(out.get("error") or out.get("status"))
        _login_error(msg)
        raise RuntimeError("AI 오류: " + msg[:300])
    return out["structured_output"] if isinstance(out.get("structured_output"), dict) else _parse_json(out.get("response") or "")


def _parse_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        a, b = text.find("{"), text.rfind("}")
        if a >= 0 and b > a:
            try:
                return json.loads(text[a:b + 1])
            except json.JSONDecodeError:
                pass
    raise RuntimeError("AI 결과를 읽지 못했어요. 다시 해 보세요.")


def run(system, schema, content, provider="claude"):
    """한 번 묻고 schema 모양의 dict를 받는다. 실패하면 RuntimeError(화면에 그대로 보여 줌)."""
    provider = OLD_NAMES.get(provider, provider)
    info = PROVIDERS.get(provider)
    if not info:
        raise RuntimeError("알 수 없는 AI예요.")
    if not find_cli(provider):
        raise RuntimeError(f"{info['name']} 프로그램을 찾지 못했어요. 설치: {info['site']}")
    try:
        return {"claude": _claude, "codex": _codex, "agy": _agy}[provider](system, schema, content)
    except subprocess.TimeoutExpired:
        raise RuntimeError("AI 응답이 너무 오래 걸려 멈췄어요. 자료를 줄여 다시 해 보세요.")
