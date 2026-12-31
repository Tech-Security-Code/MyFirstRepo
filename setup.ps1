$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-NexoraCommand {
    param([string]$Program, [string[]]$Parameters)
    & $Program @Parameters
    if ($LASTEXITCODE -ne 0) { throw "Failed to run $Program" }
}
if (Test-Path 'runtime\python.exe') {
    $python = '.\runtime\python.exe'
} else {
    if (-not (Test-Path '.venv\Scripts\python.exe')) {
        Invoke-NexoraCommand 'python' @('-m','venv','.venv')
    }
    $python = '.\.venv\Scripts\python.exe'
    if (-not (Test-Path '.venv\ready')) {
        Invoke-NexoraCommand $python @('-m','pip','install','-r','requirements.txt')
        Invoke-NexoraCommand $python @('-m','scripts.assets')
        New-Item -Path '.venv\ready' -ItemType File | Out-Null
    }
}
Invoke-NexoraCommand $python @('-m','scripts.launch')
