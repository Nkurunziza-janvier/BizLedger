# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build definition for BizLedger.

The result is a normal folder build in ``dist/BizLedger``.  User data is not
stored next to the executable: ``app/config.py`` resolves the per-user data
folder (``%LOCALAPPDATA%/BizLedger`` on Windows).
"""

import sys
from pathlib import Path

project_root = Path(SPECPATH)
resources_dir = project_root / "app" / "resources"
ico_path = resources_dir / "bizledger.ico"
png_path = resources_dir / "bizledger.png"
app_icon = str(ico_path) if sys.platform == "win32" and ico_path.exists() else (str(png_path) if png_path.exists() else None)
bundled_datas = [(str(resources_dir), "app/resources")] if resources_dir.exists() else []

hidden_imports = [
    # SQLAlchemy loads the SQLite dialect dynamically.
    "sqlalchemy.dialects.sqlite",
    "sqlalchemy.dialects.sqlite.pysqlite",
    "sqlalchemy.sql.default_comparator",
    # ReportLab font metrics and page layout.
    "reportlab.pdfbase._fontdata",
    "reportlab.pdfbase.pdfmetrics",
    "reportlab.pdfbase.ttfonts",
    "reportlab.platypus",
    # openpyxl lazy submodules used while saving workbooks.
    "openpyxl.cell._writer",
    "openpyxl.worksheet._writer",
    "openpyxl.chart",
    # PySide6 modules imported through the SVG icon renderer.
    "PySide6.QtSvg",
]


a = Analysis(
    ["main.py"],
    pathex=[str(project_root)],
    binaries=[],
    datas=bundled_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pytest",
        "pytest_qt",
        "_pytest",
        "tkinter",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtQuick",
        "PySide6.QtQml",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="BizLedger",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=app_icon,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="BizLedger",
)
