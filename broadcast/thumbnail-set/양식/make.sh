#!/bin/bash
# 맥용. 새로 설치하는 것은 없다(크롬, 맥에 있는 도구만 쓴다). W = 작업 폴더의 「썸네일」
#   bash make.sh W 준비                폴더와 양식만 넣는다
#   bash make.sh W 찾기                settings.js에 적힌 곳에서 주보 후보와 찬양곡 파일, 이미 만든 주인지를 보여 준다
#   bash make.sh W 열기 <주소>          게시글 한 쪽 안의 파일·그림 주소를 보여 준다
#   bash make.sh W 받기 <주소> [이름]    공개된 주보 파일을 W/주보/에 내려받는다
#   bash make.sh W                     week.js에 있는 것을 전부 뽑는다
#   bash make.sh W praise2 praise3     적은 예배만 뽑는다
#   bash make.sh W 기록 <주보 파일…>     어떤 주보로 만들었는지 남긴다(다음에 건너뛰거나, 바뀐 것을 알아본다)
#   bash make.sh W 없음 "까닭"           만들지 않은 까닭을 결과/확인_기록.txt에 한 줄 남긴다
#   bash make.sh W 색 all 1             색 3안을 한 장에(다른 3안은 2, 직접 만든 pick.js는 0). 한 예배만은: 색 fri 1
set -u
SELF="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "${1:-.}/사진" "${1:-.}/주보"; DIR="$(cd "${1:-.}" && pwd)" || exit 1
# 양식은 늘 스킬의 것으로 맞추고, 교회가 적은 settings.js·week.js는 있으면 건드리지 않는다
for f in template.html defaults.js palettes.js; do cp "$SELF/$f" "$DIR/$f"; done
for f in settings.js week.js; do [ -f "$DIR/$f" ] || cp "$SELF/$f" "$DIR/$f"; done
CMD="${2:-}"
[ "$CMD" = "준비" ] && echo "준비됨: $DIR · 주보를 넣는 곳: $DIR/주보" && exit 0

# 오늘과 다가오는 주일(주일이면 오늘). 시험할 때만 THUMB_TODAY=2027-01-09처럼 준다
TODAY="${THUMB_TODAY:-$(date +%F)}"
DOW="$(date -j -f %F "$TODAY" +%u)"; SUN="$(date -j -v+$((7-DOW))d -f %F "$TODAY" +%F)"
mark() { [ -f "$1" ] && shasum "$1" | cut -c1-12; }
if [ "$CMD" = "없음" ]; then mkdir -p "$DIR/결과"; echo "$TODAY $(date +%H:%M) · 주일 $SUN · ${3:-아직 없음}" | tee -a "$DIR/결과/확인_기록.txt"; exit 0; fi
links() { # 웹 쪽 하나에서 파일·그림·주보 글 주소를 뽑는다
  curl -sL --max-time 30 -w '\n@@HTTP %{http_code} %{url_effective}' "$1" | perl -0777 -ne '
    use utf8; binmode STDOUT,":utf8"; utf8::decode($_); my ($code,$u)=/\@\@HTTP (\d+) (\S+)\s*$/; my ($root)=$u=~m{^(https?://[^/]+)}; (my $dir=$u)=~s{[?#].*}{}; $dir=~s{[^/]*$}{};
    if($code!=200||/type=["\x27]?password/i){print "  로그인이 필요하거나 열리지 않는 쪽입니다(응답 $code). 주보를 내려받아 폴더에 넣어 주세요.\n";exit}
    my (%s,$n); my $abs=sub{my $h=shift; $h=~s/&amp;/&/g; $h=~m{^https?:}?$h:$h=~m{^//}?"https:$h":$h=~m{^/}?"$root$h":"$dir$h"};
    while(/<a\b[^>]*?href=["\x27]([^"\x27#]+)["\x27][^>]*>(.*?)<\/a>|<img\b[^>]*?src=["\x27]([^"\x27]+)["\x27][^>]*>/gis){ my($h,$t)=defined $1?($1,$2):($3,"(그림)"); $t=~s/<[^>]+>/ /g; $t=~s/\s+/ /g; next if $h=~/^(javascript|mailto|tel|data):/i;
      next unless "$h $t"=~/주보|bulletin|20\d\d\D?\d|\.(pdf|jpe?g|png|webp|hwpx?)\b/i; $h=$abs->($h); next if $s{$h}++; print "  $t → $h\n"; last if ++$n>=25 } print "  주보로 보이는 주소가 없습니다.\n" unless $n;'
}
[ "$CMD" = "열기" ] && links "$3" && exit
if [ "$CMD" = "받기" ]; then
  N="${4:-$(basename "${3%%\?*}")}"; F="$DIR/주보/$N"; curl -sfL --max-time 60 -o "$F" "$3" || { rm -f "$F"; echo "받지 못했습니다. 로그인이 필요한 곳이면 내려받아 폴더에 넣어 주세요."; exit 3; }
  case "$(file -b "$F")" in *HTML*) rm -f "$F"; echo "주보 파일이 아니라 웹 쪽입니다. 열기로 파일 주소를 찾아 주세요."; exit 3;; esac
  echo "받음: $F"; exit 0
fi

CHROME=""
for c in "${CHROME_PATH:-}" "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "$HOME/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" "/Applications/Chromium.app/Contents/MacOS/Chromium"; do
  [ -n "$c" ] && [ -x "$c" ] && CHROME="$c" && break
done
[ -z "$CHROME" ] && echo "크롬이 없습니다. 크롬이나 엣지를 설치한 뒤 다시 해 주세요." && exit 2
PROF="$(mktemp -d)"; trap 'rm -rf "$PROF"' EXIT
URL="file://$(printf '%s' "$DIR/template.html" | sed 's/%/%25/g; s/ /%20/g; s/#/%23/g; s/?/%3F/g')"
run() { "$CHROME" --headless=new --disable-gpu --no-first-run --user-data-dir="$PROF" --hide-scrollbars --force-device-scale-factor=1 --window-size=1920,1080 --virtual-time-budget=3000 "$@" 2>/dev/null; }
rows() { run --dump-dom "$URL?$1" | sed -n '/^<\/script>/,$p' | grep -o '@@[^@]*@@' | sed 's/@@//g; s/&amp;/\&/g'; }
at() { case "$1" in "~"*) echo "$HOME${1#\~}";; /*) echo "$1";; *) echo "$DIR/../$1";; esac; }

if [ "$CMD" = "찾기" ] || [ "$CMD" = "기록" ]; then
  CONF="$(rows conf=1)"; SF="$(printf '%s\n' "$CONF" | sed -n 's/^S|//p')"; [ -z "$SF" ] && SF="찬양곡"
fi
if [ "$CMD" = "기록" ]; then
  W="$(rows list=1 | sed -n 's/^_|\([^|]*\)|.*/\1/p')"; G="$(at "$SF")/$W.md"; mkdir -p "$DIR/결과/$W"
  { for B in "${@:3}"; do echo "주보|$(basename "$B")|$(mark "$B")"; done; printf '찬양곡|%s|%s\n' "$( [ -f "$G" ] && basename "$G")" "$(mark "$G")"; } > "$DIR/결과/$W/주보_기록.txt"
  echo "기록함: 결과/$W/주보_기록.txt"; exit 0
fi
if [ "$CMD" = "찾기" ]; then
  echo "오늘 $TODAY · 이번 주일 $SUN"
  I=0
  while read -r P; do
    [ -z "$P" ] && continue; I=$((I+1)); echo "[$I] $P"
    case "$P" in
      http://*|https://*) links "$P";;
      *) D="$(at "$P")"; [ -d "$D" ] || { echo "  폴더를 찾지 못했습니다."; continue; }
         L="$(find "$D" -maxdepth 2 -type f \( -iname '*.pdf' -o -iname '*.png' -o -iname '*.jp*g' -o -iname '*.webp' -o -iname '*.heic' -o -iname '*.txt' -o -iname '*.md' -o -iname '*.docx' -o -iname '*.hwp*' \) -exec stat -f '%m%t%Sm%t%N' -t '%F %H:%M' {} + 2>/dev/null | sort -rn | head -6)"
         [ -z "$L" ] && echo "  비어 있음"
         printf '%s\n' "$L" | while IFS=$'\t' read -r _ T F; do [ -n "$F" ] && echo "  $T  $F  표식 $(mark "$F")"; done;;
    esac
  done <<< "$(printf '%s\n' "$CONF" | sed -n 's/^P|//p'; echo "$DIR/주보")"
  G="$(at "$SF")/$SUN.md"
  if [ -f "$G" ]; then echo "찬양곡: $G  표식 $(mark "$G")"; sed 's/^/  /' "$G"; else echo "찬양곡: 이번 주일 파일($SF/$SUN.md) 없음"; fi
  R="$DIR/결과/$SUN/주보_기록.txt"
  if [ -f "$R" ]; then echo "이번 주일 것은 이미 만들었음:"; sed 's/^/  /' "$R"; (cd "$DIR/결과/$SUN" && ls | grep '^0[1-9]' | sed 's/^/  /'); else echo "이번 주일 것은 아직 만들지 않음"; fi
  exit 0
fi
if [ "$CMD" = "색" ]; then
  K="${3:-all}"; N="${4:-1}"; F="$DIR/색_3안_$K.jpg"; P="$(rows "picklist=$K&round=$N")"
  [ -z "$P" ] && echo "보여 줄 안이 더 없습니다. SKILL.md의 pick.js로 새 색을 만들어 주세요." && exit 5
  printf '%s\n' "$P"
  printf '%s\n' "$P" | grep -q '|미달$' && echo "미달인 안이 있어 그림을 만들지 않았습니다. 색을 더 진하게, 또는 다른 예배와 더 다르게 고친 뒤 다시 해 주세요." && exit 6
  run --screenshot="$F" "$URL?pick=$K&round=$N" >/dev/null; [ -s "$F" ] && echo "그림: $F"; exit
fi

RAW="$(rows list=1)"
LIST="$(printf '%s\n' "$RAW" | grep -v '^_|' | grep '|[0-9]')"
WEEK="$(printf '%s\n' "$RAW" | grep '^_|' | head -1 | cut -d'|' -f2)"
[ -z "$LIST" ] && echo "만들 예배를 읽지 못했습니다. settings.js와 week.js의 쉼표·따옴표를 확인해 주세요." && exit 4
OUT="$DIR/결과/${WEEK:-견본}"; mkdir -p "$OUT"; shift; ONLY=" $* "
N=0; BAD=0
while IFS='|' read -r K NAME NOTE; do
  [ -n "${ONLY// /}" ] && [[ "$ONLY" != *" $K "* ]] && continue
  F="$OUT/$NAME.jpg"; rm -f "$F"
  run --screenshot="$F" "$URL?k=$K" >/dev/null
  if [ -s "$F" ]; then N=$((N+1)); echo "만듦  $NAME.jpg  $NOTE"; else BAD=$((BAD+1)); echo "실패  $NAME.jpg"; fi
done <<< "$LIST"
run --screenshot="$OUT/00_한눈에.jpg" "$URL?sheet=1" >/dev/null
run --screenshot="$OUT/00_휴대폰크기.jpg" "$URL?phone=1" >/dev/null
echo "모두 ${N}장 · 실패 ${BAD}장 · 폴더: ${OUT}"
[ "$BAD" -eq 0 ]
