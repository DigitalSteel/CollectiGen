[CmdletBinding()]
param(
    [switch]$FailWhenOutdated,
    [switch]$PinsOnly,
    [string]$RuntimeRoot = ""
)

$ErrorActionPreference = "Stop"
$RepositoryRoot = Split-Path -Parent $PSScriptRoot
$Pins = Get-Content -LiteralPath (Join-Path $PSScriptRoot "runtime-pins.json") -Raw | ConvertFrom-Json
if ($Pins.schema_version -ne 2) { throw "The runtime pin schema is unsupported." }
$VersionText = Get-Content -LiteralPath (Join-Path $RepositoryRoot "version.py") -Raw
$AppVersion = [regex]::Match($VersionText, '(?m)^\s*VERSION\s*=\s*"([^"]+)"\s*$').Groups[1].Value
if (-not $RuntimeRoot) { $RuntimeRoot = Join-Path $RepositoryRoot "data\runtime" }
$ManifestPath = Join-Path ([System.IO.Path]::GetFullPath($RuntimeRoot)) "python\collectigen-runtime.json"
$Installed = $null
if (-not $PinsOnly) {
    if (-not (Test-Path -LiteralPath $ManifestPath)) { throw "Build the portable runtime before checking its resolved versions." }
    $Installed = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
    if ($Installed.schema_version -ne 2 -or $Installed.profile -ne "collectigen-core") {
        throw "The built runtime manifest is legacy or invalid. Rebuild the portable runtime."
    }
    if ($Installed.application_version -ne $AppVersion) {
        throw "The runtime manifest targets v$($Installed.application_version), but version.py is v$AppVersion. Rebuild it."
    }
    if ($Installed.python_source_sha256 -ne $Pins.python.sha256 -or
        $Installed.pip_version -ne $Pins.pip_wheel.version -or
        $Installed.pip_wheel_sha256 -ne $Pins.pip_wheel.sha256 -or
        $Installed.exiftool_source_sha256 -ne $Pins.exiftool.sha256) {
        throw "The runtime manifest does not match the checked-in source pins. Rebuild it."
    }
    $PinsHash = (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot "runtime-pins.json") -Algorithm SHA256).Hash.ToLowerInvariant()
    $LockHash = (Get-FileHash -LiteralPath (Join-Path $RepositoryRoot "requirements-runtime.lock") -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($Installed.runtime_pins_sha256 -ne $PinsHash -or $Installed.runtime_lock_sha256 -ne $LockHash) {
        throw "The runtime manifest does not match the checked-in dependency contract. Rebuild it."
    }
}

Write-Host "Checking official core dependency releases..."
$Curl = Get-Command "curl.exe" -ErrorAction SilentlyContinue
if (-not $Curl) { throw "Windows curl.exe is required for official release-source checks." }
$PySideLatest = (Invoke-RestMethod -Uri "https://pypi.org/pypi/PySide6-Essentials/json").info.version
$PillowLatest = (Invoke-RestMethod -Uri "https://pypi.org/pypi/Pillow/json").info.version
$PipLatest = (Invoke-RestMethod -Uri "https://pypi.org/pypi/pip/json").info.version
$ExifLatest = (Invoke-WebRequest -Uri "https://exiftool.org/ver.txt" -UseBasicParsing).Content.Trim()
$ChecksumFile = Join-Path ([System.IO.Path]::GetTempPath()) ("collectigen-exiftool-checksums-" + [guid]::NewGuid().ToString("N") + ".txt")
try {
    & $Curl.Source --location --fail --silent --show-error --output $ChecksumFile ([string]$Pins.exiftool.checksum_url)
    if ($LASTEXITCODE -ne 0) { throw "Could not download the official ExifTool checksum file." }
    $ExifChecksums = Get-Content -LiteralPath $ChecksumFile -Raw
}
finally {
    if (Test-Path -LiteralPath $ChecksumFile) { Remove-Item -LiteralPath $ChecksumFile -Force }
}
$ExifChecksumMatch = [regex]::Match(
    $ExifChecksums,
    'SHA2-256\(exiftool-' + [regex]::Escape([string]$Pins.exiftool.version) + '_64\.zip\)=\s*([0-9a-fA-F]{64})'
)
if (-not $ExifChecksumMatch.Success -or $ExifChecksumMatch.Groups[1].Value -ne [string]$Pins.exiftool.sha256) {
    throw "The pinned ExifTool archive hash does not match its official checksum file."
}

$PythonIndex = (Invoke-WebRequest -Uri "https://www.python.org/ftp/python/" -UseBasicParsing).Content
$PythonSeries = ([version]$Pins.python.version)
$PythonPattern = 'href="(' + $PythonSeries.Major + '\.' + $PythonSeries.Minor + '\.\d+)/"'
$PythonCandidates = [regex]::Matches($PythonIndex, $PythonPattern) | ForEach-Object {
    [version]$_.Groups[1].Value
} | Sort-Object -Descending -Unique
$PythonLatest = $null
foreach ($Candidate in $PythonCandidates) {
    $Version = $Candidate.ToString()
    $Url = "https://www.python.org/ftp/python/$Version/python-$Version-embed-amd64.zip"
    & $Curl.Source --head --location --fail --silent --output NUL $Url
    if ($LASTEXITCODE -eq 0) { $PythonLatest = $Version; break }
}
if (-not $PythonLatest) { throw "Could not determine the current Python $($PythonSeries.Major).$($PythonSeries.Minor) embeddable release." }

$Checks = @(
    [pscustomobject]@{ Component="Python"; Installed=if($Installed){[string]$Installed.python_version}else{[string]$Pins.python.version}; Latest=$PythonLatest },
    [pscustomobject]@{ Component="pip"; Installed=if($Installed){[string]$Installed.pip_version}else{[string]$Pins.pip_wheel.version}; Latest=$PipLatest },
    [pscustomobject]@{ Component="PySide6"; Installed=if($Installed){[string]$Installed.core_packages.PySide6}else{"checked at build"}; Latest=$PySideLatest },
    [pscustomobject]@{ Component="Pillow"; Installed=if($Installed){[string]$Installed.core_packages.Pillow}else{"checked at build"}; Latest=$PillowLatest },
    [pscustomobject]@{ Component="ExifTool"; Installed=if($Installed){[string]$Installed.exiftool_version}else{[string]$Pins.exiftool.version}; Latest=$ExifLatest }
)
$Outdated = @($Checks | Where-Object {
    $_.Installed -ne "checked at build" -and [version]$_.Installed -lt [version]$_.Latest
})
$Checks | Format-Table -AutoSize
if ($Outdated.Count) {
    Write-Warning ("Update the runtime pins or rebuild before release: " + (($Outdated | ForEach-Object { $_.Component }) -join ", "))
    if ($FailWhenOutdated) { exit 2 }
} else {
    Write-Host "All pinned or built core dependencies are current."
}
