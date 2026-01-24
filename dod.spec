# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file for dod

block_cipher = None

# Hidden imports that PyInstaller might miss
hidden_imports = [
    'typer',
    'typer.core',
    'typer.main',
    'rich',
    'rich.console',
    'rich.table',
    'rich.panel',
    'rich.layout',
    'rich.live',
    'rich.text',
    'pydantic',
    'pydantic.fields',
    'pydantic_core',
    'yaml',
    'packaging',
    'packaging.version',
    'dod',
    'dod.cli',
    'dod.schema',
    'dod.profiles',
    'dod.resolver',
    'dod.renderer',
    'dod.project',
    'dod.tui',
]

a = Analysis(
    ['src/dod/launcher.py'],  # Use launcher as entry point
    pathex=['src'],
    binaries=[],
    datas=[],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'numpy',
        'pandas',
        'PIL',
        'cv2',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='dod',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # Keep console for interactive use
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
