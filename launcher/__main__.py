"""
Rule_Endogeny · Lab — 启动器主入口

用法:
    python -m launcher [options]

启动策略:
    1. 检测 Python 环境 (3.9+)
    2. 检测并安装缺失依赖
    3. 加载配置
    4. 启动实验室 GUI
"""

import argparse
import sys
import os
from pathlib import Path

# ── 项目根路径 ───────────────────────────────────
LAUNCHER_DIR = Path(__file__).parent
PROJECT_ROOT = LAUNCHER_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT))


def check_python():
    """检查 Python 版本，如不满足则提示安装。"""
    vi = sys.version_info
    if vi < (3, 9):
        print("=" * 60)
        print("  Rule_Endogeny · Lab 需要 Python 3.9 或更高版本。")
        print(f"  当前版本: Python {vi.major}.{vi.minor}.{vi.micro}")
        print()
        print("  请从以下地址下载安装:")
        print("  https://www.python.org/downloads/")
        print("=" * 60)
        sys.exit(1)
    return True


def check_dependencies():
    """检测核心依赖并尝试安装缺失项。"""
    deps = {
        "numpy": "numpy>=1.21.0",
        "tkinter": None,  # 内置，仅检查可用性
    }

    # 先检查 tkinter
    try:
        import tkinter
    except ImportError:
        print("[错误] tkinter 不可用。")
        print("  Linux: sudo apt-get install python3-tk")
        print("  macOS: brew install python-tk")
        print("  Windows: 请重新安装 Python 并确保勾选 tcl/tk 组件")
        return False

    # 检查 numpy
    try:
        import numpy
    except ImportError:
        print("[信息] numpy 未安装，正在安装...")
        import subprocess
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "numpy>=1.21.0"],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            print(f"[错误] numpy 安装失败: {result.stderr}")
            return False
        print("[成功] numpy 已安装。")

    return True


def load_app_config():
    """加载应用配置 (config/app.ini)。"""
    from launcher.config import AppConfig
    return AppConfig()


def setup_logging(config):
    """配置日志输出。"""
    from launcher.utils import setup_file_logger
    log_dir = PROJECT_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return setup_file_logger(log_dir, config)


def launch_lab(args, config):
    """启动实验室 GUI。"""
    from lab.main import main as lab_main

    # 传递命令行参数到 lab
    sys.argv = [sys.argv[0]]
    if args.config:
        sys.argv.extend(["--config", args.config])
    if args.data_dir:
        sys.argv.extend(["--data-dir", args.data_dir])

    lab_main()


def main():
    parser = argparse.ArgumentParser(
        description="Rule_Endogeny · Lab — 桌面应用启动器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m launcher                          # 启动实验室 GUI
  python -m launcher --config my_config.json  # 指定配置
  python -m launcher --data-dir D:/MyData     # 指定数据目录
  python -m launcher --demo                   # 运行 demo
  python -m launcher --version                # 显示版本
        """,
    )
    parser.add_argument("--config", type=str, default=None,
                        help="配置文件路径 (JSON)")
    parser.add_argument("--data-dir", type=str, default=None,
                        help="数据目录路径")
    parser.add_argument("--demo", action="store_true",
                        help="运行 demo 模式")
    parser.add_argument("--interactive", action="store_true",
                        help="交互模式")
    parser.add_argument("--version", action="store_true",
                        help="显示版本信息")
    parser.add_argument("--no-check", action="store_true",
                        help="跳过环境检查")
    args = parser.parse_args()

    if args.version:
        from config import VERSION
        print(f"Rule_Endogeny · Lab v{VERSION}")
        return

    # 环境检查
    if not args.no_check:
        check_python()
        if not check_dependencies():
            sys.exit(1)

    # 加载配置
    config = load_app_config()

    # 设置日志
    logger = setup_logging(config)

    # 打印启动信息
    print("=" * 60)
    print("  Rule_Endogeny · Lab")
    print("  Non-equilibrium Steady-State Information Compression")
    print(f"  Version: {config.get('app', {}).get('version', '1.0.0')}")
    print("=" * 60)

    # 根据模式启动
    if args.demo:
        from __main__ import run_demo
        from core.orchestrator import RuleEndogenyOrchestrator
        orch = RuleEndogenyOrchestrator(
            data_dir=args.data_dir or str(PROJECT_ROOT / "data"),
            config={},
        )
        orch.start()
        try:
            run_demo(orch)
        finally:
            orch.stop()
    elif args.interactive:
        from __main__ import run_interactive
        from core.orchestrator import RuleEndogenyOrchestrator
        orch = RuleEndogenyOrchestrator(
            data_dir=args.data_dir or str(PROJECT_ROOT / "data"),
            config={},
        )
        orch.start()
        try:
            run_interactive(orch)
        finally:
            orch.stop()
    else:
        launch_lab(args, config)


if __name__ == "__main__":
    main()
