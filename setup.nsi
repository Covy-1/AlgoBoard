Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
Name "Covy 白板练习室"
OutFile "Covy-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\Covy"
InstallDirRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Covy" "InstallLocation"
RequestExecutionLevel user
SetCompressor zlib

!define MUI_ICON "logo.ico"
!define MUI_UNICON "logo.ico"
!define MUI_WELCOMEPAGE_TITLE "安装 Covy 白板练习室"
!define MUI_DIRECTORYPAGE_TEXT_TOP "请选择 Covy 的安装位置。可切换到 D 盘、E 盘或其他有写入权限的目录。"
!define MUI_WELCOMEPAGE_TEXT "为刷过 Hot 100、希望从空白开始复习算法的你而设计。$\r$\n$\r$\n内置 Python、Java、C 和 C++ 工具链，无需另外配置。应用不附带题库，安装后请自行导入或创建。$\r$\n$\r$\n升级前请关闭已打开的 Covy。"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Covy.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "请使用 Windows x64 系统。"
    Abort
  ${EndIf}
FunctionEnd
Section
 SetShellVarContext current
 SetOutPath "$INSTDIR"
 File /r "payload\*"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 ${GetParameters} $0
 ClearErrors
 ${GetOptions} $0 "/TEST" $1
 IfErrors normal done
 normal:
 Delete "$DESKTOP\AlgoBoard.lnk"
 Delete "$SMPROGRAMS\AlgoBoard.lnk"
 DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AlgoBoard"
 CreateShortCut "$DESKTOP\Covy.lnk" "$INSTDIR\Covy.exe"
 CreateShortCut "$SMPROGRAMS\Covy.lnk" "$INSTDIR\Covy.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Covy" "InstallLocation" "$INSTDIR"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Covy" "DisplayName" "Covy 白板练习室"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Covy" "DisplayIcon" "$INSTDIR\Covy.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Covy" "DisplayVersion" "1.0.0"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Covy" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 done:
SectionEnd
Section "Uninstall"
 SetShellVarContext current
 Delete "$DESKTOP\Covy.lnk"
 Delete "$SMPROGRAMS\Covy.lnk"
 DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Covy"
 !include "uninstall.nsh"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
SectionEnd


