# 윈도우용 (아직 윈도우에서 시험하지 않음)
# 쓰는 법: powershell -ExecutionPolicy Bypass -File make.ps1 <작업 폴더> [예배 하나만: dawn 등]
param([string]$Dir = ".", [string]$Only = "")
New-Item -ItemType Directory -Force (Join-Path $Dir "사진"), (Join-Path $Dir "주보") | Out-Null
$Dir = (Resolve-Path $Dir).Path
foreach ($f in "template.html", "defaults.js", "palettes.js") { Copy-Item -Force (Join-Path $PSScriptRoot $f) (Join-Path $Dir $f) }
# 처음이면 양식 파일을 작업 폴더로 옮겨 준다(이미 있는 파일은 건드리지 않음)
foreach ($f in "settings.js", "week.js") { if (-not (Test-Path (Join-Path $Dir $f))) { Copy-Item (Join-Path $PSScriptRoot $f) (Join-Path $Dir $f) } }
$cands = @($env:CHROME_PATH, "$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe", "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe")
$chrome = $cands | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $chrome) { Write-Host "크롬이나 엣지가 없습니다. 설치한 뒤 다시 해 주세요."; exit 2 }
$prof = Join-Path $env:TEMP ("thumbset_" + [guid]::NewGuid().ToString("N"))
$url = ([uri](Join-Path $Dir "template.html")).AbsoluteUri
$tmp = Join-Path $env:TEMP ("thumbset_" + [guid]::NewGuid().ToString("N") + ".txt")
function Run([string[]]$extra) {
  $a = @("--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=`"$prof`"", "--hide-scrollbars", "--force-device-scale-factor=1", "--window-size=1920,1080", "--virtual-time-budget=3000") + $extra
  Start-Process -FilePath $chrome -ArgumentList $a -Wait -WindowStyle Hidden -RedirectStandardOutput $tmp -RedirectStandardError "$tmp.err"
}
Run @("--dump-dom", "`"${url}?list=1`"")
$rows = [regex]::Matches((Get-Content $tmp -Raw -Encoding UTF8), "@@([^@]*)@@") | ForEach-Object { $_.Groups[1].Value }
$week = ($rows | Where-Object { $_.StartsWith("_|") } | Select-Object -First 1)
$week = if ($week) { $week.Split("|")[1] } else { "견본" }
$list = $rows | Where-Object { -not $_.StartsWith("_|") -and $_ -match "\|[0-9]" }
if (-not $list) { Write-Host "만들 예배를 읽지 못했습니다. settings.js와 week.js의 쉼표와 따옴표를 확인해 주세요."; exit 4 }
$out = Join-Path (Join-Path $Dir "결과") $week
New-Item -ItemType Directory -Force $out | Out-Null
$n = 0; $bad = 0
foreach ($r in $list) {
  $p = $r.Split("|")
  if ($Only -and $Only -ne $p[0]) { continue }
  $f = Join-Path $out ($p[1] + ".jpg")
  if (Test-Path $f) { Remove-Item $f }
  Run @("--screenshot=`"$f`"", "`"${url}?k=$($p[0])`"")
  if (Test-Path $f) { $n++; Write-Host "만듦  $($p[1]).jpg  $($p[2])" } else { $bad++; Write-Host "실패  $($p[1]).jpg" }
}
Run @("--screenshot=`"$(Join-Path $out '00_한눈에.jpg')`"", "`"${url}?sheet=1`"")
Run @("--screenshot=`"$(Join-Path $out '00_휴대폰크기.jpg')`"", "`"${url}?phone=1`"")
Remove-Item -Recurse -Force $prof, $tmp, "$tmp.err" -ErrorAction SilentlyContinue
Write-Host "모두 ${n}장 · 실패 ${bad}장 · 폴더: $out"
if ($bad -gt 0) { exit 1 }
