[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
Write-Host "CollectiGen will download verified core components and replace the private runtime only after validation succeeds."
& (Join-Path $PSScriptRoot "Build-PortableRuntime.ps1") -Force -SystemVCRuntime
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
