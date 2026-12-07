@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv
  if errorlevel 1 (
    py -3.13 -m venv .venv
  )
)
if not exist .venv\Scripts\python.exe (
  echo Could not create the Python environment. Install Python 3.12 or 3.13.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m streamlit run streamlit_app.py
pause
