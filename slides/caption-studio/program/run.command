#!/bin/bash
# 자막 스튜디오 시작(맥). 이 컴퓨터에서만 열림: http://127.0.0.1:5070
cd "$(dirname "$0")" || exit 1
PY=""
for p in python3.14 python3.13 python3.12 python3.11 python3.10 /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  c=$(command -v "$p") && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null && PY="$c" && break
done
if [ ! -x .venv/bin/python ]; then
  if [ -z "$PY" ]; then
    echo "파이썬 3.10 이상이 없습니다. https://www.python.org/downloads/ 에서 설치한 뒤 다시 열어 주세요."
    read -r -p "엔터를 누르면 닫힙니다."; exit 1
  fi
  echo "처음 한 번 필요한 것을 설치합니다. 1~2분 걸립니다."
  "$PY" -m venv .venv
fi
if ! cmp -s requirements.txt .venv/ok.txt; then   # 처음이거나, 새 판에서 필요한 것이 바뀌었을 때
  .venv/bin/python -m pip install -q -r requirements.txt || { echo "설치하지 못했습니다. 인터넷 연결을 확인하고 다시 열어 주세요."; read -r -p "엔터를 누르면 닫힙니다."; exit 1; }
  [ -f local_church/requirements.txt ] && .venv/bin/python -m pip install -q -r local_church/requirements.txt
  cp requirements.txt .venv/ok.txt
fi
exec .venv/bin/python app.py --open
