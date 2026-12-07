$ErrorActionPreference = "Stop"
$python = Join-Path (Get-Location).Path ".venv\Scripts\python.exe"
if (!(Test-Path $python)) {
    py -3.13 -m venv .venv
}
if (!(Test-Path $python)) {
    throw "Could not create .venv. Install Python 3.12 or 3.13 and try again."
}
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
& $python -m streamlit run streamlit_app.py
