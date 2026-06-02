; ───────────────────────────────────────────────────
; Rule_Endogeny · Lab 安装脚本 (NSIS)
;
; 使用前提: 安装 NSIS (https://nsis.sourceforge.io)
; 构建命令:
;   makensis /V4 build/installer.nsi
; ───────────────────────────────────────────────────

; ── 安装程序基本信息 ──────────────────────────────
!define PRODUCT_NAME      "Rule_Endogeny Lab"
!define PRODUCT_VERSION   "1.0.0"
!define PRODUCT_PUBLISHER "Rule_Endogeny · Lab"
!define PRODUCT_WEB_SITE  "https://github.com/rule-endogeny/lab"
!define PRODUCT_DIR_REGKEY "Software\Microsoft\Windows\CurrentVersion\App Paths\Rule_Endogeny_Lab.exe"
!define PRODUCT_UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_NAME}"

SetCompressor /SOLID lzma
SetCompressorDictSize 64

; ── 界面设置 ──────────────────────────────────────
!include "MUI2.nsh"

!define MUI_ABORTWARNING
!define MUI_ICON "..\build\app.ico"
!define MUI_UNICON "..\build\app.ico"

; 欢迎页面
!insertmacro MUI_PAGE_WELCOME
; 许可协议页面（可选）
; !insertmacro MUI_PAGE_LICENSE "..\LICENSE"
; 安装目录选择
!insertmacro MUI_PAGE_DIRECTORY
; 组件选择页面
!insertmacro MUI_PAGE_COMPONENTS
; 安装进度页面
!insertmacro MUI_PAGE_INSTFILES
; 完成页面
!define MUI_FINISHPAGE_RUN "$INSTDIR\Rule_Endogeny_Lab.exe"
!define MUI_FINISHPAGE_RUN_TEXT "启动 Rule_Endogeny · Lab"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\README_BUILD.md"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "查看使用说明"
!insertmacro MUI_PAGE_FINISH

; 卸载页面
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "English"

; ── 安装器属性 ────────────────────────────────────
Name "${PRODUCT_NAME} ${PRODUCT_VERSION}"
OutFile "..\dist\Rule_Endogeny_Lab_Setup_${PRODUCT_VERSION}.exe"
InstallDir "$PROGRAMFILES\Rule_Endogeny_Lab"
InstallDirRegKey HKLM "${PRODUCT_DIR_REGKEY}" ""
ShowInstDetails show
ShowUninstDetails show
BrandingText "${PRODUCT_PUBLISHER}"
RequestExecutionLevel admin

; ── 安装区段 ──────────────────────────────────────
Section "核心程序 (必须)" SEC01
  SectionIn RO
  SetOutPath "$INSTDIR"

  ; 主程序
  File "..\dist\Rule_Endogeny_Lab.exe"
  ; 便携版（作为依赖备用）
  File /r /x "*.pyc" /x "__pycache__" "..\dist\Rule_Endogeny_Lab_Portable\*.*"

  ; 配置文件
  SetOutPath "$INSTDIR\config"
  File "..\config\app.ini"

  ; 创建数据目录（空目录占位）
  CreateDirectory "$INSTDIR\data"
  CreateDirectory "$INSTDIR\logs"
  CreateDirectory "$INSTDIR\temp"

  ; 文档
  SetOutPath "$INSTDIR"
  File "..\README.md"
  File "..\build\README_BUILD.md"
SectionEnd

Section "桌面快捷方式" SEC02
  CreateShortCut "$DESKTOP\Rule_Endogeny · Lab.lnk" "$INSTDIR\Rule_Endogeny_Lab.exe" "" "$INSTDIR\Rule_Endogeny_Lab.exe" 0
SectionEnd

Section "开始菜单快捷方式" SEC03
  CreateDirectory "$SMPROGRAMS\Rule_Endogeny Lab"
  CreateShortCut "$SMPROGRAMS\Rule_Endogeny Lab\Rule_Endogeny · Lab.lnk" "$INSTDIR\Rule_Endogeny_Lab.exe" "" "$INSTDIR\Rule_Endogeny_Lab.exe" 0
  CreateShortCut "$SMPROGRAMS\Rule_Endogeny Lab\卸载 Rule_Endogeny Lab.lnk" "$INSTDIR\uninst.exe" "" "$INSTDIR\uninst.exe" 0
SectionEnd

Section "文件关联 (.relab)" SEC04
  WriteRegStr HKCR ".relab" "" "Rule_Endogeny.Lab.1"
  WriteRegStr HKCR "Rule_Endogeny.Lab.1" "" "Rule_Endogeny · Lab 实验文件"
  WriteRegStr HKCR "Rule_Endogeny.Lab.1\shell\open\command" "" '"$INSTDIR\Rule_Endogeny_Lab.exe" "%1"'
  WriteRegStr HKCR "Rule_Endogeny.Lab.1\DefaultIcon" "" '"$INSTDIR\Rule_Endogeny_Lab.exe",0'
SectionEnd

Section -Post
  ; 写入注册表信息
  WriteRegStr HKLM "${PRODUCT_DIR_REGKEY}" "" "$INSTDIR\Rule_Endogeny_Lab.exe"
  WriteRegStr HKLM "${PRODUCT_DIR_REGKEY}" "Path" "$INSTDIR"
  WriteRegStr HKLM "${PRODUCT_UNINST_KEY}" "DisplayName" "$(^Name)"
  WriteRegStr HKLM "${PRODUCT_UNINST_KEY}" "UninstallString" "$INSTDIR\uninst.exe"
  WriteRegStr HKLM "${PRODUCT_UNINST_KEY}" "DisplayIcon" "$INSTDIR\Rule_Endogeny_Lab.exe"
  WriteRegStr HKLM "${PRODUCT_UNINST_KEY}" "DisplayVersion" "${PRODUCT_VERSION}"
  WriteRegStr HKLM "${PRODUCT_UNINST_KEY}" "Publisher" "${PRODUCT_PUBLISHER}"
  WriteRegStr HKLM "${PRODUCT_UNINST_KEY}" "URLInfoAbout" "${PRODUCT_WEB_SITE}"
  WriteRegDWORD HKLM "${PRODUCT_UNINST_KEY}" "NoModify" 0x00000001
  WriteRegDWORD HKLM "${PRODUCT_UNINST_KEY}" "NoRepair" 0x00000001

  ; 计算安装大小
  WriteRegDWORD HKLM "${PRODUCT_UNINST_KEY}" "EstimatedSize" 0x00002800

  ; 创建卸载程序
  WriteUninstaller "$INSTDIR\uninst.exe"
SectionEnd

; ── 卸载区段 ──────────────────────────────────────
Section Uninstall
  ; 删除程序文件
  RMDir /r "$INSTDIR"

  ; 删除快捷方式
  Delete "$DESKTOP\Rule_Endogeny · Lab.lnk"
  RMDir /r "$SMPROGRAMS\Rule_Endogeny Lab"

  ; 删除注册表
  DeleteRegKey HKLM "${PRODUCT_UNINST_KEY}"
  DeleteRegKey HKLM "${PRODUCT_DIR_REGKEY}"
  DeleteRegKey HKCR ".relab"
  DeleteRegKey HKCR "Rule_Endogeny.Lab.1"

  SetAutoClose true
SectionEnd

; ── 组件描述 ──────────────────────────────────────
!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC01} "Rule_Endogeny · Lab 核心程序文件，这是运行实验室所必需的。"
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC02} "在桌面上创建 Rule_Endogeny · Lab 的快捷方式。"
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC03} "在开始菜单中创建程序组和快捷方式。"
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC04} "关联 .relab 文件类型，双击 .relab 文件可直接在实验室中打开。"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ── 安装前检查 ────────────────────────────────────
Function .onInit
  ; 检查是否已安装
  ReadRegStr $R0 HKLM "${PRODUCT_UNINST_KEY}" "UninstallString"
  StrCmp $R0 "" done
  MessageBox MB_OKCANCEL|MB_ICONEXCLAMATION \
    "${PRODUCT_NAME} 已经安装。$\n$\n请先卸载已有版本，或点击取消退出。" \
    IDOK uninst
  Abort
uninst:
  ExecWait '$R0 /S _?=$INSTDIR'
  Goto done
done:
FunctionEnd
