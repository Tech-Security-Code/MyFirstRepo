$ErrorActionPreference = 'Stop'
$dest = 'build\windows'
New-Item -Path $dest -ItemType Directory -Force | Out-Null
nuget install python -Version 3.12.9 -OutputDirectory build -NonInteractive -Source https://api.nuget.org/v3/index.json
if ($LASTEXITCODE) { throw 'Python acquisition failed' }
Copy-Item 'build\python.3.12.9\tools' "$dest\runtime" -Recurse
& "$dest\runtime\python.exe" -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
python -m scripts.assets
if ($LASTEXITCODE) { throw 'Asset installation failed' }
Copy-Item app,scripts,migrations,alembic.ini,README.md,requirements.txt -Destination $dest -Recurse
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /out:build\windows\Nexora.exe windows\Launcher.cs
if ($LASTEXITCODE) { throw 'Compilation failed' }
Push-Location $dest
& .\runtime\python.exe -c "from app.main import app; print(app.title)"
if ($LASTEXITCODE) { throw 'Smoke check failed' }
Pop-Location
python -m zipfile -c Windows.zip build/windows
