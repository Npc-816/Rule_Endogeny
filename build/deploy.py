#!/usr/bin/env python3
"""
Rule_Endogeny · Lab — 部署脚本
将构建产物部署到指定位置（本地测试安装）。

Usage:
    python build/deploy.py --target "C:/Program Files/Rule_Endogeny_Lab"
    python build/deploy.py --portable                  # 便携模式（当前目录）
    python build/deploy.py --check                     # 检查部署状态

部署策略:
    1. 检查目标目录是否已有旧版本
    2. 备份旧版本（可选）
    3. 复制文件到目标位置
    4. 创建快捷方式
    5. 写入注册表（可选）
"""

import argparse
import os
import shutil
import sys
import winreg
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
DIST_DIR = PROJECT_ROOT / "dist"
APP_NAME = "Rule_Endogeny_Lab"
APP_VERSION = "1.0.0"


def log(msg: str, level: str = "INFO"):
    tags = {"INFO": "[*]", "OK": "[+]", "WARN": "[!]", "ERROR": "[X]"}
    print(f"{tags.get(level, '[*]')} {msg}")


def check_deployment(target_dir: Path):
    """Check if the application is deployed correctly."""
    log("=" * 50)
    log(f"  Deployment Check: {target_dir}")
    log("=" * 50)

    issues = []
    checks = [
        (target_dir.exists(), "Target directory exists"),
        ((target_dir / f"{APP_NAME}.exe").exists(), "Main executable exists"),
        (len(list(target_dir.rglob("*.exe"))) > 0, "Has executable files"),
    ]

    for ok, desc in checks:
        status = "OK" if ok else "FAIL"
        log(f"  [{status}] {desc}")
        if not ok:
            issues.append(desc)

    if issues:
        log(f"  {len(issues)} issue(s) found.", "WARN")
    else:
        log("  All checks passed!", "OK")
    log("=" * 50)
    return len(issues) == 0


def deploy_to(target_dir: Path, quiet: bool = False):
    """Deploy the portable build to the target directory."""
    source_dir = DIST_DIR / f"{APP_NAME}_Portable"

    if not source_dir.exists():
        log(f"Build not found: {source_dir}", "ERROR")
        log("Run build.py first!", "ERROR")
        return False

    # Check if target exists
    if target_dir.exists():
        backup_dir = target_dir.parent / f"{target_dir.name}.bak_{datetime.now():%Y%m%d_%H%M%S}"
        log(f"Existing installation found, backing up to: {backup_dir}")
        shutil.move(str(target_dir), str(backup_dir))

    # Create target directory
    target_dir.mkdir(parents=True, exist_ok=True)
    log(f"Deploying to: {target_dir}")

    # Copy files
    file_count = 0
    for item in source_dir.iterdir():
        dest = target_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest, dirs_exist_ok=True)
            file_count += sum(1 for _ in dest.rglob("*") if _.is_file())
        else:
            shutil.copy2(item, dest)
            file_count += 1

    log(f"  Copied {file_count} files", "OK")

    # Also copy the standalone exe if available
    standalone_exe = DIST_DIR / f"{APP_NAME}.exe"
    if standalone_exe.exists() and not (target_dir / f"{APP_NAME}.exe").exists():
        shutil.copy2(standalone_exe, target_dir / f"{APP_NAME}.exe")
        log(f"  Copied standalone: {APP_NAME}.exe")

    # Create desktop shortcut
    _create_shortcut(
        target=target_dir / f"{APP_NAME}.exe",
        shortcut=Path.home() / "Desktop" / "Rule_Endogeny · Lab.lnk",
        description="Non-equilibrium Steady-State Information Compression System",
    )

    # Create start menu shortcut
    start_menu = Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    _create_shortcut(
        target=target_dir / f"{APP_NAME}.exe",
        shortcut=start_menu / "Rule_Endogeny Lab" / "Rule_Endogeny · Lab.lnk",
        description="Rule_Endogeny · Lab",
    )

    # Registry (optional)
    _write_registry(target_dir)

    return True


def _create_shortcut(target: Path, shortcut: Path, description: str = ""):
    """Create a Windows shortcut (.lnk)."""
    try:
        import pythoncom
        from win32com.client import Dispatch
    except ImportError:
        log("pywin32 not available - shortcut creation skipped.", "WARN")
        return

    shortcut.parent.mkdir(parents=True, exist_ok=True)

    pythoncom.CoInitialize()
    try:
        shell = Dispatch("WScript.Shell")
        scut = shell.CreateShortcut(str(shortcut))
        scut.TargetPath = str(target)
        scut.WorkingDirectory = str(target.parent)
        scut.Description = description
        scut.IconLocation = str(target)
        scut.Save()
        log(f"  Shortcut: {shortcut}", "OK")
    finally:
        pythoncom.CoUninitialize()


def _write_registry(target_dir: Path):
    """Write application registry entries."""
    try:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\App Paths\Rule_Endogeny_Lab.exe"
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path)
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(target_dir / f"{APP_NAME}.exe"))
        winreg.SetValueEx(key, "Path", 0, winreg.REG_SZ, str(target_dir))
        winreg.CloseKey(key)
        log("  Registry entries written.", "OK")
    except Exception as e:
        log(f"  Registry write skipped: {e}", "WARN")


def main():
    parser = argparse.ArgumentParser(
        description="Rule_Endogeny · Lab — 部署脚本"
    )
    parser.add_argument("--target", type=Path,
                        default=Path("C:/Program Files/Rule_Endogeny_Lab"),
                        help="部署目标目录")
    parser.add_argument("--portable", action="store_true",
                        help="便携模式（部署到当前项目 dist 目录）")
    parser.add_argument("--check", action="store_true",
                        help="仅检查部署状态")
    args = parser.parse_args()

    if args.portable:
        target = DIST_DIR / f"{APP_NAME}_deployed"
    else:
        target = args.target

    if args.check:
        ok = check_deployment(target)
        sys.exit(0 if ok else 1)
    else:
        success = deploy_to(target)
        if success:
            check_deployment(target)
            log("=" * 50)
            log("Deployment complete!", "OK")
            log(f"  Launch: {target / f'{APP_NAME}.exe'}")
            log("=" * 50)
        else:
            sys.exit(1)


if __name__ == "__main__":
    main()
