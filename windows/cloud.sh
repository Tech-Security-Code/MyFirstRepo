#!/bin/bash
set -euo pipefail
cd /work/windows
version=1.0.2903.40
curl -fsSL --retry 3 "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$version/microsoft.web.webview2.$version.nupkg" -o sdk.zip
unzip -q sdk.zip -d sdk
cp sdk/lib/net462/Microsoft.Web.WebView2.{Core,WinForms}.dll .
cp sdk/runtimes/win-x64/native/WebView2Loader.dll .
cp "$(find sdk -iname 'license.txt' -print -quit)" LICENSE.txt
mcs -target:winexe -platform:x64 -out:Nexora.exe -r:System.Windows.Forms -r:System.Drawing \
    -r:Microsoft.Web.WebView2.Core.dll -r:Microsoft.Web.WebView2.WinForms.dll Cloud.cs
makensis -V2 cloud.nsi
file /out/Nexora-Setup.exe | grep 'PE32'
7z l /out/Nexora-Setup.exe | grep Nexora.exe
