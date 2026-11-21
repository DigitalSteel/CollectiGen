param(
    [ValidateSet('Prepare','ExecuteReviewed','Policy')][string]$Mode = 'Prepare',
    [string]$HostBuildRoot = 'D:\SwarmUI\src\bin\live_release',
    [string]$EvidenceRoot,
    [string]$ApprovedPreparationSha256,
    [switch]$ExecutionAuthorized
)
$ErrorActionPreference = 'Stop'

# Policy helpers are callable with synthetic roots; Policy mode performs no IO.
function Assert-ContainedArtifact([string]$Root, [string]$Path, [long]$MaxBytes = 16777216) {
    $base = [IO.Path]::GetFullPath($Root).TrimEnd('\','/')
    $full = [IO.Path]::GetFullPath($Path)
    if (!$full.StartsWith($base + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'Artifact escapes its approved root.' }
    $walk = $full
    while ($true) {
        $item = Get-Item -LiteralPath $walk -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse artifacts are refused.' }
        if ($walk -eq $base) { break }
        $walk = Split-Path $walk -Parent
    }
    $item = Get-Item -LiteralPath $full
    if ($item.PSIsContainer -or $item.Length -gt $MaxBytes -or $item.Length -lt 1) { throw 'Artifact size/type is not qualified.' }
    return $full
}

function Get-ManagedPolicy {
    return [ordered]@{
        'SwarmUI.dll' = @('SwarmUI/0.9.8.3', 'SwarmUI.dll')
        'Newtonsoft.Json.dll' = @('Newtonsoft.Json/13.0.4', 'lib/net6.0/Newtonsoft.Json.dll')
        'FreneticUtilities.dll' = @('FreneticLLC.FreneticUtilities/1.1.4', 'lib/net8.0/FreneticUtilities.dll')
        'LiteDB.dll' = @('LiteDB/5.0.21', 'lib/netstandard2.0/LiteDB.dll')
        'SixLabors.ImageSharp.dll' = @('SixLabors.ImageSharp/3.1.12', 'lib/net6.0/SixLabors.ImageSharp.dll')
        'LLamaSharp.dll' = @('LLamaSharp/0.25.0', 'lib/net8.0/LLamaSharp.dll')
        'CommunityToolkit.HighPerformance.dll' = @('CommunityToolkit.HighPerformance/8.4.0', 'lib/net8.0/CommunityToolkit.HighPerformance.dll')
        'Microsoft.Bcl.AsyncInterfaces.dll' = @('Microsoft.Bcl.AsyncInterfaces/9.0.8', 'lib/netstandard2.1/Microsoft.Bcl.AsyncInterfaces.dll')
        'Microsoft.Extensions.AI.Abstractions.dll' = @('Microsoft.Extensions.AI.Abstractions/9.7.1', 'lib/net8.0/Microsoft.Extensions.AI.Abstractions.dll')
        'Microsoft.Extensions.Logging.Abstractions.dll' = @('Microsoft.Extensions.Logging.Abstractions/9.0.8', 'lib/net8.0/Microsoft.Extensions.Logging.Abstractions.dll')
        'System.Numerics.Tensors.dll' = @('System.Numerics.Tensors/9.0.8', 'lib/net8.0/System.Numerics.Tensors.dll')
    }
}

function Assert-DependencyMetadata($Metadata) {
    if ($Metadata.runtimeTarget.name -ne '.NETCoreApp,Version=v8.0') { throw 'Unqualified runtime target.' }
    $target = $Metadata.targets.PSObject.Properties['.NETCoreApp,Version=v8.0'].Value
    foreach ($entry in (Get-ManagedPolicy).GetEnumerator()) {
        $package = $target.PSObject.Properties[$entry.Value[0]].Value
        if (!$package -or $entry.Value[1] -notin @($package.runtime.PSObject.Properties.Name)) { throw "Unqualified dependency metadata: $($entry.Key)" }
    }
}

function Get-ArtifactIdentity([string]$Path, [long]$MaxBytes = 16777216) {
    $handle=[IO.File]::Open($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    try {
        if ($handle.Length -lt 1 -or $handle.Length -gt $MaxBytes) { throw 'Artifact exceeds the bounded identity read.' }
        return [ordered]@{ name=[IO.Path]::GetFileName($Path); bytes=$handle.Length;
            sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($handle)).ToLowerInvariant() }
    } finally { $handle.Dispose() }
}

function Assert-NoReparseAncestors([string]$Path) {
    $walk = [IO.Path]::GetFullPath($Path)
    while ($walk) {
        if ((Get-Item -LiteralPath $walk -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse ancestor refused.' }
        $walk = Split-Path $walk -Parent
    }
}

function Assert-ExactKeys($Value, [string[]]$Keys) {
    if (@(Compare-Object @($Value.PSObject.Properties.Name | Sort-Object) @($Keys | Sort-Object)).Count) { throw 'Unsupported preparation fields.' }
}

function Get-FixtureSources {
    return @('tests/fixtures/swarm_companion_host/Program.cs',
        'integrations/swarmui/CollectiGenReadOnlyInventory/CollectiGenReadOnlyInventory.cs',
        'integrations/swarmui/CollectiGenReadOnlyInventory/InventoryContract.cs')
}

function Read-ReviewedPreparation([string]$Base, [string]$Directory, [string]$ExpectedHash) {
    Assert-NoReparseAncestors $Base
    Assert-NoReparseAncestors $Directory
    $path=Assert-ContainedArtifact $Base (Join-Path $Directory 'preparation.json') 1048576
    $stream=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    try {
        if ($stream.Length -lt 1 -or $stream.Length -gt 1048576) { throw 'Preparation exceeds bounds.' }
        $bytes=[byte[]]::new([int]$stream.Length); $stream.ReadExactly($bytes)
    } finally { $stream.Dispose() }
    if ($ExpectedHash -cnotmatch '^[a-f0-9]{64}$' -or
        [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant() -cne $ExpectedHash) { throw 'The exact reviewed preparation hash is required.' }
    $value=[Text.Encoding]::UTF8.GetString($bytes).TrimStart([char]0xfeff) | ConvertFrom-Json
    Assert-ExactKeys $value @('schema','status','hostBuildRoot','host','companion','harness','sources',
        'dependencyMetadata','requests','timeoutSeconds','coverage','compiler','sdkReferences','runner')
    if ($value.schema -ne 1 -or $value.status -ne 'compiled-not-executed' -or $value.requests -ne 12 -or $value.timeoutSeconds -ne 90) { throw 'Unqualified preparation.' }
    foreach($field in @('companion','harness','dependencyMetadata','compiler','runner')) {
        Assert-ExactKeys $value.$field @('name','bytes','sha256')
    }
    if ($value.companion.name -ne 'CollectiGenReadOnlyInventory.dll' -or $value.harness.name -ne 'HostQualification.dll' -or
        $value.dependencyMetadata.name -ne 'SwarmUI.deps.json' -or $value.compiler.name -ne 'csc.dll' -or
        $value.runner.name -ne 'qualify_swarm_companion_host.ps1') { throw 'Invalid preparation filenames.' }
    if (@($value.host).Count -ne 11 -or @($value.sources).Count -ne 3 -or @($value.sdkReferences).Count -gt 512) { throw 'Invalid preparation counts.' }
    if (@($value.host.name | Sort-Object -Unique).Count -ne 11 -or @($value.sources.relativePath | Sort-Object -Unique).Count -ne 3) { throw 'Duplicate input identity.' }
    foreach($row in $value.host) {
        Assert-ExactKeys $row @('name','bytes','sha256','assembly')
        if ($row.name -notin (Get-ManagedPolicy).Keys) { throw 'Unapproved dependency filename.' }
    }
    foreach($row in $value.sources) {
        Assert-ExactKeys $row @('name','bytes','sha256','relativePath')
        if ($row.relativePath -notin (Get-FixtureSources) -or $row.name -ne [IO.Path]::GetFileName($row.relativePath)) { throw 'Unapproved source path.' }
    }
    foreach($row in $value.sdkReferences) { Assert-ExactKeys $row @('name','bytes','sha256','path') }
    return $value
}

function Open-PinnedArtifact([string]$Path, $Expected) {
    if ($Expected.sha256 -cnotmatch '^[a-f0-9]{64}$' -or $Expected.bytes -lt 1 -or $Expected.bytes -gt 16777216) { throw 'Invalid input identity.' }
    $handle=[IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    try {
        $hash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($handle)).ToLowerInvariant()
        if ($hash -ne $Expected.sha256 -or $handle.Length -ne $Expected.bytes) { throw 'Execution input changed before pinning.' }
        $handle.Position=0
        return $handle
    }
    catch { $handle.Dispose(); throw }
}

function Assert-RecordedIdentity([string]$Path, $Expected) {
    if ($Expected.sha256 -cnotmatch '^[a-f0-9]{64}$' -or $Expected.bytes -lt 1 -or $Expected.bytes -gt 16777216) { throw 'Invalid recorded identity.' }
    $actual = Get-ArtifactIdentity $Path $Expected.bytes
    if ($actual.sha256 -ne $Expected.sha256 -or $actual.bytes -ne $Expected.bytes) { throw 'Qualification input changed.' }
}

function Copy-NewArtifact([string]$Source, [string]$Destination, $Expected) {
    $sourceHandle=Open-PinnedArtifact $Source $Expected
    try {
        $destinationHandle=[IO.File]::Open($Destination,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try { $sourceHandle.CopyTo($destinationHandle); $destinationHandle.Flush($true) }
        finally { $destinationHandle.Dispose() }
    } finally { $sourceHandle.Dispose() }
    Assert-RecordedIdentity $Destination $Expected
}

function Get-FailureSummary($Result, [int]$ExpectedProcessId) {
    Assert-ExactKeys $Result @('status','requests','checks','processId','stage','errorCategory')
    if ($Result.status -ne 'failed' -or $Result.processId -ne $ExpectedProcessId -or
        $Result.requests -lt 0 -or $Result.requests -gt 12 -or $Result.checks -lt 0 -or $Result.checks -gt 1000 -or
        $Result.stage -notin @('Bootstrap','Configuration','SessionDatabase','CompanionLoad','SessionSetup','HttpStart','Requests','Cleanup','Result') -or
        $Result.errorCategory -notin @('dependency','http','timeout','file_io','check_or_state','invocation','unexpected')) { throw 'Invalid aggregate failure result.' }
    return [ordered]@{status='failed';stage=$Result.stage;errorCategory=$Result.errorCategory;
        checks=$Result.checks;requests=$Result.requests;processId=$ExpectedProcessId;realDispatchQualified=$false}
}

if ($Mode -eq 'Policy') { return }
if ($Mode -eq 'ExecuteReviewed' -and !$ExecutionAuthorized) { throw 'Separate execution authorization is required; preparation never executes host code.' }

$repo = Split-Path $PSScriptRoot -Parent
$taskBase = Join-Path $repo '.tmp/swarm-companion-real-host'
$dotnet = 'C:\Program Files\dotnet\dotnet.exe'
$compiler = 'C:\Program Files\dotnet\sdk\8.0.425\Roslyn\bincore\csc.dll'
$companionRelative = '.tmp/swarm-companion-host/eed96508903d472094b1f5803102cbcd/CollectiGenReadOnlyInventory.dll'
$companionHash = 'a58d6b1bf367e6e37609a879c5bc9931ad56b6fe202ca0e3843d24db0886bd2a'
$hostHash = '1a7908c4edd3424a50881d56ecba0a910840e7a2af1a452514de812cb8d2ad03'
$sources = @(Get-FixtureSources)
$policy = Get-ManagedPolicy

if ($Mode -eq 'Prepare') {
    if ($EvidenceRoot) { throw 'Preparation creates a new owned directory; existing output roots are refused.' }
    Assert-NoReparseAncestors $HostBuildRoot
    $metadata = Assert-ContainedArtifact $HostBuildRoot (Join-Path $HostBuildRoot 'SwarmUI.deps.json') 1048576
    $metadataHandle=[IO.File]::Open($metadata,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    try {
        if ($metadataHandle.Length -lt 1 -or $metadataHandle.Length -gt 1048576) { throw 'Dependency metadata exceeds bounds.' }
        $metadataBytes=[byte[]]::new([int]$metadataHandle.Length); $metadataHandle.ReadExactly($metadataBytes)
    } finally { $metadataHandle.Dispose() }
    $metadataFact=[ordered]@{name='SwarmUI.deps.json';bytes=$metadataBytes.Length;
        sha256=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($metadataBytes)).ToLowerInvariant()}
    Assert-DependencyMetadata ([Text.Encoding]::UTF8.GetString($metadataBytes).TrimStart([char]0xfeff) | ConvertFrom-Json)
    $facts = @()
    foreach ($name in $policy.Keys) {
        $path = Assert-ContainedArtifact $HostBuildRoot (Join-Path $HostBuildRoot $name)
        $fact = Get-ArtifactIdentity $path
        $fact.assembly = [Reflection.AssemblyName]::GetAssemblyName($path).FullName # PE identity only; never Assembly.Load.
        $facts += $fact
    }
    if (($facts | Where-Object name -eq 'SwarmUI.dll').sha256 -ne $hostHash) { throw 'Host bytes differ from the reviewed build.' }
    if (($facts | Measure-Object bytes -Sum).Sum -gt 67108864) { throw 'Managed dependencies exceed 64 MiB.' }
    $companion = Assert-ContainedArtifact $repo (Join-Path $repo $companionRelative)
    $companionFact = Get-ArtifactIdentity $companion
    if ($companionFact.sha256 -ne $companionHash) { throw 'Companion differs from the qualified offline build.' }
    Assert-NoReparseAncestors (Join-Path $repo '.tmp')
    New-Item -ItemType Directory -Path $taskBase -Force | Out-Null
    Assert-NoReparseAncestors $taskBase
    $EvidenceRoot = Join-Path $taskBase ([guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $EvidenceRoot | Out-Null
    $output = Join-Path $EvidenceRoot 'HostQualification.dll'
    $sourceFacts = @($sources | ForEach-Object { $f=Get-ArtifactIdentity (Join-Path $repo $_); $f.relativePath=$_; $f })
    $argsFile = @('-nologo','-target:exe','-langversion:12','-nullable:enable','-warnaserror+','-warnaserror-:1701',('-out:"'+$output+'"'))
    $refs = @()
    foreach ($pack in @('Microsoft.NETCore.App.Ref','Microsoft.AspNetCore.App.Ref')) {
        $refs += Get-ChildItem -LiteralPath "C:\Program Files\dotnet\packs\$pack\8.0.31\ref\net8.0" -Filter '*.dll'
    }
    $argsFile += $refs | ForEach-Object { '-r:"'+$_.FullName+'"' }
    # Only these host references are needed by the fixture compiler. Other pinned
    # managed dependencies above support public constructor metadata at execution.
    foreach ($name in @('SwarmUI.dll','Newtonsoft.Json.dll','FreneticUtilities.dll','LiteDB.dll')) {
        $argsFile += '-r:"'+(Join-Path $HostBuildRoot $name)+'"'
    }
    $argsFile += '"'+(Join-Path $repo $sources[0])+'"'
    $response = Join-Path $EvidenceRoot 'compile.rsp'
    $argsFile | Set-Content -LiteralPath $response -Encoding UTF8
    $compileLog = & $dotnet $compiler ('@'+$response) 2>&1
    $compileExit = $LASTEXITCODE
    $compileLog | Set-Content -LiteralPath (Join-Path $EvidenceRoot 'compile.log') -Encoding UTF8
    if ($compileExit -ne 0) { throw "Offline fixture compilation failed; retained $EvidenceRoot" }
    foreach ($fact in $facts) { Assert-RecordedIdentity (Join-Path $HostBuildRoot $fact.name) $fact }
    Assert-RecordedIdentity $metadata $metadataFact
    foreach ($fact in $sourceFacts) { Assert-RecordedIdentity (Join-Path $repo $fact.relativePath) $fact }
    $manifest = [ordered]@{ schema=1; status='compiled-not-executed'; hostBuildRoot=[IO.Path]::GetFullPath($HostBuildRoot);
        host=$facts; companion=$companionFact; harness=(Get-ArtifactIdentity $output); sources=$sourceFacts;
        dependencyMetadata=$metadataFact; requests=12; timeoutSeconds=90;
        coverage='real assembly loading, public PrepExtension and API dispatch; not normal loader/startup';
        compiler=(Get-ArtifactIdentity $compiler); runner=(Get-ArtifactIdentity $PSCommandPath);
        sdkReferences=@($refs | ForEach-Object { $f=Get-ArtifactIdentity $_.FullName; $f.path=$_.FullName; $f }) }
    $manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $EvidenceRoot 'preparation.json') -Encoding UTF8
    Write-Output "Compiled only. No host execution. Review: $EvidenceRoot"
    return
}

# This branch requires a separate reviewed execution action; never used by Prepare.
$prepared = Read-ReviewedPreparation $taskBase $EvidenceRoot $ApprovedPreparationSha256
Assert-RecordedIdentity $PSCommandPath $prepared.runner
if ([IO.Path]::GetFullPath($HostBuildRoot) -ne $prepared.hostBuildRoot) { throw 'Approved host root changed.' }
Assert-NoReparseAncestors $HostBuildRoot
Assert-NoReparseAncestors $EvidenceRoot
Assert-RecordedIdentity (Assert-ContainedArtifact $HostBuildRoot (Join-Path $HostBuildRoot 'SwarmUI.deps.json') 1048576) $prepared.dependencyMetadata
if (@($prepared.host).Count -ne $policy.Count -or @($prepared.host.name | Sort-Object -Unique).Count -ne $policy.Count) { throw 'Invalid dependency set.' }
foreach ($fact in $prepared.host) {
    if ($fact.name -notin $policy.Keys) { throw 'Unapproved dependency filename.' }
    $path=Assert-ContainedArtifact $HostBuildRoot (Join-Path $HostBuildRoot $fact.name)
    Assert-RecordedIdentity $path $fact
}
if (($prepared.host | Where-Object name -eq 'SwarmUI.dll').sha256 -ne $hostHash -or $prepared.companion.sha256 -ne $companionHash) { throw 'Unqualified host or companion identity.' }
foreach ($source in $sources) {
    $fact=@($prepared.sources | Where-Object relativePath -eq $source)
    if ($fact.Count -ne 1) { throw 'Missing source identity.' }
    Assert-RecordedIdentity (Assert-ContainedArtifact $repo (Join-Path $repo $source)) $fact[0]
}
$harness=Assert-ContainedArtifact $EvidenceRoot (Join-Path $EvidenceRoot 'HostQualification.dll')
Assert-RecordedIdentity $harness $prepared.harness
$companion=Assert-ContainedArtifact $repo (Join-Path $repo $companionRelative)
Assert-RecordedIdentity $companion $prepared.companion
$fixture=Join-Path $EvidenceRoot ('run-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $fixture | Out-Null
foreach ($fact in $prepared.host) { Copy-NewArtifact (Join-Path $HostBuildRoot $fact.name) (Join-Path $fixture $fact.name) $fact }
Copy-NewArtifact $harness (Join-Path $fixture 'HostQualification.dll') $prepared.harness
Copy-NewArtifact $companion (Join-Path $fixture 'CollectiGenReadOnlyInventory.dll') $prepared.companion
$extensionFolder=Join-Path $fixture 'extension'; New-Item -ItemType Directory -Path $extensionFolder | Out-Null
$extensionFact=$prepared.sources | Where-Object relativePath -eq $sources[1]
Copy-NewArtifact (Join-Path $repo $sources[1]) (Join-Path $extensionFolder 'CollectiGenReadOnlyInventory.cs') $extensionFact
'{"runtimeOptions":{"tfm":"net8.0","rollForward":"Disable","frameworks":[{"name":"Microsoft.NETCore.App","version":"8.0.31"},{"name":"Microsoft.AspNetCore.App","version":"8.0.31"}]}}' | Set-Content -LiteralPath (Join-Path $fixture 'HostQualification.runtimeconfig.json') -Encoding UTF8
$start=[Diagnostics.ProcessStartInfo]::new($dotnet)
$start.ArgumentList.Add((Join-Path $fixture 'HostQualification.dll'))
$start.ArgumentList.Add($fixture)
$start.WorkingDirectory=$fixture; $start.UseShellExecute=$false; $start.CreateNoWindow=$true
$start.WindowStyle=[Diagnostics.ProcessWindowStyle]::Hidden
$start.RedirectStandardOutput=$true; $start.RedirectStandardError=$true
$start.Environment.Clear()
foreach($key in @('SystemRoot','WINDIR')) { $start.Environment[$key]=[Environment]::GetEnvironmentVariable($key) }
$start.Environment['TEMP']=$fixture; $start.Environment['TMP']=$fixture
$start.Environment['DOTNET_ROOT']='C:\Program Files\dotnet'
$start.Environment['DOTNET_CLI_TELEMETRY_OPTOUT']='1'
$start.Environment['ASPNETCORE_ENVIRONMENT']='Production'
$process=[Diagnostics.Process]::new(); $process.StartInfo=$start
$pins=[Collections.Generic.List[IO.FileStream]]::new()
$started=$false
try {
    # These read-shared handles deny content writes/deletion until the child exits.
    foreach($fact in @($prepared.host)+@($prepared.harness,$prepared.companion)) {
        $pins.Add((Open-PinnedArtifact (Join-Path $fixture $fact.name) $fact))
    }
    $pins.Add((Open-PinnedArtifact (Join-Path $extensionFolder 'CollectiGenReadOnlyInventory.cs') $extensionFact))
    $runtimePath=Join-Path $fixture 'HostQualification.runtimeconfig.json'
    $pins.Add((Open-PinnedArtifact $runtimePath (Get-ArtifactIdentity $runtimePath)))
    Assert-NoReparseAncestors $fixture
    $started=$process.Start()
    if (!$started) { throw 'Owned fixture failed to start.' }
    # Discard raw host logs and exceptions; only the allowlisted aggregate file is read.
    $drainOut=$process.StandardOutput.BaseStream.CopyToAsync([IO.Stream]::Null)
    $drainErr=$process.StandardError.BaseStream.CopyToAsync([IO.Stream]::Null)
    $watch=[Diagnostics.Stopwatch]::StartNew()
    while (!$process.WaitForExit(1000)) {
        if ($watch.Elapsed.TotalSeconds -ge 90) { $process.Kill(); throw 'Owned fixture exceeded 90 seconds.' }
    }
    Assert-NoReparseAncestors $fixture
    if ($process.ExitCode -ne 0) {
        try {
            $failurePath=Assert-ContainedArtifact $fixture (Join-Path $fixture 'execution-result.json') 8192
            $failure=Get-Content -LiteralPath $failurePath -Raw -Encoding UTF8 | ConvertFrom-Json
            Get-FailureSummary $failure $process.Id | ConvertTo-Json
        }
        catch { [ordered]@{status='failed';stage='bootstrap-or-result-unavailable';errorCategory='process_exit';processId=$process.Id;realDispatchQualified=$false} | ConvertTo-Json }
        throw 'Real-host fixture failed; aggregate evidence only, no live qualification claimed.'
    }
    $resultPath=Assert-ContainedArtifact $fixture (Join-Path $fixture 'execution-result.json') 8192
    $result=Get-Content -LiteralPath $resultPath -Raw -Encoding UTF8 | ConvertFrom-Json
    Assert-ExactKeys $result @('status','requests','checks','processId','serverIncarnation','companionModule','realDispatch','normalLoaderQualified','installed')
    if ($result.status -ne 'passed' -or $result.requests -ne 12 -or $result.checks -lt 12 -or $result.processId -ne $process.Id -or
        $result.realDispatch -ne $true -or $result.normalLoaderQualified -ne $false -or $result.installed -ne $false) { throw 'Incomplete real-host result.' }
    [ordered]@{status=$result.status;requests=$result.requests;checks=$result.checks;processId=$process.Id;
        realDispatch=$true;normalLoaderQualified=$false;installed=$false;fixture=$fixture} | ConvertTo-Json
}
finally {
    if ($started -and !$process.HasExited) {
        $process.Kill()
        if (!$process.WaitForExit(5000)) { throw "Owned process $($process.Id) exit is unconfirmed; cleanup is not qualified." }
    }
    foreach($pin in $pins) { $pin.Dispose() }
    $process.Dispose()
}
