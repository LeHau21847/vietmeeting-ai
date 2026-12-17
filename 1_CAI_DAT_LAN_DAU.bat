@echo off
chcp 65001 >nul
title VietMeeting AI - Cai Dat Lan Dau (Windows Auto-Setup)
color 0A

set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"
cd /d "%APP_DIR%"

echo ===============================================================================
echo          VIETMEETING AI - CAI DAT TU DONG LAN DAU TREN MAY MOI
echo               Thu muc du an: %APP_DIR%
echo ===============================================================================
echo.

:: 1. Tim Python 3.10 - 3.12 hop le
set "SYS_PY="
where py >nul 2>&1 && (
    py -3.12 --version >nul 2>&1 && set "SYS_PY=py -3.12"
)
if "%SYS_PY%"=="" (
    where py >nul 2>&1 && (
        py -3.11 --version >nul 2>&1 && set "SYS_PY=py -3.11"
    )
)
if "%SYS_PY%"=="" (
    where py >nul 2>&1 && (
        py -3.10 --version >nul 2>&1 && set "SYS_PY=py -3.10"
    )
)
if "%SYS_PY%"=="" (
    where python >nul 2>&1 && set "SYS_PY=python"
)

if "%SYS_PY%"=="" (
    echo [ERROR] Khong tim thay Python 3.10 - 3.12 tren may nay!
    echo         Vui long tai Python 3.12 tai: https://www.python.org/downloads/
    echo         (Luu y: Tich chon "Add python.exe to PATH" khi cai dat)
    pause
    exit /b 1
)

echo [1/5] Su dung Python: %SYS_PY%
%SYS_PY% --version

:: 2. Tao moi truong ao venv va cai dat thu vien
if not exist "%APP_DIR%\venv\Scripts\python.exe" (
    echo.
    echo [2/5] Dang tao moi truong ao Python (venv)...
    %SYS_PY% -m venv "%APP_DIR%\venv"
    if errorlevel 1 (
        echo [ERROR] Tao moi truong ao venv that bai!
        pause
        exit /b 1
    )
) else (
    echo [2/5] Da co san moi truong ao venv. Bo qua buoc tao moi.
)

echo [*] Dang nang cap pip va cai dat thu vien tu requirements.txt...
"%APP_DIR%\venv\Scripts\python.exe" -m pip install --upgrade pip
"%APP_DIR%\venv\Scripts\python.exe" -m pip install -r "%APP_DIR%\requirements.txt"
if errorlevel 1 (
    echo [ERROR] Cai dat thu vien Python that bai! Vui long kiem tra ket noi mang.
    pause
    exit /b 1
)

:: 3. Tao file .env tu .env.example neu chua co
echo.
echo [3/5] Kiem tra cau hinh .env...
if not exist "%APP_DIR%\.env" (
    if exist "%APP_DIR%\.env.example" (
        copy /Y "%APP_DIR%\.env.example" "%APP_DIR%\.env" >nul
        echo [OK] Da tao file .env tu .env.example.
        echo [!] LUU Y QUAN TRONG: Hay mo file .env va dan GEMINI_API_KEY cua ban vao!
    )
) else (
    echo [OK] Da co san file .env (giu nguyen cau hinh hien tai).
)

:: 4. Tai truoc model Local Offline Faster-Whisper (small & base int8) de dung khi rut mang
echo.
echo [4/5] Dang tai san bo nho dem Local Offline Faster-Whisper (small + base int8)...
"%APP_DIR%\venv\Scripts\python.exe" -c "from faster_whisper import WhisperModel; print('Loading small...'); WhisperModel('small', device='cpu', compute_type='int8'); print('Loading base...'); WhisperModel('base', device='cpu', compute_type='int8'); print('[OK] Faster-Whisper small & base da san sang 100%% Offline!')"
if errorlevel 1 (
    echo [WARN] Khong the tai truoc Faster-Whisper luc nay (se tu dong tai khi can).
)

:: 5. Kiem tra Ollama va tai truoc model qwen2.5:1.5b cho che do Local Offline
echo.
echo [5/5] Kiem tra Local LLM Ollama (qwen2.5:1.5b)...
where ollama >nul 2>&1
if errorlevel 1 (
    echo [WARN] May nay chua cai Ollama.
    echo        De Demo che do Offline LLM (Qwen2.5:1.5b), hay tai Ollama Windows tai:
    echo        https://ollama.com/download/windows
    echo        Sau khi cai xong, chay lai file nay hoac lenh: ollama pull qwen2.5:1.5b
    echo        (Neu khong cai Ollama, he thong van chay an toan bang tang Zero-503 Extractive).
) else (
    echo [OK] Da tim thay Ollama. Dang khoi dong dich vu va tai model qwen2.5:1.5b...
    start "" /MIN ollama serve
    timeout /t 3 /nobreak >nul
    ollama pull qwen2.5:1.5b
    if errorlevel 1 (
        echo [WARN] Chua tai duoc qwen2.5:1.5b. Hay thu chay tay: ollama pull qwen2.5:1.5b
    ) else (
        echo [OK] Model qwen2.5:1.5b da san sang 100%% Offline!
    )
)

echo.
echo ===============================================================================
echo                    CAI DAT HOAN TAT 100%%!
echo   1. Mo file .env bang Notepad va dan GEMINI_API_KEY cua ban (neu dung Cloud).
echo   2. Nhan dup vao file 2_CHAY_DEMO_1CLICK.bat de khoi dong he thong.
echo   * Khong can cai Node.js — giao dien Web da duoc dong goi san trong mobile\dist\
echo ===============================================================================
echo.
pause

