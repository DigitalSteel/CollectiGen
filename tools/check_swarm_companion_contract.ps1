param()
$ErrorActionPreference = 'Stop'
# SDK-only compilation: no dotnet build/restore, package feeds or host runtime reads.
$repoRoot = Split-Path $PSScriptRoot -Parent
$taskOutput = Join-Path $repoRoot ('.tmp/swarm-companion-contract/' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $taskOutput -Force | Out-Null
$dotnet = (Get-Command dotnet -ErrorAction Stop).Source
$sdkRoot = Split-Path $dotnet -Parent
$sdk = Get-ChildItem (Join-Path $sdkRoot 'sdk') -Directory | Where-Object Name -Like '8.*' | Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
$coreRef = Get-ChildItem (Join-Path $sdkRoot 'packs/Microsoft.NETCore.App.Ref') -Directory | Where-Object Name -Like '8.*' | Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
$aspRef = Get-ChildItem (Join-Path $sdkRoot 'packs/Microsoft.AspNetCore.App.Ref') -Directory | Where-Object Name -Like '8.*' | Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
if (!$sdk -or !$coreRef -or !$aspRef) { throw 'Installed .NET 8 SDK and reference packs are required; no downloads attempted.' }
$sources = @('integrations/swarmui/CollectiGenReadOnlyInventory/InventoryContract.cs',
    'integrations/swarmui/CollectiGenReadOnlyInventory/CollectiGenReadOnlyInventory.cs',
    'tests/fixtures/swarm_companion_contract/SwarmApiStubs.cs',
    'tests/fixtures/swarm_companion_contract/Program.cs')
$binary = Join-Path $taskOutput 'SyntheticCompanion.dll'
$response = @('-nologo', '-target:exe', '-langversion:12', '-nullable:enable', '-warnaserror+', ('-out:"' + $binary + '"'))
foreach ($pack in @($coreRef, $aspRef)) {
    $response += Get-ChildItem (Join-Path $pack.FullName 'ref/net8.0') -Filter '*.dll' | ForEach-Object { '-r:"' + $_.FullName + '"' }
}
$response += $sources | ForEach-Object { '"' + (Join-Path $repoRoot $_) + '"' }
$responseFile = Join-Path $taskOutput 'compile.rsp'
$response | Set-Content -LiteralPath $responseFile -Encoding UTF8
& $dotnet (Join-Path $sdk.FullName 'Roslyn/bincore/csc.dll') ('@' + $responseFile)
if ($LASTEXITCODE -ne 0) { throw "Synthetic compile failed: $taskOutput" }
'{"runtimeOptions":{"tfm":"net8.0","frameworks":[{"name":"Microsoft.NETCore.App","version":"8.0.0"},{"name":"Microsoft.AspNetCore.App","version":"8.0.0"}]}}' | Set-Content -LiteralPath (Join-Path $taskOutput 'SyntheticCompanion.runtimeconfig.json') -Encoding UTF8
$result = & $dotnet $binary
if ($LASTEXITCODE -ne 0) { throw "Synthetic contract checks failed: $taskOutput" }
$result | Set-Content -LiteralPath (Join-Path $taskOutput 'result.json') -Encoding UTF8
$sources | ForEach-Object { Get-FileHash -LiteralPath (Join-Path $repoRoot $_) -Algorithm SHA256 } | Select-Object Path, Hash | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskOutput 'source-hashes.json') -Encoding UTF8
Write-Output $result
Write-Output "Evidence: $taskOutput"
