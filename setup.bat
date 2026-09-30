@echo off
REM ==============================================================================
REM  DevSecOps Multi-Agent System — Setup Script (Windows)
REM  Khởi tạo môi trường lập trình (Tuần 4)
REM ==============================================================================
echo.
echo  ============================================================
echo   DevSecOps Multi-Agent System — Khoi tao moi truong
echo  ============================================================
echo.

REM --- Kiểm tra Python ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [LOI] Python chua duoc cai dat. Tai tai: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo [OK] Python da duoc cai dat

REM --- Tạo Virtual Environment ---
if not exist ".venv" (
    echo [*] Tao virtual environment...
    python -m venv .venv
    echo [OK] Virtual environment da duoc tao tai .venv\
) else (
    echo [OK] Virtual environment da ton tai
)

REM --- Activate venv ---
call .venv\Scripts\activate.bat
echo [OK] Da kich hoat virtual environment

REM --- Cài đặt thư viện ---
echo [*] Cai dat cac thu vien...
pip install --upgrade pip -q
pip install -r backend\requirements.txt -q
echo [OK] Tat ca thu vien da duoc cai dat

REM --- Tạo file .env nếu chưa có ---
if not exist ".env" (
    echo [*] Tao file .env tu .env.example...
    copy .env.example .env >nul
    echo [OK] File .env da duoc tao
    echo [!] Hay dien GEMINI_API_KEY va GITHUB_TOKEN vao file .env
) else (
    echo [OK] File .env da ton tai
)

REM --- Kiểm tra kết nối API ---
echo.
echo [*] Kiem tra ket noi API...
python -c "
import sys, os
sys.path.insert(0, 'backend')
from dotenv import load_dotenv
load_dotenv('.env')

api_key = os.environ.get('GEMINI_API_KEY', '')
if api_key and api_key != 'your_gemini_api_key_here':
    print('[OK] GEMINI_API_KEY da duoc cau hinh')
else:
    print('[!] GEMINI_API_KEY chua duoc dien vao .env - se chay o che do MOCK')

gh_token = os.environ.get('GITHUB_TOKEN', '')
if gh_token and gh_token != 'your_github_token_here':
    print('[OK] GITHUB_TOKEN da duoc cau hinh')
else:
    print('[!] GITHUB_TOKEN chua duoc dien - se chay o che do MOCK')
"

REM --- Khởi tạo database ---
echo.
echo [*] Khoi tao database...
python -c "
import asyncio, sys, os
sys.path.insert(0, 'backend')
from dotenv import load_dotenv
load_dotenv('.env')
from database.database import init_db
asyncio.run(init_db())
"
echo [OK] Database da duoc khoi tao

echo.
echo  ============================================================
echo   [HOAN THANH] Moi truong da san sang!
echo.
echo   Chay server:
echo     .venv\Scripts\activate.bat
echo     python backend\main.py
echo.
echo   Truy cap:
echo     Dashboard : http://localhost:8000
echo     API Docs  : http://localhost:8000/docs
echo     Mock Test : POST http://localhost:8000/review/mock
echo  ============================================================
echo.
pause
