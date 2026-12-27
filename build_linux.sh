#!/usr/bin/env bash
set -euo pipefail
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt pyinstaller
python3 -m PyInstaller --noconfirm --clean --onefile --name PyAcer --collect-all PySide6 main.py
cat > dist/run-pyacer.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "$0")" && pwd)"
exec "$HERE/PyAcer" "$@"
EOF
chmod +x dist/run-pyacer.sh dist/PyAcer
echo "Build complete: dist/PyAcer and dist/run-pyacer.sh"
