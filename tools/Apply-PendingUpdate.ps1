[CmdletBinding()]
param(
    [string]$ApplicationRoot = ""
)

$ErrorActionPreference = "Stop"
if (-not $ApplicationRoot) { $ApplicationRoot = Split-Path -Parent $PSScriptRoot }
$ApplicationRoot = [System.IO.Path]::GetFullPath($ApplicationRoot)
$StateRoot = Join-Path $ApplicationRoot "data\update-state"
$PendingPath = Join-Path $StateRoot "pending-update.json"
$ActivePath = Join-Path $StateRoot "active-update.json"

function Write-JsonAtomic([string]$Path,[object]$Value) {
    $Temporary = "$Path.$([Guid]::NewGuid().ToString('N')).tmp"
    $Value | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $Temporary -Encoding utf8
    Move-Item -LiteralPath $Temporary -Destination $Path -Force
}

function Get-SafeRelativePath([string]$Relative) {
    if (-not $Relative -or [System.IO.Path]::IsPathRooted($Relative) -or $Relative.Contains("..") -or $Relative.Contains(":")) {
        throw "Update state contains an unsafe path: $Relative"
    }
    $Full = [System.IO.Path]::GetFullPath((Join-Path $ApplicationRoot $Relative))
    $Prefix = $ApplicationRoot.TrimEnd("\") + "\"
    if (-not $Full.StartsWith($Prefix,[StringComparison]::OrdinalIgnoreCase)) {
        throw "Update state path escapes the application folder: $Relative"
    }
    return $Full
}

function Assert-SafeApplicationRelativePath([string]$Relative) {
    $Normalized = $Relative.Replace("/","\")
    [void](Get-SafeRelativePath $Normalized)
    $Folded = $Normalized.ToLowerInvariant()
    foreach ($Prefix in @("data\user","data\cache","data\models","data\optional-components","data\update-state","training","output","logs","backups",".git",".venv")) {
        if ($Folded -eq $Prefix -or $Folded.StartsWith($Prefix + "\")) {
            throw "The portable package contains mutable or development state: $Relative"
        }
    }
    return $Normalized
}

function Convert-Base64Url([string]$Value) {
    $Text = $Value.Replace("-","+").Replace("_","/")
    while (($Text.Length % 4) -ne 0) { $Text += "=" }
    return [Convert]::FromBase64String($Text)
}

function Convert-Exponent([int64]$Value) {
    $Bytes = New-Object System.Collections.Generic.List[byte]
    while ($Value -gt 0) { $Bytes.Insert(0,[byte]($Value -band 255)); $Value = [math]::Floor($Value / 256) }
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

function Compare-SemVer([string]$Left,[string]$Right) {
    $Pattern = '^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+[0-9A-Za-z.-]+)?$'
    $LeftMatch = [regex]::Match($Left,$Pattern); $RightMatch = [regex]::Match($Right,$Pattern)
    if (-not $LeftMatch.Success -or -not $RightMatch.Success) { throw "The update contains an invalid semantic version." }
    foreach ($Index in 1..3) {
        $LeftValue = [int64]$LeftMatch.Groups[$Index].Value; $RightValue = [int64]$RightMatch.Groups[$Index].Value
        if ($LeftValue -lt $RightValue) { return -1 }; if ($LeftValue -gt $RightValue) { return 1 }
    }
    $LeftPre = [string]$LeftMatch.Groups[4].Value; $RightPre = [string]$RightMatch.Groups[4].Value
    if (-not $LeftPre -and -not $RightPre) { return 0 }
    if (-not $LeftPre) { return 1 }; if (-not $RightPre) { return -1 }
    $LeftParts = $LeftPre.Split('.'); $RightParts = $RightPre.Split('.'); $Count = [math]::Min($LeftParts.Count,$RightParts.Count)
    for ($Index=0; $Index -lt $Count; $Index++) {
        $L=$LeftParts[$Index]; $R=$RightParts[$Index]; if ($L -eq $R) { continue }
        $LNumeric=$L -match '^\d+$'; $RNumeric=$R -match '^\d+$'
        if ($LNumeric -and $RNumeric) { if ([int64]$L -lt [int64]$R) { return -1 } else { return 1 } }
        if ($LNumeric -ne $RNumeric) { if ($LNumeric) { return -1 } else { return 1 } }
        if ([string]::CompareOrdinal($L,$R) -lt 0) { return -1 } else { return 1 }
    }
    if ($LeftParts.Count -eq $RightParts.Count) { return 0 }
    if ($LeftParts.Count -lt $RightParts.Count) { return -1 } else { return 1 }
}

function Assert-SignedRelease([object]$Pending) {
    $ManifestPath = Get-SafeRelativePath ([string]$Pending.manifest)
    $SignaturePath = Get-SafeRelativePath ([string]$Pending.signature)
    $ArtifactPath = Get-SafeRelativePath ([string]$Pending.artifact)
    $TrustPath = Join-Path $ApplicationRoot "data\defaults\release-trust.json"
    $ManifestBytes = [System.IO.File]::ReadAllBytes($ManifestPath)
    $Signature = Get-Content -LiteralPath $SignaturePath -Raw | ConvertFrom-Json
    $Manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
    $Trust = Get-Content -LiteralPath $TrustPath -Raw | ConvertFrom-Json
    if ($Manifest.schema_version -ne 1 -or $Manifest.product -ne "collectigen" -or $Signature.schema_version -ne 1 -or $Signature.algorithm -ne "rsa-pkcs1v15-sha256") {
        throw "The pending release contract is unsupported."
    }
    $ManifestHash = Get-Sha256 $ManifestPath
    if ($ManifestHash -ne ([string]$Signature.manifest_sha256).ToLowerInvariant()) { throw "The release manifest digest is invalid." }
    $Keys = @($Trust.keys | Where-Object { $_.key_id -eq $Signature.key_id -and $_.status -eq "active" -and $_.algorithm -eq $Signature.algorithm })
    if ($Keys.Count -ne 1) { throw "The release signing key is not trusted." }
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
    $CurrentPackagePath = Join-Path $ApplicationRoot "portable-package.json"
    $CurrentPackage = Get-Content -LiteralPath $CurrentPackagePath -Raw | ConvertFrom-Json
    if ($CurrentPackage.application_version -and $CurrentPackage.application_version -ne $Pending.source_version) {
        throw "The installed application changed after this update was prepared."
    }
    if ($Manifest.version -ne $Pending.target_version -or $Manifest.channel -ne $Pending.channel -or (Compare-SemVer ([string]$Manifest.version) ([string]$Pending.source_version)) -le 0) {
        throw "The pending update versions are inconsistent."
    }
    if ((Compare-SemVer ([string]$Pending.source_version) ([string]$Manifest.supported_from)) -lt 0) {
        throw "The installed application is older than this release's supported upgrade floor."
    }
    $Artifacts = @($Manifest.artifacts | Where-Object { $_.kind -eq "portable-windows-x64" -and $_.name -eq $Pending.artifact_name })
    if ($Artifacts.Count -ne 1) { throw "The signed portable artifact is missing." }
    if ((Get-Item -LiteralPath $ArtifactPath).Length -ne [int64]$Artifacts[0].size_bytes) { throw "The update artifact size is invalid." }
    $ArtifactHash = Get-Sha256 $ArtifactPath
    if ($ArtifactHash -ne ([string]$Artifacts[0].sha256).ToLowerInvariant()) { throw "The update artifact digest is invalid." }
    return @{ Manifest=$Manifest; Artifact=$Artifacts[0]; ArtifactPath=$ArtifactPath; CurrentPackage=$CurrentPackage }
}

function Expand-AndVerifyPackage([object]$Verified,[string]$Stage) {
    Expand-Archive -LiteralPath $Verified.ArtifactPath -DestinationPath $Stage
    $Manifests = @(Get-ChildItem -LiteralPath $Stage -Recurse -Filter "portable-package.json" -File)
    if ($Manifests.Count -ne 1) { throw "The update contains an ambiguous portable package." }
    $PackageRoot = $Manifests[0].Directory.FullName
    $PackageManifestHash = Get-Sha256 $Manifests[0].FullName
    if ($PackageManifestHash -ne ([string]$Verified.Artifact.portable_manifest_sha256).ToLowerInvariant()) {
        throw "The portable package manifest does not match the signed release."
    }
    $Package = Get-Content -LiteralPath $Manifests[0].FullName -Raw | ConvertFrom-Json
    if ($Package.schema_version -ne 2 -or $Package.artifact -ne "collectigen-portable-windows-x64" -or $Package.application_version -ne $Verified.Manifest.version) {
        throw "The portable package contract is unsupported."
    }
    $Expected = @{}
    [int64]$Total = 0
    foreach ($File in @($Package.files)) {
        $Relative = Assert-SafeApplicationRelativePath ([string]$File.path)
        $Target = [System.IO.Path]::GetFullPath((Join-Path $PackageRoot $Relative))
        $Prefix = $PackageRoot.TrimEnd("\") + "\"
        if (-not $Target.StartsWith($Prefix,[StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $Target -PathType Leaf)) {
            throw "The portable package inventory is incomplete: $Relative"
        }
        if ((Get-Item -LiteralPath $Target).Length -ne [int64]$File.size_bytes) { throw "Package file size is invalid: $Relative" }
        if ((Get-Sha256 $Target) -ne ([string]$File.sha256).ToLowerInvariant()) {
            throw "Package file digest is invalid: $Relative"
        }
        $Expected[$Relative.ToLowerInvariant()] = $true
        $Total += [int64]$File.size_bytes
    }
    $Actual = @(Get-ChildItem -LiteralPath $PackageRoot -Recurse -File | Where-Object { $_.Name -ne "portable-package.json" })
    foreach ($File in $Actual) {
        $Relative = $File.FullName.Substring($PackageRoot.Length).TrimStart([char[]]"\/")
        if (-not $Expected.ContainsKey($Relative.ToLowerInvariant())) { throw "Portable package contains an unlisted file: $Relative" }
    }
    if ($Actual.Count -ne [int]$Package.payload_file_count -or $Total -ne [int64]$Package.payload_size_bytes) {
        throw "Portable package inventory totals are invalid."
    }
    return @{ Root=$PackageRoot; Manifest=$Package }
}

function Restore-Update([object]$Active) {
    $BackupRoot = Get-SafeRelativePath ([string]$Active.backup)
    foreach ($Entry in @($Active.application_files)) {
        $Target = Get-SafeRelativePath ([string]$Entry.path)
        if ($Entry.existed) {
            $Source = Join-Path $BackupRoot ([string]$Entry.backup)
            New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
            Copy-Item -LiteralPath $Source -Destination $Target -Force
        }
        elseif (Test-Path -LiteralPath $Target -PathType Leaf) { Remove-Item -LiteralPath $Target -Force }
    }
    $UserData = Join-Path $ApplicationRoot "data\user"
    if (Test-Path -LiteralPath $UserData) { Remove-Item -LiteralPath $UserData -Recurse -Force }
    $UserBackup = Join-Path $BackupRoot "mutable\data\user"
    if (Test-Path -LiteralPath $UserBackup) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $UserData) -Force | Out-Null
        Copy-Item -LiteralPath $UserBackup -Destination $UserData -Recurse
    }
    foreach ($Entry in @($Active.mutable_files)) {
        $Target = Get-SafeRelativePath ([string]$Entry.path)
        if ($Entry.existed) {
            $Source = Join-Path $BackupRoot ([string]$Entry.backup)
            New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
            Copy-Item -LiteralPath $Source -Destination $Target -Force
        }
        elseif (Test-Path -LiteralPath $Target -PathType Leaf) { Remove-Item -LiteralPath $Target -Force }
    }
    $Active.status = "rolled_back"
    $Active | Add-Member -NotePropertyName rolled_back_at -NotePropertyValue ([DateTime]::UtcNow.ToString("o")) -Force
    $Active.rollback_requested = $false
    Write-JsonAtomic $ActivePath $Active
    Write-Host "Restored CollectiGen v$($Active.source_version) and its matching pre-update data snapshot."
}

if (Test-Path -LiteralPath $ActivePath) {
    $Active = Get-Content -LiteralPath $ActivePath -Raw | ConvertFrom-Json
    if ($Active.status -eq "applying") {
        Restore-Update $Active
        exit 0
    }
    if ($Active.status -eq "launch_ready") {
        $Recent = $false
        try {
            $AppliedAt = [DateTime]::Parse([string]$Active.applied_at).ToUniversalTime()
            $Recent = ([DateTime]::UtcNow - $AppliedAt).TotalSeconds -lt 30
        } catch { $Recent = $false }
        if ($Recent) {
            Write-Host "The verified update is waiting for its first application process to start."
            exit 0
        }
        Restore-Update $Active
        exit 0
    }
    if ($Active.status -eq "awaiting_health") {
        $Running = Get-Process -Id ([int]$Active.application_process_id) -ErrorAction SilentlyContinue
        if ($Running) {
            Write-Host "CollectiGen is still verifying the updated application startup."
            exit 0
        }
        Restore-Update $Active
        exit 0
    }
    if ($Active.status -eq "healthy" -and $Active.rollback_requested) {
        Restore-Update $Active
        exit 0
    }
}
if (-not (Test-Path -LiteralPath $PendingPath)) { exit 0 }
$Pending = Get-Content -LiteralPath $PendingPath -Raw | ConvertFrom-Json
if ($Pending.status -ne "ready") { exit 0 }

$Transaction = [Guid]::NewGuid().ToString("N")
$Stage = Join-Path $StateRoot "apply-stage-$Transaction"
$BackupRoot = Join-Path $StateRoot "rollback\$Transaction"
New-Item -ItemType Directory -Path $Stage,$BackupRoot -Force | Out-Null
$Active = [ordered]@{
    schema_version = 1
    status = "applying"
    source_version = [string]$Pending.source_version
    target_version = [string]$Pending.target_version
    channel = [string]$Pending.channel
    backup = $BackupRoot.Substring($ApplicationRoot.Length).TrimStart([char[]]"\/").Replace("\","/")
    application_files = @()
    mutable_files = @()
    rollback_requested = $false
    started_at = [DateTime]::UtcNow.ToString("o")
}

try {
    $Verified = Assert-SignedRelease $Pending
    $Expanded = Expand-AndVerifyPackage $Verified $Stage
    $ApplicationPaths = @{}
    foreach ($File in @($Expanded.Manifest.files)) {
        $Relative = Assert-SafeApplicationRelativePath ([string]$File.path)
        $ApplicationPaths[$Relative.ToLowerInvariant()] = $Relative
    }
    if ($Verified.CurrentPackage.schema_version -eq 2) {
        foreach ($File in @($Verified.CurrentPackage.files)) {
            $Relative = Assert-SafeApplicationRelativePath ([string]$File.path)
            $ApplicationPaths[$Relative.ToLowerInvariant()] = $Relative
        }
    }
    $ApplicationEntries = New-Object System.Collections.Generic.List[object]
    foreach ($Relative in @($ApplicationPaths.Values | Sort-Object)) {
        $Target = Join-Path $ApplicationRoot $Relative
        $Entry = [ordered]@{ path=$Relative.Replace("\","/"); existed=(Test-Path -LiteralPath $Target -PathType Leaf); backup="" }
        if ($Entry.existed) {
            $Saved = Join-Path $BackupRoot ("application\" + $Relative)
            New-Item -ItemType Directory -Path (Split-Path -Parent $Saved) -Force | Out-Null
            Copy-Item -LiteralPath $Target -Destination $Saved -Force
            $Entry.backup = $Saved.Substring($BackupRoot.Length).TrimStart([char[]]"\/")
        }
        $ApplicationEntries.Add([pscustomobject]$Entry)
    }
    $CurrentManifest = Join-Path $ApplicationRoot "portable-package.json"
    $ManifestEntry = [ordered]@{ path="portable-package.json"; existed=(Test-Path -LiteralPath $CurrentManifest -PathType Leaf); backup="" }
    if ($ManifestEntry.existed) {
        $Saved = Join-Path $BackupRoot "application\portable-package.json"
        New-Item -ItemType Directory -Path (Split-Path -Parent $Saved) -Force | Out-Null
        Copy-Item -LiteralPath $CurrentManifest -Destination $Saved -Force
        $ManifestEntry.backup = "application\portable-package.json"
    }
    $ApplicationEntries.Add([pscustomobject]$ManifestEntry)
    $Active.application_files = $ApplicationEntries.ToArray()

    $UserData = Join-Path $ApplicationRoot "data\user"
    if (Test-Path -LiteralPath $UserData) {
        New-Item -ItemType Directory -Path (Join-Path $BackupRoot "mutable\data") -Force | Out-Null
        Copy-Item -LiteralPath $UserData -Destination (Join-Path $BackupRoot "mutable\data\user") -Recurse
    }
    $MutableEntries = New-Object System.Collections.Generic.List[object]
    $MutableCandidates = @("saved_rules.json","data\settings.json","data\tags.json","data\tasks.json","data\characters.json","data\series.json","data\discovered_tags.json" | ForEach-Object { Join-Path $ApplicationRoot $_ })
    foreach ($Target in $MutableCandidates) {
        $Relative = $Target.Substring($ApplicationRoot.Length).TrimStart([char[]]"\/")
        $Entry = [ordered]@{ path=$Relative.Replace("\","/"); existed=(Test-Path -LiteralPath $Target -PathType Leaf); backup="" }
        if ($Entry.existed) {
            $Saved = Join-Path $BackupRoot ("mutable\" + $Relative)
            New-Item -ItemType Directory -Path (Split-Path -Parent $Saved) -Force | Out-Null
            Copy-Item -LiteralPath $Target -Destination $Saved -Force
            $Entry.backup = $Saved.Substring($BackupRoot.Length).TrimStart([char[]]"\/")
        }
        $MutableEntries.Add([pscustomobject]$Entry)
    }
    $Active.mutable_files = $MutableEntries.ToArray()
    Write-JsonAtomic $ActivePath $Active

    foreach ($File in @($Expanded.Manifest.files)) {
        $Relative = Assert-SafeApplicationRelativePath ([string]$File.path)
        $Source = Join-Path $Expanded.Root $Relative
        $Target = Join-Path $ApplicationRoot $Relative
        New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Target -Force
    }
    $NewApplicationPaths = @{}
    foreach ($File in @($Expanded.Manifest.files)) {
        $Relative = Assert-SafeApplicationRelativePath ([string]$File.path)
        $NewApplicationPaths[$Relative.ToLowerInvariant()] = $true
    }
    foreach ($Relative in @($ApplicationPaths.Values)) {
        if (-not $NewApplicationPaths.ContainsKey($Relative.ToLowerInvariant())) {
            $Retired = Join-Path $ApplicationRoot $Relative
            if (Test-Path -LiteralPath $Retired -PathType Leaf) { Remove-Item -LiteralPath $Retired -Force }
        }
    }
    Copy-Item -LiteralPath (Join-Path $Expanded.Root "portable-package.json") -Destination $CurrentManifest -Force
    $Active.status = "launch_ready"
    $Active.applied_at = [DateTime]::UtcNow.ToString("o")
    Write-JsonAtomic $ActivePath $Active
    Remove-Item -LiteralPath $PendingPath -Force
    Write-Host "Applied verified CollectiGen v$($Pending.target_version). Startup will now verify migrations and application health."
}
catch {
    $Active.application_files = @($Active.application_files)
    $Active.mutable_files = @($Active.mutable_files)
    if ($Active.application_files.Count -gt 0) {
        try { Restore-Update ([pscustomobject]$Active) } catch { Write-Warning "Automatic update rollback also failed: $_" }
    }
    throw
}
finally {
    if (Test-Path -LiteralPath $Stage) { Remove-Item -LiteralPath $Stage -Recurse -Force }
}
