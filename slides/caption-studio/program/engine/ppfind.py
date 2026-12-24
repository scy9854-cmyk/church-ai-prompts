"""ProPresenter 찾기 — 라이브러리 폴더 위치, 라이브러리 목록, 켜져 있는지. 읽기만 한다.
- 맥: ProPresenter 설정(com.renewedvision.propresenter.plist)의 applicationShowDirectory
- 윈도우: %APPDATA%\\RenewedVision\\ProPresenter 설정 파일에서 같은 값을 찾고, 없으면 문서·OneDrive 문서 폴더"""
import glob
import json
import os
import plistlib
import re
import subprocess
import sys


def _ok(p):
    return p and os.path.isdir(os.path.join(p, "Libraries"))


def _from_mac_prefs():
    f = os.path.expanduser("~/Library/Preferences/com.renewedvision.propresenter.plist")
    try:
        with open(f, "rb") as fh:
            v = plistlib.load(fh).get("applicationShowDirectory")
        return os.path.expanduser(v) if v else None
    except Exception:
        return None


def _from_win_prefs():
    base = os.path.join(os.environ.get("APPDATA", ""), "RenewedVision", "ProPresenter")
    for f in glob.glob(os.path.join(base, "**", "*"), recursive=True)[:400]:
        if not os.path.isfile(f) or os.path.getsize(f) > 2_000_000:
            continue
        try:
            t = open(f, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        m = re.search(r'"?(?:applicationShowDirectory|ShowDirectory|showDirectory)"?\s*[:=]\s*"([^"]+)"', t)
        if m:
            return m.group(1).replace("\\\\", "\\")
    return None


def candidates():
    home = os.path.expanduser("~")
    pref = _from_mac_prefs() if sys.platform == "darwin" else _from_win_prefs() if os.name == "nt" else None
    out = [(pref, "ProPresenter 설정에서 찾음")] if pref else []
    for c in (os.path.join(home, "Documents", "ProPresenter"), os.path.join(home, "OneDrive", "문서", "ProPresenter"),
              os.path.join(home, "OneDrive", "Documents", "ProPresenter")):
        out.append((c, "기본 위치"))
    return out


def detect():
    """(폴더, 어떻게 찾았는지) — Libraries 폴더가 있는 첫 후보. 없으면 (None, '')."""
    for p, how in candidates():
        if _ok(p):
            return p, how
    return None, ""


def libraries(root):
    d = os.path.join(root or "", "Libraries")
    if not os.path.isdir(d):
        return []
    return sorted(n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n)) and not n.startswith((".", "_")))


def running():
    """ProPresenter가 켜져 있는지(재생목록 파일은 켜져 있을 때 쓰면 ProPresenter가 덮어씀)."""
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ProPresenter.exe"], capture_output=True, text=True,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            return "ProPresenter.exe" in out
        return subprocess.run(["pgrep", "-x", "ProPresenter"], capture_output=True).returncode == 0
    except Exception:
        return False
