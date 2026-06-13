# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file for dod

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Hidden imports that PyInstaller might miss
hidden_imports = [
    'typer',
    'typer.core',
    'typer.main',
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
    'dod.interactive',
]

# Collect all rich submodules and data files
hidden_imports += collect_submodules('rich')

# Collect data files for rich (unicode data, etc)
datas = collect_data_files('rich')

a = Analysis(
    ['src/dod/launcher.py'],  # Use launcher as entry point
    pathex=['src'],
    binaries=[],
    datas=datas,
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
