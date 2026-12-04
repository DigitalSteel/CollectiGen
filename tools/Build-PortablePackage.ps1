[CmdletBinding()]
param(
    [string]$OutputDirectory = "",
    [string]$RuntimeRoot = "",
    [switch]$Force,
    [switch]$SkipArchive
)

$ErrorActionPreference = "Stop"
Import-Module Microsoft.PowerShell.Utility -ErrorAction Stop
$RepositoryRoot = Split-Path -Parent $PSScriptRoot
$PrivatePromotionCheck = Join-Path $PSScriptRoot "Review-KnowledgePromotion.py"
if (Test-Path -LiteralPath $PrivatePromotionCheck -PathType Leaf) {
    $DevelopmentPython = Join-Path $RepositoryRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $DevelopmentPython -PathType Leaf)) {
        throw "The private distribution-knowledge gate requires the repository development runtime."
    }
    & $DevelopmentPython -B $PrivatePromotionCheck --check-distribution-ready
    if ($LASTEXITCODE -ne 0) {
        throw "Review or explicitly exclude every private System Knowledge difference before packaging."
    }
}
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $RepositoryRoot "dist" }
$OutputDirectory = [System.IO.Path]::GetFullPath($OutputDirectory)
if (-not $RuntimeRoot) { $RuntimeRoot = Join-Path $RepositoryRoot "data\runtime" }
$RuntimeRoot = [System.IO.Path]::GetFullPath($RuntimeRoot)
$VersionText = Get-Content -LiteralPath (Join-Path $RepositoryRoot "version.py") -Raw
$Version = [regex]::Match($VersionText, '(?m)^\s*VERSION\s*=\s*"([^"]+)"\s*$').Groups[1].Value
$RuntimeManifest = Join-Path $RuntimeRoot "python\collectigen-runtime.json"
if (-not (Test-Path -LiteralPath $RuntimeManifest)) { throw "Build the portable runtime before packaging." }
$Runtime = Get-Content -LiteralPath $RuntimeManifest -Raw | ConvertFrom-Json
if ($Runtime.schema_version -ne 2 -or $Runtime.profile -ne "collectigen-core" -or $Runtime.application_version -ne $Version) {
    throw "The runtime manifest is not a clean v$Version core runtime. Rebuild it before packaging."
}

$PackageName = "CollectiGen-$Version-windows-x64"
$PackageRoot = Join-Path $OutputDirectory $PackageName
if (Test-Path -LiteralPath $PackageRoot) {
    if (-not $Force) { throw "The package staging folder already exists. Use -Force to replace it." }
    Remove-Item -LiteralPath $PackageRoot -Recurse -Force
}
New-Item -ItemType Directory -Path $PackageRoot -Force | Out-Null

$RootFiles = @(
    "Start_CollectiGen.bat","qt_main.py","runtime_contract.py","release_contract.py","version.py",
    "requirements.txt","requirements-runtime.lock","LICENSE","LICENSES.md","PRIVACY.md",
    "SECURITY.md","SUPPORT.md","THIRD_PARTY_NOTICES.md","WINDOWS_PREREQUISITES.md"
)
$Directories = @("core","qt_app","data\defaults","licenses","assets")
foreach ($File in $RootFiles) { Copy-Item -LiteralPath (Join-Path $RepositoryRoot $File) -Destination $PackageRoot }
foreach ($Directory in $Directories) {
    $Source = Join-Path $RepositoryRoot $Directory
    if (Test-Path -LiteralPath $Source) {
        $Target = Join-Path $PackageRoot $Directory
        New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Target -Recurse
    }
}
$BrandAuthoringReadme = Join-Path $PackageRoot "assets\brand\README.md"
Copy-Item -LiteralPath (Join-Path $RepositoryRoot "data\model_workflow_baseline.json") -Destination (Join-Path $PackageRoot "data\model_workflow_baseline.json")
if (Test-Path -LiteralPath $BrandAuthoringReadme -PathType Leaf) {
    Remove-Item -LiteralPath $BrandAuthoringReadme -Force
}
Copy-Item -LiteralPath (Join-Path $RepositoryRoot "assets\brand\collectigen.ico") -Destination (Join-Path $PackageRoot "CollectiGen.ico")
Copy-Item -LiteralPath (Join-Path $RepositoryRoot "tools\trainer-sources\sd-scripts\LICENSE.md") -Destination (Join-Path $PackageRoot "licenses\sd-scripts-LICENSE.md")
$ReleaseNotesSource = Join-Path $RepositoryRoot "docs\releases\v$Version.md"
if (-not (Test-Path -LiteralPath $ReleaseNotesSource -PathType Leaf)) {
    throw "Canonical release notes do not exist: $ReleaseNotesSource"
}
$ReleaseNotesDirectory = Join-Path $PackageRoot "docs\releases"
New-Item -ItemType Directory -Path $ReleaseNotesDirectory -Force | Out-Null
$ChangelogText = Get-Content -LiteralPath (Join-Path $RepositoryRoot "CHANGELOG.md") -Raw
$ReleaseHeadingPattern = '(?m)^## v(?<version>\d+\.\d+\.\d+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?) — \d{4}-\d{2}-\d{2}$'
$RecentReleaseNotes = @(
    [regex]::Matches($ChangelogText, $ReleaseHeadingPattern) |
        Select-Object -First 12 |
        ForEach-Object { Get-Item -LiteralPath (Join-Path $RepositoryRoot "docs\releases\v$($_.Groups['version'].Value).md") }
)
if ($ReleaseNotesSource -notin $RecentReleaseNotes.FullName) {
    throw "Current release notes are missing from the bounded release history."
}
foreach ($Note in $RecentReleaseNotes) {
    Copy-Item -LiteralPath $Note.FullName -Destination $ReleaseNotesDirectory
}
New-Item -ItemType Directory -Path (Join-Path $PackageRoot "docs") -Force | Out-Null
$PrivateMaintainerPaths = @(
    "core\knowledge_promotion.py",
    "qt_app\knowledge_promotion_dialog.py",
    "data\defaults\promotion_exclusions.json",
    "data\defaults\promotion_manifest.json"
)
foreach ($Relative in $PrivateMaintainerPaths) {
    $Target = Join-Path $PackageRoot $Relative
    if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Force }
}
New-Item -ItemType Directory -Path (Join-Path $PackageRoot "tools") -Force | Out-Null
foreach ($Tool in @("Apply-PendingUpdate.ps1","Audit-PublicComponents.py","Build-OptionalAIProfiles.py","Build-PortableRuntime.ps1","Build-QtAttributionAppendix.py","Install-WindowsPrerequisite.ps1","Repair-PortableRuntime.ps1","Test-WindowsPrerequisites.ps1","Verify-ReleaseDownload.ps1","optional-ai-profiles.json","public-components.json","public-source-manifest.json","runtime-pins.json")) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $Tool) -Destination (Join-Path $PackageRoot "tools")
}
$TrainingInventoryName = "tools/training_distribution_assets.json"
$TrainingInventorySource = Join-Path $RepositoryRoot $TrainingInventoryName
$TrainingInventory = Get-Content -LiteralPath $TrainingInventorySource -Raw -Encoding UTF8 | ConvertFrom-Json
$PublicSourceFiles = @( (Get-Content -LiteralPath (Join-Path $RepositoryRoot "tools/public-source-manifest.json") -Raw -Encoding UTF8 | ConvertFrom-Json).files )
if ($TrainingInventory.schema_version -ne 1 -or $TrainingInventory.kind -ne "reviewed_training_distribution_assets" -or
    $PublicSourceFiles -notcontains $TrainingInventoryName) {
    throw "The reviewed training inventory is invalid or absent from the public source allowlist."
}
Copy-Item -LiteralPath $TrainingInventorySource -Destination (Join-Path $PackageRoot $TrainingInventoryName)
$ReviewedTrainingPaths = @{}
foreach ($Asset in $TrainingInventory.files) {
    $Relative = [string]$Asset.path
    if ($Relative -cnotmatch '\A(?:tools|licenses)/(?:[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)(?:/[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)*\z' -or
        $PublicSourceFiles -notcontains $Relative -or $ReviewedTrainingPaths.ContainsKey($Relative)) {
        throw "Unsafe, duplicate or nonpublic reviewed training asset: $Relative"
    }
    foreach ($Segment in ($Relative -split '/')) {
        if ($Segment -match '^(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)') {
            throw "Windows reserved training asset path: $Relative"
        }
    }
    $ReviewedTrainingPaths[$Relative] = $true
    if ($Asset.bytes -isnot [long] -and $Asset.bytes -isnot [int] -or $Asset.bytes -lt 0 -or
        [string]$Asset.sha256 -cnotmatch '\A[0-9a-f]{64}\z') {
        throw "Invalid reviewed training asset identity: $Relative"
    }
    $Source = Join-Path $RepositoryRoot $Relative
    $Target = Join-Path $PackageRoot $Relative
    $SourceParent = $RepositoryRoot
    $TargetParent = $PackageRoot
    $Segments = @($Relative -split '/')
    foreach ($Segment in $Segments[0..($Segments.Count - 2)]) {
        $SourceParent = Join-Path $SourceParent $Segment
        $TargetParent = Join-Path $TargetParent $Segment
        if (-not (Test-Path -LiteralPath $SourceParent -PathType Container) -or
            ((Get-Item -LiteralPath $SourceParent).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            ((Test-Path -LiteralPath $TargetParent) -and
                ((Get-Item -LiteralPath $TargetParent).Attributes -band [IO.FileAttributes]::ReparsePoint))) {
            throw "Reviewed training asset has a redirected parent: $Relative"
        }
    }
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf) -or
        ((Get-Item -LiteralPath $Source).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Reviewed training asset is missing or redirected: $Relative"
    }
    $SourceItem = Get-Item -LiteralPath $Source
    $SourceHash = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($SourceItem.Length -ne $Asset.bytes -or $SourceHash -cne $Asset.sha256) {
        throw "Reviewed training asset changed before packaging: $Relative"
    }
    if (Test-Path -LiteralPath $Target) {
        if (-not (Test-Path -LiteralPath $Target -PathType Leaf) -or
            ((Get-Item -LiteralPath $Target).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Packaged training asset is redirected: $Relative"
        }
        $TargetHash = (Get-FileHash -LiteralPath $Target -Algorithm SHA256).Hash.ToLowerInvariant()
        if ((Get-Item -LiteralPath $Target).Length -ne $Asset.bytes -or $TargetHash -cne $Asset.sha256) {
            throw "Packaged training asset conflicts with reviewed bytes: $Relative"
        }
    } else {
        New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
        if (((Get-Item -LiteralPath (Split-Path -Parent $Target)).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Packaged training asset parent is redirected: $Relative"
        }
        Copy-Item -LiteralPath $Source -Destination $Target
        $TargetHash = (Get-FileHash -LiteralPath $Target -Algorithm SHA256).Hash.ToLowerInvariant()
        if ((Get-Item -LiteralPath $Target).Length -ne $Asset.bytes -or $TargetHash -cne $Asset.sha256) {
            throw "Packaged training asset differs from reviewed bytes: $Relative"
        }
    }
}
New-Item -ItemType Directory -Path (Join-Path $PackageRoot "Prerequisites") -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $RepositoryRoot "WINDOWS_PREREQUISITES.md") -Destination (Join-Path $PackageRoot "Prerequisites\README.md")
New-Item -ItemType Directory -Path (Join-Path $PackageRoot "data\runtime") -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $RuntimeRoot "python") -Destination (Join-Path $PackageRoot "data\runtime\python") -Recurse
Copy-Item -LiteralPath (Join-Path $RuntimeRoot "exiftool") -Destination (Join-Path $PackageRoot "data\runtime\exiftool") -Recurse
$PackageRuntimeManifest = Join-Path $PackageRoot "data\runtime\python\collectigen-runtime.json"
$PackageRuntime = Get-Content -LiteralPath $PackageRuntimeManifest -Raw | ConvertFrom-Json
$MicrosoftRuntimePrefixes = @("concrt","msvcp","vcamp","vccorlib","vcomp","vcruntime")
$MicrosoftRuntimeCopies = @(Get-ChildItem -LiteralPath (Join-Path $PackageRoot "data\runtime\python") -Recurse -File | Where-Object {
    $Name = $_.Name.ToLowerInvariant()
    $_.Extension -eq ".dll" -and ($MicrosoftRuntimePrefixes | Where-Object { $Name.StartsWith($_) })
})
foreach ($Copy in $MicrosoftRuntimeCopies) { Remove-Item -LiteralPath $Copy.FullName -Force }
$PriorRemoved = 0
$PriorPrerequisite = @($PackageRuntime.system_prerequisites | Where-Object { $_.id -eq "microsoft-vc-runtime-x64" } | Select-Object -First 1)
if ($PriorPrerequisite.Count) { $PriorRemoved = [int]$PriorPrerequisite[0].removed_runtime_copy_count }
$RuntimePayloadFiles = @(Get-ChildItem -LiteralPath (Join-Path $PackageRoot "data\runtime") -Recurse -File | Where-Object { $_.FullName -ne $PackageRuntimeManifest })
$SystemPrerequisite = [ordered]@{
    id = "microsoft-vc-runtime-x64"
    minimum_version = "14.44.35211.0"
    source_url = "https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170"
    redistributed = $false
    removed_runtime_copy_count = $PriorRemoved + $MicrosoftRuntimeCopies.Count
}
$PackageRuntime | Add-Member -NotePropertyName system_prerequisites -NotePropertyValue @($SystemPrerequisite) -Force
$PackageRuntime.payload_file_count = $RuntimePayloadFiles.Count
$PackageRuntime.payload_size_bytes = ($RuntimePayloadFiles | Measure-Object Length -Sum).Sum
$PackageRuntime | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $PackageRuntimeManifest -Encoding utf8
& (Join-Path $PSScriptRoot "Test-WindowsPrerequisites.ps1") -MinimumVersion "14.44.35211.0" -Quiet
if ($LASTEXITCODE -ne 0) { throw "The system Visual C++ runtime prerequisite is required to validate the public package." }
$PackagePython = Join-Path $PackageRoot "data\runtime\python\python.exe"
& $PackagePython -B (Join-Path $PSScriptRoot "distribution_readme.py") --root $RepositoryRoot --version $Version --output (Join-Path $PackageRoot "README.md")
if ($LASTEXITCODE -ne 0) { throw "The version-specific distribution README could not be generated." }
& $PackagePython -B (Join-Path $PSScriptRoot "tester_documentation.py") --root $RepositoryRoot --version $Version --kind guide --output (Join-Path $PackageRoot "docs\USER_GUIDE.md")
if ($LASTEXITCODE -ne 0) { throw "The concise tester guide could not be generated." }
& $PackagePython -B (Join-Path $PSScriptRoot "tester_documentation.py") --root $RepositoryRoot --version $Version --kind testing --output (Join-Path $PackageRoot "docs\TESTING.md")
if ($LASTEXITCODE -ne 0) { throw "The tester checklist could not be generated." }
& $PackagePython -B (Join-Path $PSScriptRoot "tester_documentation.py") --root $RepositoryRoot --version $Version --kind changelog --output (Join-Path $PackageRoot "CHANGELOG.md")
if ($LASTEXITCODE -ne 0) { throw "The compact release history could not be generated." }
& $PackagePython -B (Join-Path $PSScriptRoot "tester_documentation.py") --root $RepositoryRoot --kind privacy --output (Join-Path $PackageRoot "PRIVACY.md")
if ($LASTEXITCODE -ne 0) { throw "The delivered privacy notice could not be generated." }
& $PackagePython -B (Join-Path $PSScriptRoot "tester_documentation.py") --root $RepositoryRoot --kind notices --output (Join-Path $PackageRoot "THIRD_PARTY_NOTICES.md")
if ($LASTEXITCODE -ne 0) { throw "The delivered third-party notices could not be generated." }
& $PackagePython -B (Join-Path $PSScriptRoot "tester_documentation.py") --validate-root $PackageRoot
if ($LASTEXITCODE -ne 0) { throw "Tester documentation contains a forbidden file or broken delivered link." }
& $PackagePython -B (Join-Path $PackageRoot "tools\Audit-PublicComponents.py") --root $PackageRoot --package-root $PackageRoot --write-package-inventory
if ($LASTEXITCODE -ne 0) { throw "The portable dependency-license inventory could not be generated." }
$GeneratedPython = @(
    Get-ChildItem -LiteralPath $PackageRoot -Recurse -Force | Where-Object {
        ($_.PSIsContainer -and $_.Name -eq "__pycache__") -or (-not $_.PSIsContainer -and $_.Extension -eq ".pyc")
    }
)
foreach ($Generated in ($GeneratedPython | Sort-Object { $_.FullName.Length } -Descending)) {
    Remove-Item -LiteralPath $Generated.FullName -Recurse -Force
}

$Files = @(Get-ChildItem -LiteralPath $PackageRoot -Recurse -File)
$Inventory = @($Files | ForEach-Object {
    $Relative = $_.FullName.Substring($PackageRoot.Length).TrimStart([char[]]"\/").Replace("\","/")
    [ordered]@{
        path = $Relative
        size_bytes = $_.Length
        sha256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    }
} | Sort-Object path)
$PackageManifest = [ordered]@{
    schema_version = 2
    artifact = "collectigen-portable-windows-x64"
    product_name = "CollectiGen"
    application_version = $Version
    runtime_manifest_sha256 = (Get-FileHash -LiteralPath (Join-Path $PackageRoot "data\runtime\python\collectigen-runtime.json") -Algorithm SHA256).Hash.ToLowerInvariant()
    payload_file_count = $Files.Count
    payload_size_bytes = ($Files | Measure-Object Length -Sum).Sum
    files = $Inventory
    created_at_utc = [DateTime]::UtcNow.ToString("o")
}
$PackageManifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $PackageRoot "portable-package.json") -Encoding utf8

& (Join-Path $PSScriptRoot "Test-PortablePackage.ps1") -PackageRoot $PackageRoot
if ($LASTEXITCODE -ne 0) { throw "Clean-machine package validation failed." }

if (-not $SkipArchive) {
    $Archive = Join-Path $OutputDirectory ($PackageName + ".zip")
    if (Test-Path -LiteralPath $Archive) {
        if (-not $Force) { throw "The package archive already exists. Use -Force to replace it." }
        Remove-Item -LiteralPath $Archive -Force
    }
    Compress-Archive -LiteralPath $PackageRoot -DestinationPath $Archive -CompressionLevel Optimal
    $Hash = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath ($Archive + ".sha256") -Value "$Hash  $([System.IO.Path]::GetFileName($Archive))" -Encoding ascii
    Write-Host "Portable package: $Archive"
    Write-Host "SHA-256: $Hash"
} else {
    Write-Host "Validated portable package staging folder: $PackageRoot"
}
