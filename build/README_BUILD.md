# Rule_Endogeny · Lab — 构建与打包指南

## 概述

本文档说明如何将 Rule_Endogeny · Lab 项目打包成独立的 Windows 桌面应用程序。

## 前置条件

| 工具 | 最低版本 | 用途 | 下载 |
|------|---------|------|------|
| Python | 3.9+ | 运行环境 | [python.org](https://www.python.org/downloads/) |
| PyInstaller | 5.0+ | 打包工具 | `pip install pyinstaller` |
| numpy | 1.21+ | 数值计算 | `pip install numpy` |
| Pillow | 9.0+ | 图标生成 (可选) | `pip install Pillow` |
| NSIS | 3.0+ | 安装程序 (可选) | [nsis.sourceforge.io](https://nsis.sourceforge.io/Download) |
| pywin32 | 300+ | 快捷方式创建 (可选) | `pip install pywin32` |

---

## 快速开始

### 一键构建

```powershell
cd X:\Rule_Endogeny
python build/build.py
```

执行后会在 `dist/` 目录生成：

- `Rule_Endogeny_Lab.exe` — 单文件可执行程序
- `Rule_Endogeny_Lab_Portable/` — 便携版目录（含所有依赖）
- `Rule_Endogeny_Lab_Setup_1.0.0.exe` — 安装程序（需 NSIS）

### 构建选项

```powershell
# 清理旧产物后重建
python build/build.py --clean

# 跳过构建后测试
python build/build.py --skip-test

# 跳过安装程序生成
python build/build.py --skip-installer

# 详细输出
python build/build.py --verbose
```

---

## 分步构建

### 第一步：检查环境

```powershell
python build/build.py --skip-test --skip-installer
```

构建脚本会自动检测 Python、pip、PyInstaller、numpy 是否已安装，并尝试自动安装缺失项。

### 第二步：生成图标

构建脚本自动执行。图标文件 `build/app.ico` 和 `build/app.png` 会在构建时自动生成。

如果想**自定义图标**：

1. 准备一张 256×256 的 PNG 图标
2. 替换 `build/app.png`
3. 使用 [ConvertICO](https://convertico.com/) 或 Pillow 生成 `build/app.ico`
4. 重新构建

### 第三步：PyInstaller 打包

自动执行。手动运行：

```powershell
pyinstaller --clean --noconfirm build/pyinstaller.spec
```

打包配置说明：

- **单文件模式**：`Rule_Endogeny_Lab.exe` 包含所有依赖，无需安装 Python
- **隐藏控制台**：纯 GUI 应用，无黑框
- **UPX 压缩**：减小可执行文件体积
- **排除无用模块**：`test`, `pip`, `setuptools` 等

### 第四步：验证产物

构建脚本会自动执行烟雾测试：

- 检查可执行文件是否存在
- 运行 `--help` 验证启动是否正常

### 第五步：生成安装程序（可选）

```powershell
# 需要先安装 NSIS
makensis /V4 build/installer.nsi
```

安装程序功能：

- 一键安装到 `C:\Program Files\Rule_Endogeny_Lab`
- 自动创建桌面快捷方式
- 自动创建开始菜单快捷方式
- 文件关联 (.relab)
- 生成卸载程序

---

## 目录结构

```
Rule_Endogeny/
├── build/                     # 打包配置
│   ├── pyinstaller.spec       # PyInstaller 配置
│   ├── installer.nsi          # NSIS 安装脚本
│   ├── build.py               # 一键构建脚本
│   ├── package.py             # 打包脚本
│   ├── deploy.py              # 部署脚本
│   ├── app.ico                # 应用图标
│   ├── app.png                # 应用图标 (PNG)
│   └── README_BUILD.md        # 本文件
│
├── dist/                      # 构建产物（自动生成）
│   ├── Rule_Endogeny_Lab.exe  # 单文件可执行程序
│   ├── Rule_Endogeny_Lab_Portable/  # 便携版
│   └── Rule_Endogeny_Lab_Setup_1.0.0.exe  # 安装程序
│
├── launcher/                  # 启动器
│   ├── __main__.py            # 入口
│   ├── config.py              # 配置管理
│   └── utils.py               # 工具函数
│
├── config/
│   ├── __init__.py            # 系统配置
│   └── app.ini                # 应用配置文件
│
├── core/                      # 核心模块
├── lab/                       # 实验室 GUI
├── data/                      # 用户数据
├── logs/                      # 应用日志
└── temp/                      # 临时文件
```

---

## 启动器

启动器提供三个层次的功能：

### 1. 环境自检

```powershell
python -m launcher --version
```

自动检测 Python 版本 (≥3.9)、tkinter、numpy，缺失依赖自动安装。

### 2. 配置加载

启动器读取 `config/app.ini`，支持所有压缩参数和界面设置的自定义。

### 3. 多模式启动

```powershell
# 实验室 GUI（默认）
python -m launcher

# 演示模式
python -m launcher --demo

# 交互模式
python -m launcher --interactive

# 自定义配置
python -m launcher --config my_config.json --data-dir D:/MyData
```

---

## 部署

### 本地测试安装

```powershell
# 安装到 Program Files
python build/deploy.py --target "C:/Program Files/Rule_Endogeny_Lab"

# 便携模式（项目目录内）
python build/deploy.py --portable

# 检查部署状态
python build/deploy.py --check
```

### 分发包

```powershell
python build/package.py
```

生成：

- `dist/Rule_Endogeny_Lab_1.0.0_portable.zip` — 解压即用
- `dist/Rule_Endogeny_Lab_1.0.0_package.zip` — 完整分发包

---

## 常见问题

### Q: 构建后 exe 文件很大怎么办？

默认 UPX 压缩已启用。如果仍偏大：

1. 检查 `pyinstaller.spec` 中 `excludes` 列表，添加更多不需要的模块
2. 使用 venv 虚拟环境，只安装项目实际依赖
3. 考虑使用 `--onedir` 模式（目录版）而非 `--onefile`

### Q: 打包后 tkinter 报错？

确保 PyInstaller 正确收集了 tkinter：

1. 检查 `hiddenimports` 中是否包含 `tkinter`、`tkinter.ttk` 等
2. Windows 上确保系统安装了 tcl/tk（Python 安装时勾选）

### Q: NSIS 安装程序生成失败？

1. 确认 NSIS 已安装且 `makensis.exe` 在 PATH 中
2. 检查 `installer.nsi` 中路径是否正确
3. 手动运行：`"C:\Program Files (x86)\NSIS\makensis.exe" /V4 build/installer.nsi`

### Q: 如何更新版本号？

修改以下文件中的版本号：

- `setup.py` → `version="1.0.0"`
- `build/build.py` → `APP_VERSION = "1.0.0"`
- `build/installer.nsi` → `!define PRODUCT_VERSION "1.0.0"`
- `config/app.ini` → `version = 1.0.0`
- `build/package.py` → `APP_VERSION = "1.0.0"`

---

## 技术细节

### PyInstaller 配置要点

| 配置项 | 值 | 说明 |
|--------|-----|------|
| `console` | `False` | 隐藏控制台窗口 |
| `upx` | `True` | UPX 压缩 |
| `icon` | `app.ico` | 应用图标 |
| `name` | `Rule_Endogeny_Lab` | 输出文件名 |
| `excludes` | `test`, `pip`, ... | 排除无用模块 |

### 依赖收集

PyInstaller 自动分析 imports，但以下模块需要显式声明：

- `tkinter.ttk`、`tkinter.scrolledtext` 等动态导入的 tkinter 子模块
- `numpy.core._methods` 等 numpy 内部模块
- 所有 `config/`、`core/`、`lab/` 子包

### 体积优化

1. **UPX 压缩**：压缩 .pyd 和 .dll 文件
2. **排除无用模块**：排除 test、pip、setuptools 等
3. **虚拟环境隔离**：在 venv 中只安装 numpy 等必须依赖
