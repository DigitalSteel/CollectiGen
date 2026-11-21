[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$PackageRoot
)

$ErrorActionPreference = "Stop"
Import-Module Microsoft.PowerShell.Utility -ErrorAction Stop
$PackageRoot = [System.IO.Path]::GetFullPath($PackageRoot)
if ($PackageRoot.Length -gt [System.IO.Path]::GetPathRoot($PackageRoot).Length) {
    $PackageRoot = $PackageRoot.TrimEnd([char[]]"\\/")
}
$PackageRootPrefix = if ($PackageRoot.EndsWith([System.IO.Path]::DirectorySeparatorChar)) {
    $PackageRoot
} else {
    $PackageRoot + [System.IO.Path]::DirectorySeparatorChar
}
$Python = Join-Path $PackageRoot "data\runtime\python\python.exe"
$Launcher = Join-Path $PackageRoot "qt_main.py"
$ExifTool = Join-Path $PackageRoot "data\runtime\exiftool\exiftool.exe"
$RuntimeManifest = Join-Path $PackageRoot "data\runtime\python\collectigen-runtime.json"
foreach ($Required in @($Python,$Launcher,$ExifTool,(Join-Path $PackageRoot "Start_CollectiGen.bat"),(Join-Path $PackageRoot "CollectiGen.ico"),(Join-Path $PackageRoot "assets\brand\collectigen.ico"),(Join-Path $PackageRoot "assets\brand\collectigen-mark.svg"),(Join-Path $PackageRoot "assets\brand\raster\collectigen-mark-256.png"),(Join-Path $PackageRoot "release_contract.py"),(Join-Path $PackageRoot "portable-package.json"),(Join-Path $PackageRoot "THIRD_PARTY_COMPONENTS.json"),(Join-Path $PackageRoot "WINDOWS_PREREQUISITES.md"),(Join-Path $PackageRoot "Prerequisites\README.md"),(Join-Path $PackageRoot "tools\Apply-PendingUpdate.ps1"),(Join-Path $PackageRoot "tools\Audit-PublicComponents.py"),(Join-Path $PackageRoot "tools\Install-WindowsPrerequisite.ps1"),(Join-Path $PackageRoot "tools\Test-WindowsPrerequisites.ps1"),(Join-Path $PackageRoot "tools\Verify-ReleaseDownload.ps1"),(Join-Path $PackageRoot "tools\public-components.json"))) {
    if (-not (Test-Path -LiteralPath $Required -PathType Leaf)) { throw "Portable package is missing $Required" }
}
$TrainingInventoryPath = Join-Path $PackageRoot "tools/training_distribution_assets.json"
if (-not (Test-Path -LiteralPath $TrainingInventoryPath -PathType Leaf)) {
    throw "Portable package is missing the reviewed training asset inventory."
}
$TrainingInventory = Get-Content -LiteralPath $TrainingInventoryPath -Raw -Encoding UTF8 | ConvertFrom-Json
$PublicSourceFiles = @( (Get-Content -LiteralPath (Join-Path $PackageRoot "tools/public-source-manifest.json") -Raw -Encoding UTF8 | ConvertFrom-Json).files )
if ($TrainingInventory.schema_version -ne 1 -or $TrainingInventory.kind -ne "reviewed_training_distribution_assets" -or
    $PublicSourceFiles -notcontains "tools/training_distribution_assets.json") {
    throw "The packaged training inventory is invalid or absent from the public source allowlist."
}
$RequiredTrainingAssets = @(
    "tools/trainer_runtime_profile.json", "tools/trainer_runtime_catalog.json",
    "tools/training_execution_profile.json", "tools/training_execution_qualification.json",
    "tools/training_execution_tensor_specs.json", "tools/training_execution_worker.py",
    "tools/training_runtime_sources.json", "tools/training_sdxl_layout.json",
    "tools/training_dataset_package.json", "tools/training_runtime_probe.py",
    "tools/training_verification_worker.py", "tools/training_preflight_worker.py",
    "tools/training_restricted_stage_worker.py", "tools/training_restricted_loading_probe.py",
    "tools/training_dataset_profile_worker.py", "tools/training_tokenizer_profile_worker.py",
    "tools/training_local_components_worker.py", "tools/training_execution_readiness_worker.py",
    "tools/trainer_runtime_health_worker.py",
    "tools/training_anima_qualification.json", "tools/training_anima_native_evidence.json",
    "tools/training_validation_profile.json", "tools/training_validation_evidence.json"
)
$ReviewedTrainingPaths = @{}
foreach ($Asset in $TrainingInventory.files) {
    $Relative = [string]$Asset.path
    if ($Relative -cnotmatch '\A(?:tools|licenses)/(?:[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)(?:/[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)*\z' -or
        $PublicSourceFiles -notcontains $Relative -or $ReviewedTrainingPaths.ContainsKey($Relative)) {
        throw "Unsafe, duplicate or nonpublic packaged training asset: $Relative"
    }
    foreach ($Segment in ($Relative -split '/')) {
        if ($Segment -match '^(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)') {
            throw "Windows reserved packaged training asset path: $Relative"
        }
    }
    $ReviewedTrainingPaths[$Relative] = $true
    if ($Asset.bytes -isnot [long] -and $Asset.bytes -isnot [int] -or $Asset.bytes -lt 0 -or
        [string]$Asset.sha256 -cnotmatch '\A[0-9a-f]{64}\z') {
        throw "Invalid packaged training asset identity: $Relative"
    }
    $Selected = Join-Path $PackageRoot $Relative
    $SelectedParent = $PackageRoot
    $Segments = @($Relative -split '/')
    foreach ($Segment in $Segments[0..($Segments.Count - 2)]) {
        $SelectedParent = Join-Path $SelectedParent $Segment
        if (-not (Test-Path -LiteralPath $SelectedParent -PathType Container) -or
            ((Get-Item -LiteralPath $SelectedParent).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Packaged training asset has a missing or redirected parent: $Relative"
        }
    }
    if (-not (Test-Path -LiteralPath $Selected -PathType Leaf) -or
        ((Get-Item -LiteralPath $Selected).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Packaged training asset is missing or redirected: $Relative"
    }
    $SelectedHash = (Get-FileHash -LiteralPath $Selected -Algorithm SHA256).Hash.ToLowerInvariant()
    if ((Get-Item -LiteralPath $Selected).Length -ne $Asset.bytes -or $SelectedHash -cne $Asset.sha256) {
        throw "Packaged training asset differs from reviewed bytes: $Relative"
    }
}
foreach ($Relative in $RequiredTrainingAssets) {
    if (-not $ReviewedTrainingPaths.ContainsKey($Relative)) {
        throw "Portable package lacks a required reviewed training asset: $Relative"
    }
}
$VersionText = Get-Content -LiteralPath (Join-Path $PackageRoot "version.py") -Raw
$Version = [regex]::Match($VersionText, '(?m)^\s*VERSION\s*=\s*"([^"]+)"\s*$').Groups[1].Value
$ReleaseNotes = Join-Path $PackageRoot "docs\releases\v$Version.md"
if (-not $Version -or -not (Test-Path -LiteralPath $ReleaseNotes -PathType Leaf)) {
    throw "Portable package is missing canonical notes for its application version."
}
foreach ($TesterDocument in @(
    "docs\USER_GUIDE.md",
    "docs\TESTING.md"
)) {
    if (-not (Test-Path -LiteralPath (Join-Path $PackageRoot $TesterDocument) -PathType Leaf)) {
        throw "Portable package is missing tester documentation: $TesterDocument"
    }
}
$TesterMarkdown = @(
    "README.md","CHANGELOG.md","PRIVACY.md","SECURITY.md","SUPPORT.md",
    "THIRD_PARTY_NOTICES.md","WINDOWS_PREREQUISITES.md","Prerequisites\README.md",
    "docs\USER_GUIDE.md","docs\TESTING.md"
)
$TesterMarkdown += @(Get-ChildItem -LiteralPath (Join-Path $PackageRoot "docs\releases") -File -Filter "*.md" | ForEach-Object {
    "docs\releases\$($_.Name)"
})
foreach ($MarkdownRelative in $TesterMarkdown) {
    $MarkdownPath = Join-Path $PackageRoot $MarkdownRelative
    $MarkdownText = [string](Get-Content -LiteralPath $MarkdownPath -Raw)
    foreach ($Match in [regex]::Matches(
        $MarkdownText,
        '!?\[[^\]]+\]\((?<target>[^)\s]+)\)'
    )) {
        $Target = ($Match.Groups['target'].Value -split '#',2)[0]
        if (-not $Target -or $Target -match '^[A-Za-z][A-Za-z0-9+.-]*:' -or $Target.StartsWith('//')) {
            continue
        }
        $TargetPath = [Uri]::UnescapeDataString($Target).Replace('/','\')
        $Resolved = [System.IO.Path]::GetFullPath((Join-Path (Split-Path -Parent $MarkdownPath) $TargetPath))
        if (-not $Resolved.StartsWith($PackageRootPrefix,[System.StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $Resolved -PathType Leaf)) {
            throw "Tester documentation references a missing delivered file: $MarkdownRelative -> $Target"
        }
    }
}
foreach ($Excluded in @("data\models","data\user","data\cache","data\optional-components","data\update-state","Training","Output",".git",".venv")) {
    if (Test-Path -LiteralPath (Join-Path $PackageRoot $Excluded)) { throw "Portable package contains excluded state: $Excluded" }
}
foreach ($PrivateMaintainerPath in @(
    "core\knowledge_promotion.py",
    "qt_app\knowledge_promotion_dialog.py",
    "data\defaults\promotion_exclusions.json",
    "data\defaults\promotion_manifest.json"
)) {
    if (Test-Path -LiteralPath (Join-Path $PackageRoot $PrivateMaintainerPath)) {
        throw "Portable package contains private maintainer tooling or state: $PrivateMaintainerPath"
    }
}
$GeneratedPython = @(
    Get-ChildItem -LiteralPath $PackageRoot -Recurse -Force -ErrorAction Stop | Where-Object {
        ($_.PSIsContainer -and $_.Name -eq "__pycache__") -or (-not $_.PSIsContainer -and $_.Extension -eq ".pyc")
    }
)
if ($GeneratedPython.Count) { throw "Portable package contains generated Python cache files." }
$MicrosoftRuntimePrefixes = @("concrt","msvcp","vcamp","vccorlib","vcomp","vcruntime")
$MicrosoftRuntimeCopies = @(Get-ChildItem -LiteralPath (Join-Path $PackageRoot "data\runtime\python") -Recurse -File | Where-Object {
    $Name = $_.Name.ToLowerInvariant()
    $_.Extension -eq ".dll" -and ($MicrosoftRuntimePrefixes | Where-Object { $Name.StartsWith($_) })
})
if ($MicrosoftRuntimeCopies.Count) { throw "Portable package redistributes Microsoft Visual C++ runtime DLL copies." }
& (Join-Path $PackageRoot "tools\Test-WindowsPrerequisites.ps1") -MinimumVersion "14.44.35211.0" -Quiet
if ($LASTEXITCODE -ne 0) { throw "The clean-machine test host lacks the required system Visual C++ x64 runtime." }
$SavedPath = $env:PATH
$SavedBytecode = $env:PYTHONDONTWRITEBYTECODE
$SavedPackageRoot = $env:COLLECTIGEN_PACKAGE_ROOT
try {
    $env:PATH = Join-Path $env:SystemRoot "System32"
    $env:PYTHONDONTWRITEBYTECODE = "1"
    $Manifest = Get-Content -LiteralPath $RuntimeManifest -Raw | ConvertFrom-Json
    $ExpectedPackages = @($Manifest.resolved_packages | ForEach-Object { "$($_.name)==$($_.version)" } | Sort-Object)
    $ActualPackagesJson = (& $Python -B -m pip list --disable-pip-version-check --format=json | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "The bundled package inventory could not be read." }
    $ActualPackages = @((ConvertFrom-Json -InputObject $ActualPackagesJson) | ForEach-Object { "$($_.name)==$($_.version)" } | Sort-Object)
    if (Compare-Object -ReferenceObject $ExpectedPackages -DifferenceObject $ActualPackages) {
        throw "The bundled runtime contains packages outside its clean manifest inventory."
    }
    & $Python -B $Launcher --validate-runtime
    if ($LASTEXITCODE -ne 0) { throw "The bundled runtime failed clean-machine validation with exit code $LASTEXITCODE." }
    $env:COLLECTIGEN_PACKAGE_ROOT = $PackageRoot
    & $Python -B -c "import os; from release_contract import verify_portable_package; from version import VERSION; verify_portable_package(os.environ['COLLECTIGEN_PACKAGE_ROOT'],expected_version=VERSION)"
    if ($LASTEXITCODE -ne 0) { throw "The portable package file inventory failed verification." }
    Push-Location $PackageRoot
    try {
        & $Python -B -c "from core import AppSettings; from qt_app import TagManagerWindow"
        if ($LASTEXITCODE -ne 0) { throw "The packaged CollectiGen application modules could not load." }
    }
    finally {
        Pop-Location
    }
    & $Python -B -c "from core.dependencies import DependencyService; service=DependencyService(); path=service.exiftool_path(); assert service._verify_exiftool(__import__('pathlib').Path(path))"
    if ($LASTEXITCODE -ne 0) { throw "The bundled ExifTool failed clean-machine validation." }
    & $Python -B (Join-Path $PackageRoot "tools\Audit-PublicComponents.py") --root $PackageRoot --package-root $PackageRoot
    if ($LASTEXITCODE -ne 0) { throw "The bundled component and license inventory failed validation." }
}
finally {
    $env:PATH = $SavedPath
    $env:PYTHONDONTWRITEBYTECODE = $SavedBytecode
    $env:COLLECTIGEN_PACKAGE_ROOT = $SavedPackageRoot
}
Write-Host "Portable package passed the clean-machine runtime check."
