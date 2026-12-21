#!/bin/bash
# 맥용. 쓰는 법: bash make.sh <작업 폴더> [예배 하나만: dawn 등]
# 작업 폴더가 비어 있으면 양식 파일을 넣고, 그 안의 template.html·defaults.js·settings.js·week.js를 크롬으로 열어 1920x1080 JPG로 뽑는다. 새로 설치하는 것은 없다.
set -u
SELF="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "${1:-.}/사진"; DIR="$(cd "${1:-.}" && pwd)" || exit 1
# 처음이면 양식 파일을 작업 폴더로 옮겨 준다(이미 있는 파일은 건드리지 않음)
for f in template.html defaults.js settings.js week.js; do [ -f "$DIR/$f" ] || cp "$SELF/$f" "$DIR/$f"; done
ONLY="${2:-}"
CHROME=""
for c in "${CHROME_PATH:-}" "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "$HOME/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" "/Applications/Chromium.app/Contents/MacOS/Chromium"; do
  [ -n "$c" ] && [ -x "$c" ] && CHROME="$c" && break
done
[ -z "$CHROME" ] && echo "크롬이 없습니다. 크롬이나 엣지를 설치한 뒤 다시 해 주세요." && exit 2
PROF="$(mktemp -d)"; trap 'rm -rf "$PROF"' EXIT
URL="file://$(printf '%s' "$DIR/template.html" | sed 's/%/%25/g; s/ /%20/g; s/#/%23/g; s/?/%3F/g')"
run() { "$CHROME" --headless=new --disable-gpu --no-first-run --user-data-dir="$PROF" --hide-scrollbars --force-device-scale-factor=1 --window-size=1920,1080 --virtual-time-budget=3000 "$@" 2>/dev/null; }
RAW="$(run --dump-dom "$URL?list=1" | grep -o '@@[^@]*@@' | sed 's/@@//g')"
LIST="$(printf '%s\n' "$RAW" | grep -v '^_|' | grep '|[0-9]')"
WEEK="$(printf '%s\n' "$RAW" | grep '^_|' | head -1 | cut -d'|' -f2)"
[ -z "$LIST" ] && echo "만들 예배를 읽지 못했습니다. settings.js와 week.js의 쉼표·따옴표를 확인해 주세요." && exit 4
OUT="$DIR/결과/${WEEK:-견본}"; mkdir -p "$OUT"
N=0; BAD=0
while IFS='|' read -r K NAME NOTE; do
  [ -n "$ONLY" ] && [ "$ONLY" != "$K" ] && continue
  F="$OUT/$NAME.jpg"; rm -f "$F"
  run --screenshot="$F" "$URL?k=$K" >/dev/null
  if [ -s "$F" ]; then N=$((N+1)); echo "만듦  $NAME.jpg  $NOTE"; else BAD=$((BAD+1)); echo "실패  $NAME.jpg"; fi
done <<< "$LIST"
run --screenshot="$OUT/00_한눈에.jpg" "$URL?sheet=1" >/dev/null
run --screenshot="$OUT/00_휴대폰크기.jpg" "$URL?phone=1" >/dev/null
echo "모두 ${N}장 · 실패 ${BAD}장 · 폴더: ${OUT}"
[ "$BAD" -eq 0 ]
