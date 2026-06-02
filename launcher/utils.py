"""
Rule_Endogeny · Lab — 启动器工具函数

日志设置、环境检测、路径管理。
"""

import logging
import os
import platform
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


def get_system_info() -> dict:
    """获取系统信息。"""
    return {
        "os": platform.system(),
        "os_version": platform.version(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "machine": platform.machine(),
        "processor": platform.processor(),
        "hostname": platform.node(),
    }


def ensure_directories(config=None) -> dict:
    """确保应用所需的目录都存在。

    Returns:
        dict: {"data": Path, "logs": Path, "temp": Path}
    """
    from launcher.config import AppConfig
    if config is None:
        config = AppConfig()

    project_root = Path(__file__).parent.parent

    dirs = {
        "data": project_root / "data",
        "logs": project_root / "logs",
        "temp": project_root / "temp",
    }

    for name, path in dirs.items():
        path.mkdir(parents=True, exist_ok=True)

    return dirs


def setup_file_logger(log_dir: Path, config=None,
                      level: str = "INFO") -> logging.Logger:
    """设置文件日志记录器。

    Args:
        log_dir: 日志目录
        config: AppConfig 实例
        level: 日志级别

    Returns:
        logging.Logger: 根 logger
    """
    logger = logging.getLogger("Rule_Endogeny")

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # 格式
    fmt_str = "%(asctime)s [%(levelname)-7s] %(name)s: %(message)s"
    formatter = logging.Formatter(fmt_str, datefmt="%Y-%m-%d %H:%M:%S")

    # 文件 handler（按日期命名）
    today = datetime.now().strftime("%Y%m%d")
    log_file = log_dir / f"lab_{today}.log"
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)
    logger.addHandler(file_handler)

    # 控制台 handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)
    logger.addHandler(console_handler)

    logger.info(f"Logging initialized: {log_file}")
    return logger


def check_python_version(min_major: int = 3, min_minor: int = 9) -> bool:
    """检查 Python 版本是否满足最低要求。"""
    vi = sys.version_info
    return vi.major > min_major or (vi.major == min_major and vi.minor >= min_minor)


def get_app_data_dir() -> Path:
    """获取用户数据目录（遵循操作系统约定）。

    Windows: %APPDATA%/Rule_Endogeny_Lab
    Linux:   ~/.config/Rule_Endogeny_Lab
    macOS:   ~/Library/Application Support/Rule_Endogeny_Lab
    """
    system = platform.system()
    if system == "Windows":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "Rule_Endogeny_Lab"
    elif system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "Rule_Endogeny_Lab"
    else:
        return Path.home() / ".config" / "Rule_Endogeny_Lab"


def is_running_as_exe() -> bool:
    """判断当前是否作为 PyInstaller 打包的 exe 运行。"""
    return getattr(sys, "frozen", False)


def get_runtime_path(relative_path: str) -> Path:
    """获取运行时文件路径（兼容 exe 和源码运行）。

    打包时文件在 sys._MEIPASS，源码时在项目根目录。
    """
    if is_running_as_exe():
        base = Path(sys._MEIPASS)
        return base / relative_path
    else:
        return Path(__file__).parent.parent / relative_path
