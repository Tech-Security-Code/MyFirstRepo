#!/usr/bin/env bash
set -euo pipefail
export WINEPREFIX=/tmp/test-windows
export WINEDEBUG=-all
export WINEDLLOVERRIDES="mscoree,mshtml="
wineboot --init
wineserver -w
dest='C:\NexoraTest'
timeout 90 wine /out/Nexora-Setup.exe /S "/D=$dest"
wineserver -w
cd "$WINEPREFIX/drive_c/NexoraTest"
for file in Nexora.exe Microsoft.Web.WebView2.Core.dll Microsoft.Web.WebView2.WinForms.dll WebView2Loader.dll LICENSE.txt; do
    cmp "$file" "/work/windows/$file"
    echo "Installer copied matching file: $file"
done
test -s Uninstall.exe
wine reg query 'HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\NexoraCloud' /reg:32 /v DisplayName | grep 'Nexora AI'
echo 'Wine installer verification passed'
touch /verified-installer
