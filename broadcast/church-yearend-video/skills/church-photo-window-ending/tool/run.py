#!/usr/bin/env python3
"""사진 폴더와 church.json으로 교회 엔딩 영상을 만든다.

  python3 run.py church.json 사진폴더 --stills          먼저 여덟 순간만 그림으로 확인(1분 안팎)
  python3 run.py church.json 사진폴더 --preview         작은 화질로 전체 움직임 확인
  python3 run.py church.json 사진폴더                   1920x1080 완성본

필요한 것: 블렌더 5.0 이상(5.3에서 시험), ffmpeg, Python 3.9 이상, Pillow
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import layout  # noqa: E402

FPS = 30


def find_blender():
    cand = [os.environ.get("BLENDER"), shutil.which("blender"), "/Applications/Blender.app/Contents/MacOS/Blender"]
    cand += [str(p) for p in sorted(Path("C:/Program Files/Blender Foundation").glob("*/blender.exe"), reverse=True)] if os.name == "nt" else []
    for c in cand:
        if c and Path(c).exists():
            return c
    raise SystemExit("블렌더를 찾지 못했습니다. blender.org에서 설치하거나 BLENDER 환경변수에 실행 파일 자리를 적어 주세요.")


def main():
    a = argparse.ArgumentParser(description="교회 유리창 사진 엔딩 만들기")
    a.add_argument("config")
    a.add_argument("photos")
    a.add_argument("--out", default="out", help="결과를 넣을 폴더")
    a.add_argument("--stills", action="store_true", help="여덟 순간만 그림으로")
    a.add_argument("--preview", action="store_true", help="960x540 미리보기")
    a.add_argument("--jobs", type=int, default=3, help="동시에 돌릴 블렌더 수(컴퓨터가 버거우면 1)")
    o = a.parse_args()
    cfg, out = Path(o.config).resolve(), Path(o.out).resolve()
    work = out / "work"
    c = layout.load(cfg)
    n = round(c.get("timing", {}).get("length", 40.0) * FPS)
    subprocess.run([sys.executable, str(HERE / "photos.py"), str(cfg), o.photos, str(work)], check=True)
    pct, smp = (50, 12) if o.stills or o.preview else (100, 16)
    frames = out / ("stills" if o.stills else "preview_frames" if o.preview else "frames")
    if o.stills:
        shutil.rmtree(frames, ignore_errors=True)
        pick = [round(n * k) for k in (0, .10, .20, .30, .42, .55, .67, .96)]
        spans = [",".join(map(str, pick[j::o.jobs])) for j in range(o.jobs) if pick[j::o.jobs]]
    else:
        step = -(-n // (o.jobs * 4))                                # 짧게 나눠 차례로 맡긴다
        spans = [f"{i}:{min(n, i + step)}" for i in range(0, n, step)]
    blender, t0, run, todo = find_blender(), time.time(), [], list(spans)
    log = open(out / "blender.log", "w", encoding="utf-8")
    while todo or run:
        while todo and len(run) < o.jobs:
            run.append(subprocess.Popen([blender, "-b", "--python-exit-code", "1", "-P", str(HERE / "scene.py"), "--", str(cfg), str(work), str(frames), todo.pop(0), str(pct), str(smp)], stdout=log, stderr=log))
        time.sleep(.5)
        for p in [p for p in run if p.poll() is not None]:
            run.remove(p)
            if p.returncode:
                [q.terminate() for q in run]
                raise SystemExit(f"블렌더가 멈췄습니다. {out / 'blender.log'} 끝부분을 보세요.")
    print(f"그림 {len(list(frames.glob('f*.png')))}장, {round(time.time() - t0)}초")
    if o.stills:
        print("확인용 그림:", frames)
        return
    miss = [i for i in range(n) if not (frames / f"f{i:05d}.png").exists()]
    if miss:
        raise SystemExit(f"빠진 그림 {len(miss)}장: {miss[:10]} — 같은 명령을 다시 돌리면 남은 것만 뽑습니다.")
    mp4 = out / ("미리보기.mp4" if o.preview else "교회엔딩_1080p.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(frames / "f%05d.png"), "-frames:v", str(n),
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", "20" if o.preview else "14",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", str(mp4)], check=True)
    print("영상:", mp4, f"({n / FPS:.0f}초)")


if __name__ == "__main__":
    main()
