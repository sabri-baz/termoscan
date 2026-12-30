@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Ilk kurulum: sanal ortam olusturuluyor ve paketler yukleniyor. Birkac dakika surebilir...
  where py >nul 2>nul && (py -m venv .venv) || (python -m venv .venv)
  if not exist .venv\Scripts\python.exe (
    echo Python bulunamadi. https://www.python.org/downloads/ adresinden kurun ^("Add Python to PATH" isaretli^).
    pause
    exit /b 1
  )
  .venv\Scripts\python.exe -m pip install --upgrade pip
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 ( echo Paket kurulumu basarisiz. & pause & exit /b 1 )
)
echo TermoScan aciliyor: http://localhost:8501
.venv\Scripts\python.exe -m streamlit run app.py
pause
