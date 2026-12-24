#!/bin/bash
# 자막 스튜디오 처음 세팅(맥). 여러 번 해도 됩니다.
#   1. 이 맥 살펴보기   2. 필요한 것 받기   3. 시험
# 모두 이 폴더 안에만 둡니다. 폴더 밖에 넣는 것은 하나뿐입니다:
#   나눔스퀘어 글꼴이 없으면 무료 글꼴 프리텐다드 Bold 한 개를 ~/Library/Fonts에 넣습니다(프로프리젠터가 읽어야 해서).
# 관리자 비밀번호를 묻지 않고, 프로프리젠터 폴더에는 아무것도 쓰지 않습니다.
cd "$(dirname "$0")" || exit 1
stop() { echo "❌ $1"; echo "결과: 멈춤"; exit 1; }
[ "$(uname -s)" = Darwin ] || stop "맥에서만 시험했습니다. 윈도우는 program/README.md를 보세요."

echo "── 1. 이 맥 살펴보기"
OS=$(sw_vers -productVersion); echo "✅ macOS $OS ($(uname -m))"
APP=$(ls -d /Applications/ProPresenter*.app "$HOME"/Applications/ProPresenter*.app 2>/dev/null | head -1)
if [ -n "$APP" ]; then
  V=$(defaults read "$APP/Contents/Info" CFBundleShortVersionString 2>/dev/null)
  echo "✅ 프로프리젠터 $V"
  case "$V" in 18.[0-4]|18.[0-4].*) [ "${OS%%.*}" -ge 26 ] && echo "⚠️  제작사가 18.0~18.4는 macOS 26부터 켜질 때 꺼진다고 알리고 있습니다. 켜지는지 먼저 보세요." ;; esac
else
  echo "⚠️  프로프리젠터가 응용 프로그램 폴더에 없습니다. 자막은 만들 수 있고, 여는 시험은 프로프리젠터가 있는 컴퓨터에서 합니다."
fi

echo "── 2. 필요한 것 받기"
VP=program/.venv/bin/python
if ! "$VP" -c "import sys" 2>/dev/null; then
  PY=""
  if [ -z "$CAPTION_STUDIO_OWN_PYTHON" ]; then   # 이 맥에 있는 파이썬 먼저(3.10~3.14). 그냥 python3은 새 맥에서 설치 창을 띄워 부르지 않는다
    for p in python3.13 python3.12 python3.14 python3.11 python3.10; do
      c=$(PATH="$PATH:/opt/homebrew/bin:/usr/local/bin" command -v $p) && "$c" -c "import venv, ensurepip" 2>/dev/null && PY=$c && break
    done
  fi
  if [ -z "$PY" ]; then   # 없으면 이 폴더 안에만 한 벌 받는다(astral-sh/python-build-standalone)
    if [ "$(uname -m)" = arm64 ]; then A=aarch64; SUM=d48c41b0e03bb060c3a87e18b00e4b1947671fb0286fa6c9066e1637f40c82c8
    else A=x86_64; SUM=f42a1c210e73a27dcbecb5bafc0ef6733b5d9f2606c73fc714ecef3e3428cfc0; fi
    echo "   파이썬이 없어 이 폴더 안에 받습니다(약 23MB)."
    mkdir -p .tools
    curl -fsSL --retry 3 -o .tools/python.tgz "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.13.18%2B20261215-$A-apple-darwin-install_only_stripped.tar.gz" || stop "파이썬을 받지 못했습니다. 인터넷 연결을 확인하고 다시 해 주세요."
    [ "$(shasum -a 256 .tools/python.tgz | cut -d' ' -f1)" = "$SUM" ] || stop "받은 파이썬 파일이 원본과 다릅니다. 지우고 다시 해 주세요: .tools/python.tgz"
    tar -xzf .tools/python.tgz -C .tools && rm .tools/python.tgz
    PY=$PWD/.tools/python/bin/python3
  fi
  "$PY" -m venv --clear program/.venv || stop "파이썬 준비를 못 했습니다($PY)."
fi
echo "✅ 파이썬 $("$VP" -c 'import platform; print(platform.python_version())')"
if ! cmp -s program/requirements.txt program/.venv/ok.txt; then
  "$VP" -m pip install -q --disable-pip-version-check -r program/requirements.txt || stop "프로그램에 필요한 것을 받지 못했습니다. 인터넷 연결을 확인하고 다시 해 주세요."
  cp program/requirements.txt program/.venv/ok.txt
fi
echo "✅ 자막 스튜디오 설치(이 폴더 안에만)"
if ! ls "$HOME"/Library/Fonts/NanumSquareEB.ttf /Library/Fonts/NanumSquareEB.ttf 2>/dev/null | grep -q . && [ ! -f "$HOME/Library/Fonts/Pretendard-Bold.otf" ]; then
  mkdir -p "$HOME/Library/Fonts" && cp fonts/Pretendard-Bold.otf "$HOME/Library/Fonts/" && echo "✅ 글꼴 프리텐다드 Bold를 넣었습니다"
fi

echo "── 3. 시험"
exec "$VP" studio.py test
