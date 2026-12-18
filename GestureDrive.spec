# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for building a single-file GestureDrive executable."""

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

mediapipe_datas = collect_data_files("mediapipe")
ctk_datas = collect_data_files("customtkinter")
tray_hidden = collect_submodules("pystray") + collect_submodules("pynput")

a = Analysis(
    ["run.py"],
    pathex=[],
    binaries=[],
    datas=[
        ("profiles", "profiles"),
        ("config", "config"),
        *mediapipe_datas,
        *ctk_datas,
    ],
    hiddenimports=[
        "pyautogui",
        "cv2",
        "mediapipe",
        "cvzone",
        "numpy",
        "customtkinter",
        "PIL",
        "PIL.Image",
        "PIL.ImageDraw",
        *tray_hidden,
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "ruff", "IPython", "jupyter"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="GestureDrive",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
