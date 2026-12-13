# -*- mode: python ; coding: utf-8 -*-
# One spec for all three platforms, used by a desk build and by CI alike:
#   uv run pyinstaller keep_awake.spec --noconfirm
# Windows: dist/keep_awake.exe (one file). Linux: dist/keep_awake (one file).
# macOS: dist/KeepAwake.app, a folder build, since PyInstaller deprecates one-file .app bundles.
import sys

IS_MAC = sys.platform == "darwin"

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

if IS_MAC:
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
    )
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='keep_awake')
    app = BUNDLE(
        coll,
        name='KeepAwake.app',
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
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
    )
