# rtsub.spec — PyInstaller build definition for Windows
# Run from Windows Python: pyinstaller rtsub.spec

from PyInstaller.utils.hooks import collect_all, collect_data_files

block_cipher = None

datas = []
binaries = []
hiddenimports = []

for pkg in ("faster_whisper", "ctranslate2", "silero_vad", "soundcard", "tokenizers"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

# PyQt6 platform plugins and styles are loaded at runtime by name
d, b, h = collect_all("PyQt6")
datas += d
binaries += b
hiddenimports += h

a = Analysis(
    ["rtsub/__main__.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + [
        # rtsub submodules
        "rtsub",
        "rtsub.config",
        "rtsub.audio.base",
        "rtsub.audio.loopback",
        "rtsub.audio.discord_bot",
        "rtsub.stt.transcriber",
        "rtsub.ui.overlay",
        "rtsub.ui.settings_dialog",
        # torch internals referenced at runtime
        "torch",
        "torch.nn",
        "torch.jit",
        # numpy
        "numpy",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "matplotlib",
        "pandas",
        "scipy",
        "IPython",
        "tkinter",
        "unittest",
        "xmlrpc",
        "email",
        "http",
        "html",
        "urllib",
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
    [],
    exclude_binaries=True,
    name="rtsub",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,   # sin ventana de consola negra
    icon=None,       # sustituir por "assets/rtsub.ico" si tienes icono
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=["vcruntime140.dll", "python3*.dll"],
    name="rtsub",
)
