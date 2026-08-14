# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main_gui.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=['common', 'jmcomic', 'jmcomic.api', 'jmcomic.jm_client_impl', 'jmcomic.jm_client_interface', 'jmcomic.jm_config', 'jmcomic.jm_downloader', 'jmcomic.jm_entity', 'jmcomic.jm_exception', 'jmcomic.jm_option', 'jmcomic.jm_plugin', 'jmcomic.jm_toolkit', 'PIL', 'PIL.Image', 'PIL._imaging', 'Crypto.Cipher.AES', 'Crypto.Util.Padding', 'curl_cffi', 'json', 'queue'],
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
    a.binaries,
    a.datas,
    [],
    name='JMComicDownloader',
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
