"""자료 꺼내기 — 예배 영상 파일과 PDF를 AI가 읽을 수 있는 글·그림으로 바꾼다.
- 영상 파일: 일정 간격으로 장면 그림을 뽑는다(ffmpeg가 있을 때). 화면에 뜬 자막·순서 이름으로 흐름을 읽게 한다.
- PDF: 쪽마다 그림으로(Codex처럼 PDF를 못 받는 AI용, pypdfium2)."""
import io
import json
import os
import re
import shutil
import subprocess
import tempfile

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}


def _ts(sec):
    sec = int(sec or 0)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


def _vtt_text(vtt, limit=45000):
    """자막(vtt) → 「분:초 글」 줄. 자동 자막의 겹치는 줄은 한 번만."""
    out, seen, cur = [], set(), None
    for line in vtt.splitlines():
        m = re.match(r"(\d+):(\d\d):(\d\d)\.\d+ -->", line) or re.match(r"(\d\d):(\d\d)\.\d+ -->", line)
        if m:
            g = [int(x) for x in m.groups()]
            cur = g[0] * 3600 + g[1] * 60 + g[2] if len(g) == 3 else g[0] * 60 + g[1]
            continue
        t = re.sub(r"<[^>]+>", "", line).strip()
        if not t or t == "WEBVTT" or t.startswith(("Kind:", "Language:", "NOTE")) or t in seen:
            continue
        seen.add(t)
        out.append(f"{_ts(cur)} {t}")
    text = "\n".join(out)
    return text if len(text) <= limit else text[:limit] + "\n…(뒤는 줄임)"


def youtube(url):
    """공개판에는 유튜브 링크 읽기를 넣지 않았다."""
    raise RuntimeError("이 판은 유튜브 링크를 읽지 않아요. 우리 예배 영상 파일이나 주보를 넣어 주세요.")


def find_ffmpeg():
    p = shutil.which("ffmpeg")
    if p:
        return p
    for c in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if os.path.exists(c):
            return c
    try:  # pip의 imageio-ffmpeg가 있으면 그것을
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def video_frames(name, data, max_frames=36):
    """영상 파일 → [(「분:초」, png 바이트)] 고르게 뽑은 장면."""
    ff = find_ffmpeg()
    if not ff:
        raise RuntimeError("영상 파일을 읽으려면 ffmpeg가 필요해요.")
    d = tempfile.mkdtemp(prefix="cs_video_")
    src = os.path.join(d, "in" + os.path.splitext(name)[1].lower())
    with open(src, "wb") as f:
        f.write(data)
    dur = 0.0
    probe = subprocess.run([ff, "-i", src], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = re.search(r"Duration: (\d+):(\d\d):(\d\d)", probe.stderr)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    step = max(10, (dur or 600) / max_frames)
    subprocess.run([ff, "-loglevel", "error", "-i", src, "-vf", f"fps=1/{step:.2f},scale=768:-2", "-frames:v", str(max_frames),
                    os.path.join(d, "f%03d.jpg")], check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = []
    for i, fn in enumerate(sorted(x for x in os.listdir(d) if x.startswith("f"))):
        with open(os.path.join(d, fn), "rb") as f:
            out.append((_ts(i * step), f.read()))
    shutil.rmtree(d, ignore_errors=True)
    if not out:
        raise RuntimeError("영상에서 장면을 뽑지 못했어요.")
    return out


def pdf_pages(data, max_pages=12):
    """PDF → 쪽마다 png 바이트."""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(data)
    out = []
    for i in range(min(len(doc), max_pages)):
        im = doc[i].render(scale=1.6).to_pil()
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=85)
        out.append(buf.getvalue())
    return out
