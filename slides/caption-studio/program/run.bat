@echo off
rem 자막 스튜디오 시작(윈도우). 이 컴퓨터에서만 열림: http://127.0.0.1:5070
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
where py >nul 2>nul || (
  echo 파이썬이 없습니다. https://www.python.org 에서 3.10 이상을 설치해 주세요. 설치 첫 화면의 "Add python.exe to PATH"를 켜세요.
  pause & exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo 처음 한 번 필요한 것을 설치합니다. 1~2분 걸립니다.
  py -3 -m venv .venv
)
rem 처음이거나, 새 판에서 필요한 것이 바뀌었을 때 설치
fc /b requirements.txt .venv\ok.txt >nul 2>nul || (
  .venv\Scripts\python -m pip install -q -r requirements.txt || (
    echo 설치하지 못했습니다. 인터넷 연결을 확인하고 다시 실행해 주세요.
    pause & exit /b 1
  )
  if exist local_church\requirements.txt .venv\Scripts\python -m pip install -q -r local_church\requirements.txt
  copy /y requirements.txt .venv\ok.txt >nul
)
.venv\Scripts\python app.py --open
if errorlevel 1 pause
