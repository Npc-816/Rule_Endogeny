#!/usr/bin/env python3
"""
Rule_Endogeny · Lab — 打包脚本
将构建产物打包为可分发的压缩包。

Usage:
    python build/package.py [--format zip|7z] [--output DIR]

输出:
    dist/Rule_Endogeny_Lab_1.0.0_portable.zip    便携版压缩包
    dist/Rule_Endogeny_Lab_1.0.0_setup.zip       安装版压缩包
"""

import argparse
import os
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
DIST_DIR = PROJECT_ROOT / "dist"
APP_NAME = "Rule_Endogeny_Lab"
APP_VERSION = "1.0.0"


def log(msg: str, level: str = "INFO"):
    tags = {"INFO": "[*]", "OK": "[+]", "WARN": "[!]", "ERROR": "[X]"}
    print(f"{tags.get(level, '[*]')} {msg}")


def package_zip(source_dir: Path, output_path: Path):
    """Package a directory into a zip file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    file_list = []
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=6) as zf:
        for fpath in sorted(source_dir.rglob("*")):
            if fpath.is_file():
                arcname = fpath.relative_to(source_dir.parent)
                zf.write(fpath, arcname)
                file_list.append(str(arcname))

    size_mb = output_path.stat().st_size / (1024 * 1024)
    log(f"  Created: {output_path.name} ({size_mb:.1f} MB, {len(file_list)} files)")
    return output_path


def package_portable():
    """Package the portable version."""
    portable_dir = DIST_DIR / f"{APP_NAME}_Portable"
    if not portable_dir.exists():
        log(f"Portable dir not found: {portable_dir}", "WARN")
        log("Run build.py first to generate the portable build.", "WARN")
        return

    # Create a wrapper directory with proper name
    wrap_dir = DIST_DIR / f"{APP_NAME}_{APP_VERSION}_portable"
    if wrap_dir.exists():
        shutil.rmtree(wrap_dir)

    # Copy portable build
    shutil.copytree(portable_dir, wrap_dir / f"{APP_NAME}_Portable")

    # Add README
    readme_src = BUILD_DIR / "README_BUILD.md"
    if readme_src.exists():
        shutil.copy(readme_src, wrap_dir / "使用说明.md")

    output = DIST_DIR / f"{APP_NAME}_{APP_VERSION}_portable.zip"
    package_zip(wrap_dir, output)

    # Cleanup wrapper
    shutil.rmtree(wrap_dir, ignore_errors=True)


def package_setup():
    """Package setup + portable together."""
    # Just zip the entire dist/ contents
    wrap_dir = DIST_DIR / f"{APP_NAME}_{APP_VERSION}_package"
    if wrap_dir.exists():
        shutil.rmtree(wrap_dir)

    # Collect all dist contents
    for item in DIST_DIR.iterdir():
        if item.name.startswith(wrap_dir.name):
            continue
        if item.is_dir():
            shutil.copytree(item, wrap_dir / item.name)
        else:
            wrap_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, wrap_dir / item.name)

    output = DIST_DIR / f"{APP_NAME}_{APP_VERSION}_package.zip"
    package_zip(wrap_dir, output)

    shutil.rmtree(wrap_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(
        description="Rule_Endogeny · Lab — 打包脚本"
    )
    parser.add_argument("--format", choices=["zip", "7z"], default="zip",
                        help="压缩格式 (default: zip)")
    parser.add_argument("--output", type=Path, default=DIST_DIR,
                        help="输出目录")
    args = parser.parse_args()

    log("=" * 50)
    log(f"  Rule_Endogeny · Lab 打包脚本")
    log(f"  Version: {APP_VERSION}")
    log("=" * 50)

    DIST_DIR.mkdir(parents=True, exist_ok=True)

    package_portable()
    package_setup()

    log("=" * 50)
    log("Package complete!", "OK")
    log(f"  Output: {DIST_DIR}")
    for f in sorted(DIST_DIR.glob("*.zip")):
        log(f"    {f.name}")


if __name__ == "__main__":
    BUILD_DIR = PROJECT_ROOT / "build"
    main()
