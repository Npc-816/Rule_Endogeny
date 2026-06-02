"""
Rule_Endogeny · Lab — 启动器配置管理

读取 config/app.ini 配置文件，提供默认值和类型转换。
支持 Windows INI 格式和 JSON 格式。
"""

import json
import sys
from configparser import ConfigParser
from pathlib import Path
from typing import Any, Dict, Optional


class AppConfig:
    """应用配置管理器。

    优先级:
        1. 命令行参数 (传递给启动器)
        2. config/app.ini
        3. 内置默认值
    """

    # 内置默认值
    DEFAULTS: Dict[str, Dict[str, Any]] = {
        "app": {
            "name": "Rule_Endogeny Lab",
            "version": "1.0.0",
            "description": "Non-equilibrium Steady-State Information Compression System",
            "data_dir": "./data",
            "log_dir": "./logs",
            "temp_dir": "./temp",
        },
        "display": {
            "theme": "dark",                  # dark / light / system
            "font_family": "Segoe UI",
            "font_size": "11",
            "window_width": "1280",
            "window_height": "800",
            "start_maximized": "no",
        },
        "compression": {
            "kl_threshold": "0.1",
            "compression_threshold": "0.05",
            "batch_interval": "60.0",
            "max_batch_size": "10000",
        },
        "rules": {
            "min_confidence": "0.3",
            "max_complexity": "100",
            "prune_interval": "3600",
            "export_format": "json",
        },
        "logging": {
            "level": "INFO",                  # DEBUG / INFO / WARNING / ERROR
            "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            "max_file_size_mb": "10",
            "backup_count": "5",
            "console_output": "yes",
        },
        "performance": {
            "max_memory_mb": "512",
            "gpu_enabled": "auto",            # auto / yes / no
            "thread_count": "auto",
        },
    }

    def __init__(self, config_path: Optional[str] = None):
        """加载配置。

        Args:
            config_path: 配置文件路径，默认 PROJECT_ROOT/config/app.ini
        """
        self._data: Dict[str, Dict[str, str]] = {}

        # 加载默认值
        for section, items in self.DEFAULTS.items():
            self._data[section] = dict(items)

        # 确定配置文件路径
        if config_path:
            cfg_file = Path(config_path)
        else:
            # 查找顺序: config/app.ini > config/app.json
            project_root = Path(__file__).parent.parent
            cfg_ini = project_root / "config" / "app.ini"
            cfg_json = project_root / "config" / "app.json"
            if cfg_ini.exists():
                cfg_file = cfg_ini
            elif cfg_json.exists():
                cfg_file = cfg_json
            else:
                cfg_file = None

        if cfg_file and cfg_file.exists():
            if cfg_file.suffix == ".json":
                self._load_json(cfg_file)
            else:
                self._load_ini(cfg_file)

    def _load_json(self, path: Path):
        """从 JSON 加载配置。"""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for section, items in data.items():
            if section not in self._data:
                self._data[section] = {}
            for k, v in items.items():
                self._data[section][k] = str(v)

    def _load_ini(self, path: Path):
        """从 INI 加载配置（覆盖默认值）。"""
        parser = ConfigParser()
        parser.read(path, encoding="utf-8")
        for section in parser.sections():
            if section not in self._data:
                self._data[section] = {}
            for key, value in parser.items(section):
                self._data[section][key] = value

    def get(self, section: str, key: Optional[str] = None,
            default: Any = None) -> Any:
        """获取配置值。

        Args:
            section: 配置节
            key: 配置键，None 则返回整个节
            default: 默认值

        Returns:
            str 类型的原始值
        """
        if key is None:
            return dict(self._data.get(section, {}))
        return self._data.get(section, {}).get(key, default)

    def get_int(self, section: str, key: str, default: int = 0) -> int:
        """获取整型配置值。"""
        val = self.get(section, key)
        try:
            return int(val)
        except (TypeError, ValueError):
            return default

    def get_float(self, section: str, key: str, default: float = 0.0) -> float:
        """获取浮点型配置值。"""
        val = self.get(section, key)
        try:
            return float(val)
        except (TypeError, ValueError):
            return default

    def get_bool(self, section: str, key: str, default: bool = False) -> bool:
        """获取布尔型配置值。"""
        val = self.get(section, key)
        if isinstance(val, bool):
            return val
        if isinstance(val, str):
            return val.lower() in ("yes", "true", "1", "on", "enable", "enabled")
        return default

    def get_path(self, section: str, key: str,
                 default: Path = Path(".")) -> Path:
        """获取路径配置值（相对路径转为绝对路径）。"""
        val = self.get(section, key)
        if val is None:
            return default
        p = Path(val)
        if not p.is_absolute():
            project_root = Path(__file__).parent.parent
            p = (project_root / p).resolve()
        return p

    def items(self, section: str):
        """遍历指定节的所有键值对。"""
        return self._data.get(section, {}).items()

    def sections(self):
        """返回所有配置节名称。"""
        return list(self._data.keys())

    def to_dict(self) -> Dict[str, Dict[str, str]]:
        """导出为嵌套字典。"""
        return {s: dict(items) for s, items in self._data.items()}

    def __repr__(self):
        return f"AppConfig(sections={self.sections()})"


# ── 全局实例（按需创建） ──────────────────────────
_config_instance: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """获取全局配置实例。"""
    global _config_instance
    if _config_instance is None:
        _config_instance = AppConfig()
    return _config_instance
