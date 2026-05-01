; NSIS installer for Windows Island.
;
; Build steps (on Windows):
;   1. .\packaging\build.ps1                 # produces dist\WindowsIsland\
;   2. makensis packaging\installer.nsi      # produces WindowsIsland-Setup.exe
;
; Or, in one command:
;   .\packaging\build.ps1 -Installer
;
; Requires NSIS 3+ (https://nsis.sourceforge.io/).

!define APP_NAME       "Windows Island"
!define APP_VERSION    "0.1.0"
!define APP_PUBLISHER  "Windows Island contributors"
!define APP_EXE        "WindowsIsland.exe"
!define APP_ID         "WindowsIsland"
!define APP_REG_KEY    "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}"
!define AUTORUN_KEY    "Software\Microsoft\Windows\CurrentVersion\Run"

Unicode True
SetCompressor /SOLID lzma
RequestExecutionLevel user   ; per-user install, no UAC prompt

Name "${APP_NAME}"
OutFile "..\WindowsIsland-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\${APP_ID}"
InstallDirRegKey HKCU "${APP_REG_KEY}" "InstallLocation"
ShowInstDetails show
ShowUninstDetails show

; -- modern UI -------------------------------------------------------------
!include "MUI2.nsh"
!define MUI_ABORTWARNING

!define MUI_PAGE_HEADER_TEXT "${APP_NAME}"
!define MUI_PAGE_HEADER_SUBTEXT "A live-activities overlay for Windows."

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES

; A custom finish page lets the user opt into autostart + launch-now.
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Launch ${APP_NAME} now"
!define MUI_FINISHPAGE_SHOWREADME ""
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Start ${APP_NAME} when I log in"
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION RegisterAutostart
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

; -- install ---------------------------------------------------------------
Section "Install"
  SetOutPath "$INSTDIR"

  ; Copy the entire PyInstaller folder build verbatim.
  File /r "..\dist\WindowsIsland\*.*"

  ; Start Menu shortcut.
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\Uninstall.lnk"   "$INSTDIR\Uninstall.exe"

  ; Add/Remove Programs entry (per-user, HKCU).
  WriteRegStr HKCU "${APP_REG_KEY}" "DisplayName"     "${APP_NAME}"
  WriteRegStr HKCU "${APP_REG_KEY}" "DisplayVersion"  "${APP_VERSION}"
  WriteRegStr HKCU "${APP_REG_KEY}" "Publisher"       "${APP_PUBLISHER}"
  WriteRegStr HKCU "${APP_REG_KEY}" "DisplayIcon"     "$INSTDIR\${APP_EXE}"
  WriteRegStr HKCU "${APP_REG_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${APP_REG_KEY}" "UninstallString" "$INSTDIR\Uninstall.exe"
  WriteRegDWORD HKCU "${APP_REG_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${APP_REG_KEY}" "NoRepair" 1

  WriteUninstaller "$INSTDIR\Uninstall.exe"
SectionEnd

Function RegisterAutostart
  WriteRegStr HKCU "${AUTORUN_KEY}" "${APP_ID}" "$\"$INSTDIR\${APP_EXE}$\""
FunctionEnd

; -- uninstall -------------------------------------------------------------
Section "Uninstall"
  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\Uninstall.lnk"
  RMDir  "$SMPROGRAMS\${APP_NAME}"

  DeleteRegValue HKCU "${AUTORUN_KEY}" "${APP_ID}"
  DeleteRegKey   HKCU "${APP_REG_KEY}"

  ; Remove install directory contents recursively. /r is safe — we never
  ; write user data here; settings live under %APPDATA%\WindowsIsland.
  RMDir /r "$INSTDIR"
SectionEnd
