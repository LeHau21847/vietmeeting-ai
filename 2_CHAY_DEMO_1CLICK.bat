@echo off
chcp 65001 >nul
title VietMeeting AI - Khoi Dong Demo 1-Click (Port 8000)
color 0B

set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"
cd /d "%APP_DIR%"

echo ===============================================================================
echo            VIETMEETING AI - KHOI DONG HE THONG LIVE DEMO (1-CLICK)
echo               Single-Port 8000 (FastAPI + PWA Offline + Hybrid AI)
echo ===============================================================================
echo.

:: 1. Kiem tra moi truong ao Python
if not exist "%APP_DIR%\venv\Scripts\python.exe" (
    echo [ERROR] Chua cai dat moi truong Python tai "%APP_DIR%\venv"!
    echo [HINT]  Vui long chay file 1_CAI_DAT_LAN_DAU.bat truoc.
    pause
    exit /b 1
)

:: 2. Kiem tra file .env
if not exist "%APP_DIR%\.env" (
    if exist "%APP_DIR%\.env.example" (
        copy /Y "%APP_DIR%\.env.example" "%APP_DIR%\.env" >nul
        echo [WARN] Chua thay file .env — da tu tao tu .env.example.
        echo        Neu muon dung Cloud Gemini, hay dan GEMINI_API_KEY vao file .env.
    )
)

:: 3. Bat san Ollama Local LLM neu may co cai va cong 11434 chua mo
where ollama >nul 2>&1
if not errorlevel 1 (
    netstat -aon 2>nul | findstr :11434 | findstr LISTENING >nul 2>&1
    if errorlevel 1 (
        echo [*] Dang khoi dong dich vu Local LLM Ollama (cong 11434)...
        start "" /MIN ollama serve
        timeout /t 2 /nobreak >nul
    ) else (
        echo [OK] Local LLM Ollama da san sang tai cong 11434.
    )
)

:: 4. Giai phong cong 8000 neu dang bi chiem dung
echo [*] Kiem tra va giai phong cong 8000...
for /f "tokens=5" %%a in ('netstat -aon 2^>nul ^| findstr :8000 ^| findstr LISTENING 2^>nul') do (
    taskkill /F /PID %%a >nul 2>&1
)
timeout /t 1 /nobreak >nul

:: 5. Khoi chay may chu hop nhat FastAPI + Web Static tren cong 8000
echo [*] Dang khoi dong VietMeeting AI Server tai http://0.0.0.0:8000 ...
start "VietMeeting_Server_8000" cmd /k "cd /d "%APP_DIR%" && "%APP_DIR%\venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000"

:: 6. Cho Server san sang (toi da 30 giay)
echo [*] Dang cho Server san sang (Healthcheck /health)...
set RETRY=0
:HEALTH_LOOP
"%APP_DIR%\venv\Scripts\python.exe" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" >nul 2>&1
if "%ERRORLEVEL%"=="0" goto SERVER_READY
set /a RETRY+=1
if %RETRY% geq 30 goto SERVER_TIMEOUT
timeout /t 1 /nobreak >nul
goto HEALTH_LOOP

:SERVER_TIMEOUT
echo [ERROR] Server khoi dong qua lau. Vui long xem cua so VietMeeting_Server_8000 de kiem tra log!
pause
exit /b 1

:SERVER_READY
:: 7. Lay IP mang LAN
set LAN_IP=127.0.0.1
for /f "delims=" %%i in ('"%APP_DIR%\venv\Scripts\python.exe" -c "import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8', 80)); print(s.getsockname()[0]); s.close()" 2^>nul') do set LAN_IP=%%i

echo.
echo ===============================================================================
echo                    VIETMEETING AI DA SAN SANG LIVE DEMO!
echo ===============================================================================
echo.
echo   [1] TRUY CAP MAY NAY : http://localhost:8000
echo   [2] MANG LAN / WIFI  : http://%LAN_IP%:8000
echo   [3] TAI LIEU API     : http://localhost:8000/docs
echo.
echo   [TEPS MAU DEMO]:
echo     - Am thanh 52 phut : uploads\audio\meeting_1_84adb61e1a854012928492e6e34c476b.mp3
echo     - Am thanh 14 MB   : DEMO_FILES\demo_14MB_nhanh.mp3
echo     - Bieu mau .DOCX   : DEMO_FILES\Mau_03_BienBanHopDoanhNghiep_HDQT.docx
echo.
echo   * Luu y: Lan dau mo trinh duyet nen nhan Ctrl+Shift+R de nap ban PWA moi nhat.
echo ===============================================================================
echo.

start "" "http://localhost:8000"
echo [!] Giu cua so VietMeeting_Server_8000 mo trong suot buoi Demo.
pause >nul

