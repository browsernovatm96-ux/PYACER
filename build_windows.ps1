$ErrorActionPreference = "Stop"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PyAcer --collect-all PySide6 main.py
Write-Host "Build complete: dist\PyAcer.exe"
