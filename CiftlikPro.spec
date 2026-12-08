# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

project_root = Path(SPECPATH)
app_root = project_root / "app"

datas = [(str(app_root / "mobile_assets"), "mobile_assets")]
datas += [(str(project_root / "PWA_KURULUM.md"), ".")]
datas += collect_data_files("reportlab", includes=["fonts/Vera*.ttf"])
for optional_name in ("README.txt", "KURULUM.txt", "FEATURES.md", "feed_catalog.json", "official_medicine_catalog.json"):
    optional_file = app_root / optional_name
    if optional_file.exists():
        datas.append((str(optional_file), "."))

a = Analysis(
    [str(app_root / "desktop_launcher.py")],
    pathex=[str(app_root)],
    binaries=[],
    datas=datas,
    hiddenimports=["stock_events", "vision_analysis", "import_workflow", "login_experience", "multi_farm", "photo_delivery", "performance_speed", "release_info", "ration_recalculation", "animal_edit_ui", "animal_reports", "finance_groups", "text_search", "health_center", "health_views", "reproduction_sync", "mobile_ui", "mobile_reference", "dairy_management", "home_layout", "desktop_views", "animal_actions", "dashboard_performance", "agriculture", "openpyxl", "pypdf", "reportlab", "zxingcpp"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CiftlikPro",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(project_root / "CiftlikPro.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="CiftlikPro",
)
