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
$compiler = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
if (-not (Test-Path $compiler)) {
    choco install innosetup --yes --no-progress
    if ($LASTEXITCODE) { throw 'Installer compiler unavailable' }
}
& $compiler windows\Nexora.iss
if ($LASTEXITCODE) { throw 'Windows installer compilation failed' }
$setup = (Resolve-Path 'build\release\Nexora-Setup.exe').Path
$testDir = Join-Path $env:RUNNER_TEMP 'NexoraSmoke'
if (-not $env:RUNNER_TEMP) { throw 'Set RUNNER_TEMP to an empty test folder' }
$install = Start-Process -FilePath $setup -ArgumentList "/VERYSILENT /NORESTART /DIR=`"$testDir`"" -PassThru -Wait -WindowStyle Hidden
if ($install.ExitCode) { throw 'Silent install failed' }
Push-Location $testDir
& .\runtime\python.exe -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Installed migrations failed' }
& .\runtime\python.exe -c "from app.main import app; from fastapi.testclient import TestClient; assert TestClient(app).get('/auth').status_code == 200"
if ($LASTEXITCODE) { throw 'Installed auth page failed' }
Pop-Location
Compress-Archive -LiteralPath $setup -DestinationPath Windows.zip -Force
