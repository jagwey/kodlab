# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec: tek dosyalık, pencereli KodLab-Windows-x64.exe
#   pyinstaller packaging/windows/kodlab.spec --noconfirm
# Çıktı: dist/KodLab-Windows-x64.exe (komutun çalıştığı dizine göre)
import glob
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH).resolve().parents[1]  # noqa: F821 - SPECPATH PyInstaller tarafından verilir
ENTRY = str(ROOT / "packaging" / "windows" / "kodlab_win.py")

# Statik arayüz + yalnızca yerleşik paketler (kullanıcı paketleri pakete girmez).
datas = [(str(ROOT / "static"), "static")]
for pack in sorted(glob.glob(str(ROOT / "packs" / "builtin_*.json"))):
    datas.append((pack, "packs"))

# Depoda bulunan yerel modüller; henüz eklenmemiş olanlar sessizce atlanır.
LOCAL_MODULES = ["server", "runner", "providers", "credentials", "notebooks", "seed_exam_packs"]
hiddenimports = [m for m in LOCAL_MODULES if (ROOT / f"{m}.py").exists()]
hiddenimports.append("webview")
binaries = []
try:
    hiddenimports += collect_submodules("webview")
    datas += collect_data_files("webview")
    binaries += collect_dynamic_libs("webview")
except Exception:  # noqa: BLE001 - pywebview kurulu değilse exe tarayıcıya düşer
    pass

icon_path = ROOT / "packaging" / "windows" / "kodlab.ico"
icon = str(icon_path) if icon_path.exists() else None

a = Analysis(  # noqa: F821
    [ENTRY],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "PyQt5", "PyQt6", "PySide2", "PySide6"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="LunaxNote-Windows-x64",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon,
)
