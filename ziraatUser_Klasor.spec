# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[('login_ekrani.ui', '.'), ('ana_ekran.ui', '.'), ('gubre_ekrani.ui', '.'), ('ilac_ekrani.ui', '.'), ('insan_ekle_sayfasi.ui', '.'), ('kisi_borc_sayfasi.ui', '.'), ('kisi_detay_sayfasi.ui', '.'), ('ilac_detay.ui', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ziraatUser_Klasor',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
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
    upx=True,
    upx_exclude=[],
    name='ziraatUser_Klasor',
)
