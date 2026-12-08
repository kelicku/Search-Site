"""Build the single-file desktop app with PyInstaller.

Run on Windows to get JPStoreDiscovery.exe (the GitHub Actions workflow does this):
    cd frontend && set DESKTOP_BUILD=1 && npm ci && npm run build
    cd backend  && pip install -r requirements-desktop.txt && python build_desktop.py
Output: backend/dist/JPStoreDiscovery.exe (on Linux: backend/dist/JPStoreDiscovery, for testing).
"""

import os
import sys
from pathlib import Path

import PyInstaller.__main__

HERE = Path(__file__).resolve().parent
FRONTEND = HERE.parent / "frontend" / "out"

if not (FRONTEND / "index.html").is_file():
    sys.exit("frontend/out is missing: run `DESKTOP_BUILD=1 npm run build` in frontend/ first.")

PyInstaller.__main__.run([
    str(HERE / "desktop_main.py"),
    "--name", "JPStoreDiscovery",
    "--onefile",
    "--console",  # the window shows the address and closing it stops the app
    "--noconfirm",
    "--clean",
    "--paths", str(HERE),
    "--add-data", f"{FRONTEND}{os.pathsep}frontend",
    "--collect-submodules", "app",
    "--collect-submodules", "uvicorn",
    # Time-zone database: Windows has none built in (Asia/Tokyo is used for dates).
    "--collect-data", "tzdata",
    # Playwright's driver (Node.js) is needed; browsers are not bundled (Edge is used).
    "--collect-all", "playwright",
    "--exclude-module", "tkinter",
    "--exclude-module", "pytest",
    "--distpath", str(HERE / "dist"),
    "--workpath", str(HERE / "build"),
    "--specpath", str(HERE / "build"),
])
