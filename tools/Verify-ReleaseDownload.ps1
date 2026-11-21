[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$PortableArchive,
    [Parameter(Mandatory=$true)][string]$ManifestPath,
    [Parameter(Mandatory=$true)][string]$SignaturePath,
    [string]$TrustStorePath = ""
)

$ErrorActionPreference = "Stop"
$RepositoryRoot = Split-Path -Parent $PSScriptRoot
if (-not $TrustStorePath) {
    $TrustStorePath = Join-Path $RepositoryRoot "data\defaults\release-trust.json"
}
$PortableArchive = [System.IO.Path]::GetFullPath($PortableArchive)
$ManifestPath = [System.IO.Path]::GetFullPath($ManifestPath)
$SignaturePath = [System.IO.Path]::GetFullPath($SignaturePath)
$TrustStorePath = [System.IO.Path]::GetFullPath($TrustStorePath)
foreach ($Required in @($PortableArchive,$ManifestPath,$SignaturePath,$TrustStorePath)) {
    if (-not (Test-Path -LiteralPath $Required -PathType Leaf)) {
        throw "Release verification input is missing: $Required"
    }
}

function Convert-Base64Url([string]$Value) {
    $Text = $Value.Replace("-","+").Replace("_","/")
    while (($Text.Length % 4) -ne 0) { $Text += "=" }
    return [Convert]::FromBase64String($Text)
}

function Convert-Exponent([int64]$Value) {
    if ($Value -lt 1) { throw "The release public exponent is invalid." }
    $Bytes = New-Object System.Collections.Generic.List[byte]
    while ($Value -gt 0) {
        $Bytes.Insert(0,[byte]($Value -band 255))
        $Value = [math]::Floor($Value / 256)
    }
    return $Bytes.ToArray()
}

function Get-Sha256([string]$Path) {
    $Stream = [System.IO.File]::OpenRead($Path)
    $Sha256 = [System.Security.Cryptography.SHA256]::Create()
    try {
        return ([BitConverter]::ToString($Sha256.ComputeHash($Stream))).Replace("-", "").ToLowerInvariant()
    }
    finally {
        $Sha256.Dispose()
        $Stream.Dispose()
    }
}

function Get-SafePayloadPath([string]$Root,[string]$Relative) {
    if (-not $Relative -or [System.IO.Path]::IsPathRooted($Relative) -or $Relative.Contains(":") -or $Relative.Contains("..")) {
        throw "The portable package contains an unsafe path: $Relative"
    }
    $Normalized = $Relative.Replace("/","\")
    $Full = [System.IO.Path]::GetFullPath((Join-Path $Root $Normalized))
    $Prefix = $Root.TrimEnd("\") + "\"
    if (-not $Full.StartsWith($Prefix,[StringComparison]::OrdinalIgnoreCase)) {
        throw "The portable package path escapes its root: $Relative"
    }
    return $Full
}

$ManifestBytes = [System.IO.File]::ReadAllBytes($ManifestPath)
$Manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$Signature = Get-Content -LiteralPath $SignaturePath -Raw | ConvertFrom-Json
$Trust = Get-Content -LiteralPath $TrustStorePath -Raw | ConvertFrom-Json
if ($Manifest.schema_version -ne 1 -or $Manifest.product -ne "collectigen") {
    throw "The release manifest schema or product is unsupported."
}
if ($Signature.schema_version -ne 1 -or $Signature.algorithm -ne "rsa-pkcs1v15-sha256") {
    throw "The release signature contract is unsupported."
}
if ($Trust.schema_version -ne 1) { throw "The release trust store schema is unsupported." }
$ManifestHash = Get-Sha256 $ManifestPath
if ($ManifestHash -ne ([string]$Signature.manifest_sha256).ToLowerInvariant()) {
    throw "The release manifest digest does not match its signature envelope."
}
$Keys = @($Trust.keys | Where-Object {
    $_.key_id -eq $Signature.key_id -and $_.status -eq "active" -and $_.algorithm -eq $Signature.algorithm
})
if ($Keys.Count -ne 1) { throw "The release signature does not use one active trusted key." }
$Parameters = New-Object System.Security.Cryptography.RSAParameters
$Parameters.Modulus = Convert-Base64Url ([string]$Keys[0].modulus)
$Parameters.Exponent = Convert-Exponent ([int64]$Keys[0].exponent)
$Rsa = [System.Security.Cryptography.RSA]::Create()
try {
    $Rsa.ImportParameters($Parameters)
    $Valid = $Rsa.VerifyData(
        $ManifestBytes,
        [Convert]::FromBase64String([string]$Signature.signature),
        [System.Security.Cryptography.HashAlgorithmName]::SHA256,
        [System.Security.Cryptography.RSASignaturePadding]::Pkcs1
    )
}
finally { $Rsa.Dispose() }
if (-not $Valid) { throw "The release manifest signature is invalid." }

$Archive = Get-Item -LiteralPath $PortableArchive
$Artifacts = @($Manifest.artifacts | Where-Object {
    $_.kind -eq "portable-windows-x64" -and $_.name -eq $Archive.Name
})
if ($Artifacts.Count -ne 1) { throw "The signed manifest does not name this portable archive." }
$Artifact = $Artifacts[0]
if ($Archive.Length -ne [int64]$Artifact.size_bytes) { throw "The portable archive byte size is invalid." }
$ArchiveHash = Get-Sha256 $PortableArchive
if ($ArchiveHash -ne ([string]$Artifact.sha256).ToLowerInvariant()) {
    throw "The portable archive SHA-256 does not match the signed release manifest."
}

$Work = Join-Path ([System.IO.Path]::GetTempPath()) ("collectigen-download-check-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Work -Force | Out-Null
try {
    Expand-Archive -LiteralPath $PortableArchive -DestinationPath $Work
    $PortableManifests = @(Get-ChildItem -LiteralPath $Work -Recurse -Filter "portable-package.json" -File)
    if ($PortableManifests.Count -ne 1) { throw "The archive must contain exactly one portable package manifest." }
    $PortableManifestPath = $PortableManifests[0].FullName
    $PortableManifestHash = Get-Sha256 $PortableManifestPath
    if ($PortableManifestHash -ne ([string]$Artifact.portable_manifest_sha256).ToLowerInvariant()) {
        throw "The portable package manifest does not match the signed release manifest."
    }
    $PackageRoot = $PortableManifests[0].Directory.FullName
    $Package = Get-Content -LiteralPath $PortableManifestPath -Raw | ConvertFrom-Json
    if ($Package.schema_version -ne 2 -or $Package.artifact -ne "collectigen-portable-windows-x64" -or $Package.application_version -ne $Manifest.version) {
        throw "The portable package contract does not match the signed release."
    }
    $Expected = @{}
    [int64]$ExpectedSize = 0
    foreach ($File in @($Package.files)) {
        $Relative = [string]$File.path
        $Key = $Relative.Replace("\","/").ToLowerInvariant()
        if ($Expected.ContainsKey($Key)) { throw "The portable package repeats a file path: $Relative" }
        $Target = Get-SafePayloadPath $PackageRoot $Relative
        if (-not (Test-Path -LiteralPath $Target -PathType Leaf)) { throw "The portable package is missing: $Relative" }
        if ((Get-Item -LiteralPath $Target).Length -ne [int64]$File.size_bytes) { throw "Package file size is invalid: $Relative" }
        if ((Get-Sha256 $Target) -ne ([string]$File.sha256).ToLowerInvariant()) {
            throw "Package file digest is invalid: $Relative"
        }
        $Expected[$Key] = $true
        $ExpectedSize += [int64]$File.size_bytes
    }
    $Actual = @(Get-ChildItem -LiteralPath $PackageRoot -Recurse -File | Where-Object { $_.FullName -ne $PortableManifestPath })
    foreach ($File in $Actual) {
        $Relative = $File.FullName.Substring($PackageRoot.Length).TrimStart([char[]]"\/").Replace("\","/").ToLowerInvariant()
        if (-not $Expected.ContainsKey($Relative)) { throw "The portable package contains an unlisted file: $Relative" }
    }
    if ($Actual.Count -ne [int]$Package.payload_file_count -or $ExpectedSize -ne [int64]$Package.payload_size_bytes) {
        throw "The portable package inventory totals are invalid."
    }
}
finally {
    if (Test-Path -LiteralPath $Work) { Remove-Item -LiteralPath $Work -Recurse -Force }
}

Write-Host "CollectiGen release verification passed."
Write-Host "Version: $($Manifest.version)"
Write-Host "Release key: $($Signature.key_id)"
Write-Host "Portable archive SHA-256: $ArchiveHash"
