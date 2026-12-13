# -*- mode: python ; coding: utf-8 -*-
# One spec for all three platforms, used by a desk build and by CI alike:
#   uv run pyinstaller keep_awake.spec --noconfirm
# Windows: dist/keep_awake/keep_awake.exe, a folder build. A onefile exe unpacks Python into
#   %TEMP% and runs it from there, which antivirus heuristics treat like a dropper (Norton:
#   IDP.HELU.PSD11); a folder build runs in place.
# macOS: dist/KeepAwake.app, a folder build, since PyInstaller deprecates one-file .app bundles.
# Linux: dist/keep_awake, one file.
# The version comes from KEEPAWAKE_VERSION (CI sets it from the tag), else from pyproject.toml.
import os
import re
import sys
import tomllib

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
ICON = "assets/keep_awake.png"  # PyInstaller turns it into .ico / .icns through Pillow

with open("pyproject.toml", "rb") as f:
    VERSION = os.environ.get("KEEPAWAKE_VERSION", "").removeprefix("v") or tomllib.load(f)["project"]["version"]


def windows_version_info(version):
    """Product name, description and version in the exe's properties: an exe without any of it
    scores worse with antivirus heuristics."""
    # imported here: it needs pefile, which PyInstaller installs on Windows only
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo)
    numbers = tuple(int(n) for n in re.findall(r"\d+", version)[:4])
    numbers += (0,) * (4 - len(numbers))
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[
            StringFileInfo([StringTable("040904B0", [
                StringStruct("CompanyName", "marcelkb"),
                StringStruct("FileDescription", "KeepAwake - keeps the PC awake in working hours"),
                StringStruct("FileVersion", version),
                StringStruct("InternalName", "keep_awake"),
                StringStruct("LegalCopyright", "MIT License"),
                StringStruct("OriginalFilename", "keep_awake.exe"),
                StringStruct("ProductName", "KeepAwake"),
                StringStruct("ProductVersion", version),
            ])]),
            VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
        ],
    )


a = Analysis(
    ['keep_awake.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

if IS_WINDOWS or IS_MAC:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name='keep_awake',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=ICON,
        version=windows_version_info(VERSION) if IS_WINDOWS else None,
    )
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='keep_awake')
    if IS_MAC:
        app = BUNDLE(
            coll,
            name='KeepAwake.app',
            icon=ICON,
            version=VERSION,
            bundle_identifier='io.github.marcelkb.keepawake',
            # a menu bar app: no Dock icon, no app menu
            info_plist={'LSUIElement': True},
        )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name='keep_awake',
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
    )
