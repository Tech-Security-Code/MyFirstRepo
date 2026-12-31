Unicode true
Name "Nexora AI"
OutFile "/out/Nexora-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\NexoraCloud"
RequestExecutionLevel user
SetCompressor /SOLID lzma
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Section "Nexora"
  SetOutPath "$INSTDIR"
  File "Nexora.exe"
  File "Microsoft.Web.WebView2.Core.dll"
  File "Microsoft.Web.WebView2.WinForms.dll"
  File "WebView2Loader.dll"
  File "LICENSE.txt"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\Nexora AI.lnk" "$INSTDIR\Nexora.exe"
  CreateShortcut "$SMPROGRAMS\Nexora AI.lnk" "$INSTDIR\Nexora.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NexoraCloud" "DisplayName" "Nexora AI"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NexoraCloud" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  IfSilent done
  Exec '"$INSTDIR\Nexora.exe"'
  done:
SectionEnd
Section "Uninstall"
  Delete "$DESKTOP\Nexora AI.lnk"
  Delete "$SMPROGRAMS\Nexora AI.lnk"
  Delete "$INSTDIR\Nexora.exe"
  Delete "$INSTDIR\Microsoft.Web.WebView2.Core.dll"
  Delete "$INSTDIR\Microsoft.Web.WebView2.WinForms.dll"
  Delete "$INSTDIR\WebView2Loader.dll"
  Delete "$INSTDIR\LICENSE.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NexoraCloud"
SectionEnd
