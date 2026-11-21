[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$PortableArchive,
    [Parameter(Mandatory=$true)][string]$ReleaseNotesFile,
    [Parameter(Mandatory=$true)][string]$PrivateKeyPath,
    [ValidateSet("stable","beta")][string]$Channel = "stable",
    [string]$SupportedFrom = "0.4.0",
    [string]$TrustStorePath = "",
    [string]$OutputDirectory = ""
)

$ErrorActionPreference = "Stop"
$RepositoryRoot = Split-Path -Parent $PSScriptRoot
$PortableArchive = [System.IO.Path]::GetFullPath($PortableArchive)
$ReleaseNotesFile = [System.IO.Path]::GetFullPath($ReleaseNotesFile)
if (-not $TrustStorePath) { $TrustStorePath = Join-Path $RepositoryRoot "data\defaults\release-trust.json" }
$TrustStorePath = [System.IO.Path]::GetFullPath($TrustStorePath)
if (-not $OutputDirectory) { $OutputDirectory = Split-Path -Parent $PortableArchive }
$OutputDirectory = [System.IO.Path]::GetFullPath($OutputDirectory)
$VersionText = Get-Content -LiteralPath (Join-Path $RepositoryRoot "version.py") -Raw
$Version = [regex]::Match($VersionText, '(?m)^\s*VERSION\s*=\s*"([^"]+)"\s*$').Groups[1].Value
if (-not $Version) { throw "version.py does not contain a valid application version." }
$CanonicalReleaseNotes = [System.IO.Path]::GetFullPath((Join-Path $RepositoryRoot "docs\releases\v$Version.md"))
if ($ReleaseNotesFile -ne $CanonicalReleaseNotes) {
    throw "Release notes must come from the canonical file: $CanonicalReleaseNotes"
}
if (-not (Test-Path -LiteralPath $CanonicalReleaseNotes -PathType Leaf)) {
    throw "Canonical release notes do not exist: $CanonicalReleaseNotes"
}
$ReleaseNotesText = [System.IO.File]::ReadAllText($CanonicalReleaseNotes,[System.Text.Encoding]::UTF8)
if ([string]::IsNullOrWhiteSpace($ReleaseNotesText) -or $ReleaseNotesText.Length -gt 100000) {
    throw "Canonical release notes are missing or too large."
}
$OutputManifest = Join-Path $OutputDirectory "collectigen-release.json"
$OutputSignature = Join-Path $OutputDirectory "collectigen-release.json.sig"
$OutputBundle = Join-Path $OutputDirectory ("CollectiGen-$Version-offline-update.zip")
foreach ($Output in @($OutputManifest,$OutputSignature,$OutputBundle)) {
    if (Test-Path -LiteralPath $Output) { throw "Refusing to overwrite existing release output: $Output" }
}
$Work = Join-Path ([System.IO.Path]::GetTempPath()) ("collectigen-release-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Work -Force | Out-Null
try {
    $Expanded = Join-Path $Work "expanded"
    Expand-Archive -LiteralPath $PortableArchive -DestinationPath $Expanded
    $PortableManifests = @(Get-ChildItem -LiteralPath $Expanded -Recurse -Filter "portable-package.json" -File)
    if ($PortableManifests.Count -ne 1) { throw "The portable archive must contain exactly one package manifest." }
    $Portable = Get-Content -LiteralPath $PortableManifests[0].FullName -Raw | ConvertFrom-Json
    if ($Portable.schema_version -ne 2 -or $Portable.application_version -ne $Version) {
        throw "The portable package manifest is not the current verified schema/version."
    }
    $Artifact = Get-Item -LiteralPath $PortableArchive
    $Manifest = [ordered]@{
        schema_version = 1
        product = "collectigen"
        version = $Version
        channel = $Channel
        published_at = [DateTime]::UtcNow.ToString("o")
        supported_from = $SupportedFrom
        release_notes = $ReleaseNotesText
        artifacts = @([ordered]@{
            name = $Artifact.Name
            kind = "portable-windows-x64"
            sha256 = (Get-FileHash -LiteralPath $Artifact.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            size_bytes = $Artifact.Length
            portable_manifest_sha256 = (Get-FileHash -LiteralPath $PortableManifests[0].FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        })
    }
    $ManifestPath = Join-Path $Work "collectigen-release.json"
    $SignaturePath = Join-Path $Work "collectigen-release.json.sig"
    $Manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $ManifestPath -Encoding utf8
    & (Join-Path $PSScriptRoot "Sign-ReleaseManifest.ps1") -ManifestPath $ManifestPath -PrivateKeyPath $PrivateKeyPath -OutputPath $SignaturePath
    if (-not (Test-Path -LiteralPath $SignaturePath -PathType Leaf)) {
        throw "Release manifest signing did not produce a signature."
    }

    $PortableRoot = Split-Path -Parent $PortableManifests[0].FullName
    $PortablePython = Join-Path $PortableRoot "data\runtime\python\python.exe"
    if (-not (Test-Path -LiteralPath $PortablePython)) { throw "The portable package has no bundled verifier runtime." }
    $Verification = @'
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root))
from release_contract import verify_artifact, verify_portable_package, verify_release_manifest

manifest = pathlib.Path(sys.argv[2])
signature = pathlib.Path(sys.argv[3])
release = verify_release_manifest(manifest.read_bytes(), signature.read_bytes(), sys.argv[4])
artifact = release.artifact("portable-windows-x64")
verify_artifact(sys.argv[5], artifact)
verify_portable_package(
    root,
    expected_version=release.version,
    expected_manifest_sha256=artifact.portable_manifest_sha256,
)
'@
    $VerificationScript = Join-Path $Work "verify-release-bundle.py"
    [System.IO.File]::WriteAllText($VerificationScript,$Verification,[System.Text.Encoding]::UTF8)
    & $PortablePython -B $VerificationScript $PortableRoot $ManifestPath $SignaturePath $TrustStorePath $PortableArchive
    if ($LASTEXITCODE -ne 0) { throw "The signed release bundle did not pass independent verification." }

    $StagedBundle = Join-Path $Work ("CollectiGen-$Version-offline-update.zip")
    Compress-Archive -LiteralPath $ManifestPath,$SignaturePath,$PortableArchive -DestinationPath $StagedBundle -CompressionLevel NoCompression
    New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
    Move-Item -LiteralPath $ManifestPath -Destination $OutputManifest
    Move-Item -LiteralPath $SignaturePath -Destination $OutputSignature
    Move-Item -LiteralPath $StagedBundle -Destination $OutputBundle
    Write-Host "Release manifest: $OutputManifest"
    Write-Host "Release signature: $OutputSignature"
    Write-Host "Offline update bundle: $OutputBundle"
}
finally {
    if (Test-Path -LiteralPath $Work) { Remove-Item -LiteralPath $Work -Recurse -Force }
}
