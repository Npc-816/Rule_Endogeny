#!/usr/bin/env python3
"""
Rule_Endogeny · Lab — 一键构建脚本

Usage:
    python build/build.py [options]

Options:
    --clean         清理旧的构建产物后重建
    --no-clean      保留旧的构建产物（默认）
    --skip-test     跳过构建后测试
    --verbose       详细输出

流程:
    1. 环境检查（Python, pip, PyInstaller, NSIS）
    2. 生成应用图标（若无）
    3. PyInstaller 打包
    4. 验证产物
    5. 构建安装程序（NSIS）

输出:
    dist/Rule_Endogeny_Lab.exe             单个可执行文件
    dist/Rule_Endogeny_Lab_Portable/       便携版目录
    dist/Rule_Endogeny_Lab_Setup_1.0.0.exe 安装程序
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# ── Configuration ────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.parent
BUILD_DIR = PROJECT_ROOT / "build"
DIST_DIR = PROJECT_ROOT / "dist"
APP_NAME = "Rule_Endogeny_Lab"
APP_VERSION = "1.0.0"


class Colors:
    """ANSI terminal colors."""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    CYAN = "\033[96m"


def log(msg: str, level: str = "INFO"):
    """Colored logging."""
    colors = {"INFO": Colors.CYAN, "OK": Colors.GREEN,
              "WARN": Colors.YELLOW, "ERROR": Colors.RED}
    c = colors.get(level, Colors.RESET)
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"{c}[{timestamp}] [{level:5s}]{Colors.RESET} {msg}")


def run(cmd, description: str = "", check: bool = True, shell: bool = False):
    """Run a command and stream output."""
    if description:
        log(description)
    if isinstance(cmd, str):
        shell = True
    result = subprocess.run(cmd, shell=shell, capture_output=False,
                            cwd=str(PROJECT_ROOT))
    if check and result.returncode != 0:
        log(f"Command failed with code {result.returncode}", "ERROR")
        sys.exit(result.returncode)


# ── Step 1: Environment Check ────────────────────
def check_environment():
    log("Step 1/5: Checking build environment...")
    log("-" * 50)

    # Python
    py_ver = sys.version_info
    log(f"  Python: {py_ver.major}.{py_ver.minor}.{py_ver.micro}")
    if py_ver < (3, 9):
        log("Python 3.9+ is required!", "ERROR")
        sys.exit(1)

    # pip
    try:
        import pip
        log(f"  pip: {pip.__version__} (available)")
    except ImportError:
        log("pip not found!", "ERROR")
        sys.exit(1)

    # PyInstaller
    try:
        import PyInstaller
        log(f"  PyInstaller: {PyInstaller.__version__} (available)")
    except ImportError:
        log("PyInstaller not found. Installing...", "WARN")
        run([sys.executable, "-m", "pip", "install", "pyinstaller"],
            "Installing PyInstaller...")

    # numpy
    try:
        import numpy
        log(f"  numpy: {numpy.__version__} (available)")
    except ImportError:
        log("numpy not found. Installing...", "WARN")
        run([sys.executable, "-m", "pip", "install", "numpy"],
            "Installing numpy...")

    # NSIS (optional for installer)
    nsis_paths = [
        r"C:\Program Files (x86)\NSIS\makensis.exe",
        r"C:\Program Files\NSIS\makensis.exe",
    ]
    nsis_found = any(os.path.exists(p) for p in nsis_paths)
    if nsis_found:
        log("  NSIS: available (installer generation enabled)")
    else:
        log("  NSIS: not found (installer generation will be skipped)", "WARN")

    # Icon - check if exists
    icon_path = BUILD_DIR / "app.ico"
    if not icon_path.exists():
        log("  app.ico: not found - will generate placeholder", "WARN")

    log("  Environment check: PASSED", "OK")
    return nsis_found


# ── Step 2: Generate Icon ────────────────────────
def generate_icon():
    log("Step 2/5: Generating application icon...")
    log("-" * 50)

    icon_png = BUILD_DIR / "app.png"
    icon_ico = BUILD_DIR / "app.ico"

    if icon_ico.exists():
        log("  app.ico already exists, skipping generation.")
        return

    # Try Pillow
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        log("Pillow not available - creating minimal .ico via script.", "WARN")
        _generate_minimal_ico()
        return

    # Generate a 256x256 PNG icon with the lab theme
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Background circle (dark lab theme)
    margin = 16
    draw.ellipse([margin, margin, size - margin, size - margin],
                 fill=(20, 20, 30, 255), outline=(60, 180, 140, 255), width=6)

    # Lab flask symbol (simplified)
    cx, cy = size // 2, size // 2
    # Flask body
    flask_top = 60
    flask_bottom = 200
    flask_width = 60
    # Neck
    draw.rectangle([cx - 12, flask_top, cx + 12, cy - 10],
                   fill=(60, 180, 140, 255))
    # Body (triangle-like)
    draw.polygon([
        (cx - flask_width, flask_bottom),
        (cx - 18, cy - 5),
        (cx + 18, cy - 5),
        (cx + flask_width, flask_bottom),
    ], fill=(60, 180, 140, 200), outline=(60, 180, 140, 255))
    # Liquid
    draw.polygon([
        (cx - flask_width + 15, flask_bottom - 10),
        (cx - 10, cy + 20),
        (cx + 10, cy + 20),
        (cx + flask_width - 15, flask_bottom - 10),
    ], fill=(80, 220, 160, 180))

    # Text "RE"
    try:
        font = ImageFont.truetype("segoeui.ttf", 42)
    except OSError:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), "RE", font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((cx - tw // 2, cy - th // 2 - 80), "RE",
              fill=(220, 255, 240, 255), font=font)

    # Save PNG
    img.save(icon_png, "PNG")
    log(f"  Generated: {icon_png}")

    # Save ICO (Windows format)
    img.save(icon_ico, "ICO", sizes=[(256, 256), (128, 128), (64, 64),
                                     (48, 48), (32, 32), (16, 16)])
    log(f"  Generated: {icon_ico}")


def _generate_minimal_ico():
    """Generate a minimal 1x1 ICO file as placeholder."""
    import struct
    icon_path = BUILD_DIR / "app.ico"

    # Minimal ICO structure: 1x1 pixel 32-bit RGBA
    ico_data = bytearray()

    # ICO header (6 bytes)
    ico_data += struct.pack("<HHH", 0, 1, 1)  # Reserved, Type=ICO, Count=1

    # Image directory entry (16 bytes)
    img_width = 32
    img_height = 32
    colors = 0  # 0 = no palette
    bmp_size = 40 + (img_width * img_height * 4)  # Header + pixels
    offset = 6 + 16  # ICO header + entry
    ico_data += struct.pack("<BBBBHHII",
                            img_width, img_height, colors, 0,
                            1, 32,  # Planes, BPP
                            bmp_size, offset)

    # BMP info header (40 bytes)
    ico_data += struct.pack("<IIIHHIIIIII",
                            40, img_width, img_height * 2, 1, 32,
                            0, img_width * img_height * 4,
                            0, 0, 0, 0)

    # Pixel data: 32x32 green-filled (lab color)
    r, g, b, a = 20, 180, 130, 255
    for y in range(img_height):
        for x in range(img_width):
            ico_data += struct.pack("BBBB", b, g, r, a)

    icon_path.write_bytes(ico_data)
    log(f"  Generated minimal ICO: {icon_path}")


# ── Step 3: PyInstaller Build ────────────────────
def build_pyinstaller(clean: bool):
    log("Step 3/5: Building with PyInstaller...")
    log("-" * 50)

    dist_exe = DIST_DIR / f"{APP_NAME}.exe"
    dist_portable = DIST_DIR / f"{APP_NAME}_Portable"

    if clean:
        for d in [DIST_DIR, PROJECT_ROOT / "__pycache__"]:
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
                log(f"  Cleaned: {d}")
        for p in PROJECT_ROOT.rglob("*.pyc"):
            p.unlink(missing_ok=True)
        for p in PROJECT_ROOT.rglob("__pycache__"):
            shutil.rmtree(p, ignore_errors=True)
        DIST_DIR.mkdir(parents=True, exist_ok=True)

        # Also clean PyInstaller work dirs
        for d_name in ["build"]:
            d = PROJECT_ROOT / d_name
            # Skip our own build/ directory
            if d == BUILD_DIR:
                # Only clean PyInstaller subdirs
                pi_dir = d / APP_NAME
                if pi_dir.exists():
                    shutil.rmtree(pi_dir, ignore_errors=True)
                continue
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)

    # Run PyInstaller
    spec_file = BUILD_DIR / "pyinstaller.spec"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--clean",
        "--noconfirm",
        "--distpath", str(DIST_DIR),
        "--workpath", str(BUILD_DIR / APP_NAME),
        # --specpath not valid with .spec file in PyInstaller 5.x
        str(spec_file),
    ]

    log(f"  Running: pyinstaller ...")
    t_start = time.time()
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    elapsed = time.time() - t_start

    if result.returncode != 0:
        log("PyInstaller build FAILED!", "ERROR")
        sys.exit(1)

    log(f"  Build completed in {elapsed:.1f}s", "OK")

    # Report output sizes
    if dist_exe.exists():
        size_mb = dist_exe.stat().st_size / (1024 * 1024)
        log(f"  Output: {dist_exe} ({size_mb:.1f} MB)")
    else:
        log(f"  WARNING: {dist_exe} not found!", "WARN")

    if dist_portable.exists():
        total_size = sum(
            f.stat().st_size for f in dist_portable.rglob("*") if f.is_file()
        ) / (1024 * 1024)
        log(f"  Output: {dist_portable} ({total_size:.1f} MB total)")


# ── Step 4: Verify ───────────────────────────────
def verify_build():
    log("Step 4/5: Verifying build artifacts...")
    log("-" * 50)

    dist_exe = DIST_DIR / f"{APP_NAME}.exe"
    if dist_exe.exists():
        log(f"  [OK] {dist_exe.name} exists ({dist_exe.stat().st_size:,} bytes)")
    else:
        log(f"  [FAIL] {dist_exe.name} missing!", "ERROR")

    dist_portable = DIST_DIR / f"{APP_NAME}_Portable"
    if dist_portable.exists():
        file_count = sum(1 for _ in dist_portable.rglob("*") if _.is_file())
        log(f"  [OK] {dist_portable.name}/ exists ({file_count} files)")
    else:
        log(f"  [WARN] {dist_portable.name}/ missing (optional)", "WARN")

    # Quick sanity check: run exe with --help
    if dist_exe.exists():
        log("  Running smoke test (--help)...")
        try:
            result = subprocess.run(
                [str(dist_exe), "--help"],
                capture_output=True, text=True,
                timeout=10, cwd=str(DIST_DIR),
            )
            if "Rule_Endogeny" in (result.stdout + result.stderr):
                log("  Smoke test: PASSED", "OK")
            else:
                log("  Smoke test: unexpected output", "WARN")
                if result.stdout:
                    print(f"    stdout: {result.stdout[:200]}")
        except subprocess.TimeoutExpired:
            log("  Smoke test: TIMEOUT (may be normal for GUI)", "WARN")
        except Exception as e:
            log(f"  Smoke test: {e}", "WARN")


# ── Step 5: NSIS Installer ───────────────────────
def build_installer():
    log("Step 5/5: Building NSIS installer...")
    log("-" * 50)

    nsis_paths = [
        r"C:\Program Files (x86)\NSIS\makensis.exe",
        r"C:\Program Files\NSIS\makensis.exe",
    ]
    makensis = None
    for p in nsis_paths:
        if os.path.exists(p):
            makensis = p
            break

    if not makensis:
        log("NSIS not found. Skipping installer generation.", "WARN")
        log("Install NSIS from: https://nsis.sourceforge.io/Download", "WARN")
        return

    installer_script = BUILD_DIR / "installer.nsi"
    if not installer_script.exists():
        log(f"{installer_script} not found!", "ERROR")
        return

    # NSIS uses paths relative to the script location
    cmd = [makensis, "/V4", str(installer_script)]
    result = subprocess.run(cmd, cwd=str(BUILD_DIR))

    setup_exe = DIST_DIR / f"Rule_Endogeny_Lab_Setup_{APP_VERSION}.exe"
    if result.returncode == 0 and setup_exe.exists():
        size_mb = setup_exe.stat().st_size / (1024 * 1024)
        log(f"  Installer: {setup_exe} ({size_mb:.1f} MB)", "OK")
    else:
        log("Installer generation FAILED!", "WARN")


# ── Main ─────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Rule_Endogeny · Lab — 一键构建脚本"
    )
    parser.add_argument("--clean", action="store_true",
                        help="清理旧产物后重建")
    parser.add_argument("--no-clean", action="store_false",
                        dest="clean", help="保留旧产物")
    parser.add_argument("--skip-test", action="store_true",
                        help="跳过构建后测试")
    parser.add_argument("--verbose", action="store_true",
                        help="详细输出")
    parser.add_argument("--skip-installer", action="store_true",
                        help="跳过 NSIS 安装程序生成")
    args = parser.parse_args()

    log("=" * 60)
    log(f"  Rule_Endogeny · Lab 构建脚本")
    log(f"  Version: {APP_VERSION}")
    log(f"  Project: {PROJECT_ROOT}")
    log("=" * 60)

    t_start = time.time()

    # Step 1: Environment
    nsis_available = check_environment()

    # Step 2: Icon
    generate_icon()

    # Step 3: PyInstaller
    build_pyinstaller(clean=args.clean)

    # Step 4: Verify
    if not args.skip_test:
        verify_build()

    # Step 5: NSIS
    if nsis_available and not args.skip_installer:
        build_installer()

    # Done
    elapsed = time.time() - t_start
    log("=" * 60)
    log(f"  Build complete in {elapsed:.1f}s", "OK")
    log("=" * 60)
    log(f"  Output: {DIST_DIR}")
    for f in sorted(DIST_DIR.iterdir()):
        if f.is_file():
            size_mb = f.stat().st_size / (1024 * 1024)
            print(f"    {f.name} ({size_mb:.1f} MB)")
        elif f.is_dir():
            file_count = sum(1 for _ in f.rglob("*") if _.is_file())
            print(f"    {f.name}/ ({file_count} files)")
    log("=" * 60)


if __name__ == "__main__":
    main()
