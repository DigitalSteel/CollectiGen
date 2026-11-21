[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$InstallerPath,
    [string]$MinimumVersion = "14.44.35211.0",
    [switch]$VerifyOnly
)

$ErrorActionPreference = "Stop"
$InstallerPath = [System.IO.Path]::GetFullPath($InstallerPath)
if (-not (Test-Path -LiteralPath $InstallerPath -PathType Leaf)) {
    throw "The selected Visual C++ prerequisite installer does not exist: $InstallerPath"
}

$Signature = Get-AuthenticodeSignature -LiteralPath $InstallerPath
if ($Signature.Status -ne "Valid" -or -not $Signature.SignerCertificate) {
    throw "The prerequisite installer does not have a valid Authenticode signature."
}
if ([string]$Signature.SignerCertificate.Subject -notmatch '(^|,\s*)O=Microsoft Corporation(,|$)') {
    throw "The prerequisite installer is not signed by Microsoft Corporation."
}
$VersionText = (Get-Item -LiteralPath $InstallerPath).VersionInfo.FileVersion
$OriginalFilename = [string](Get-Item -LiteralPath $InstallerPath).VersionInfo.OriginalFilename
if (-not [string]::Equals($OriginalFilename,"VC_redist.x64.exe",[System.StringComparison]::OrdinalIgnoreCase)) {
    throw "The selected Microsoft-signed file is not the x64 Visual C++ Redistributable installer ($OriginalFilename)."
}
$VersionMatch = [regex]::Match([string]$VersionText,'\d+\.\d+\.\d+\.\d+')
if (-not $VersionMatch.Success -or [version]$VersionMatch.Value -lt [version]$MinimumVersion) {
    throw "The Microsoft prerequisite installer is older than the required $MinimumVersion ($VersionText)."
}

Write-Host "Verified Microsoft-signed Visual C++ x64 prerequisite installer $VersionText."
if ($VerifyOnly) { exit 0 }

$Process = Start-Process -FilePath $InstallerPath -ArgumentList @("/install","/passive","/norestart") -Wait -PassThru
if ($Process.ExitCode -notin @(0,1638,3010)) {
    throw "The Microsoft Visual C++ prerequisite installer failed with exit code $($Process.ExitCode)."
}
& (Join-Path $PSScriptRoot "Test-WindowsPrerequisites.ps1") -MinimumVersion $MinimumVersion
if ($LASTEXITCODE -ne 0) { throw "The Visual C++ prerequisite is still unavailable after installation." }
if ($Process.ExitCode -eq 3010) { Write-Host "Windows must restart before the prerequisite is fully active." }
