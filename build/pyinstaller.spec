# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Rule_Endogeny Lab

import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules, collect_data_files, collect_dynamic_libs

PROJECT_ROOT = Path(r"X:\Rule_Endogeny")

# Collect numpy binaries and data
numpy_datas = []
numpy_binaries = []
try:
    import numpy
    numpy_path = Path(numpy.__file__).parent
    numpy_datas = collect_data_files('numpy')
    numpy_binaries = collect_dynamic_libs('numpy')
except Exception:
    pass

hidden_imports = [
    "tkinter", "tkinter.ttk", "tkinter.scrolledtext",
    "tkinter.filedialog", "tkinter.messagebox", "tkinter.font",
    "numpy", "numpy._core", "numpy._core._exceptions",
    "numpy._core._multiarray_umath", "numpy._core.multiarray",
    "numpy._core.umath", "numpy.core._methods", "numpy.lib.format",
    "numpy.linalg", "numpy.random", "numpy.fft",
    "numpy._pytesttester",
    "json", "csv", "html", "io", "pathlib",
    "argparse", "logging", "threading", "queue", "dataclasses",
]

for pkg in ["core", "lab", "config"]:
    try:
        hidden_imports.extend(collect_submodules(pkg))
    except Exception:
        pass

datas = []
cfg_dir = PROJECT_ROOT / "config"
if cfg_dir.exists():
    for f in cfg_dir.rglob("*.json"):
        rel = f.relative_to(PROJECT_ROOT)
        datas.append((str(f), str(rel.parent)))
    for f in cfg_dir.rglob("*.ini"):
        rel = f.relative_to(PROJECT_ROOT)
        datas.append((str(f), str(rel.parent)))

icon_p = PROJECT_ROOT / "build" / "app.ico"
icon_str = str(icon_p) if icon_p.exists() else None

a = Analysis(
    [str(PROJECT_ROOT / "__main__.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=numpy_binaries,
    datas=datas + numpy_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "test", "unittest", "setuptools", "pip", "wheel",
        "pkg_resources", "distutils", "tkinter.test",
        "lib2to3", "ensurepip", "curses", "idlelib",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Rule_Endogeny_Lab",
    debug=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    icon=icon_str,
    version=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="Rule_Endogeny_Lab_Portable",
)
