[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$PrivateKeyPath,
    [string]$KeyId = "tag-manager-release-2026",
    [string]$TrustStorePath = ""
)

$ErrorActionPreference = "Stop"
$RepositoryRoot = Split-Path -Parent $PSScriptRoot
if (-not $TrustStorePath) { $TrustStorePath = Join-Path $RepositoryRoot "data\defaults\release-trust.json" }
$PrivateKeyPath = [System.IO.Path]::GetFullPath($PrivateKeyPath)
$TrustStorePath = [System.IO.Path]::GetFullPath($TrustStorePath)
if (Test-Path -LiteralPath $PrivateKeyPath) { throw "The private key path already exists; refusing to overwrite it." }
if ($KeyId -notmatch '^[a-z0-9][a-z0-9._-]{2,63}$') { throw "The release key ID is invalid." }
$RepositoryPrefix = [System.IO.Path]::GetFullPath($RepositoryRoot).TrimEnd("\") + "\"
if ($PrivateKeyPath.StartsWith($RepositoryPrefix,[StringComparison]::OrdinalIgnoreCase)) {
    throw "The private release key must be created outside the repository."
}

$Trust = if (Test-Path -LiteralPath $TrustStorePath) {
    Get-Content -LiteralPath $TrustStorePath -Raw | ConvertFrom-Json
} else { [pscustomobject]@{ schema_version=1; keys=@() } }
if ($Trust.schema_version -ne 1) { throw "The release trust store schema is unsupported." }
if (@($Trust.keys | Where-Object key_id -eq $KeyId).Count) { throw "The trust store already contains key ID $KeyId." }

function Convert-Base64Url([byte[]]$Value) {
    return [Convert]::ToBase64String($Value).TrimEnd("=").Replace("+","-").Replace("/","_")
}
function Convert-BigEndianInteger([byte[]]$Value) {
    [int64]$Result = 0
    foreach ($Byte in $Value) { $Result = ($Result * 256) + $Byte }
    return $Result
}

$Rsa = New-Object System.Security.Cryptography.RSACryptoServiceProvider 3072
try { $Parameters = $Rsa.ExportParameters($true) }
finally { $Rsa.PersistKeyInCsp = $false; $Rsa.Dispose() }

$Private = [ordered]@{
    schema_version = 1
    key_id = $KeyId
    algorithm = "rsa-pkcs1v15-sha256"
    modulus = [Convert]::ToBase64String($Parameters.Modulus)
    exponent = [Convert]::ToBase64String($Parameters.Exponent)
    d = [Convert]::ToBase64String($Parameters.D)
    p = [Convert]::ToBase64String($Parameters.P)
    q = [Convert]::ToBase64String($Parameters.Q)
    dp = [Convert]::ToBase64String($Parameters.DP)
    dq = [Convert]::ToBase64String($Parameters.DQ)
    inverse_q = [Convert]::ToBase64String($Parameters.InverseQ)
}
New-Item -ItemType Directory -Path (Split-Path -Parent $PrivateKeyPath) -Force | Out-Null
$Private | ConvertTo-Json | Set-Content -LiteralPath $PrivateKeyPath -Encoding utf8

$Public = [pscustomobject]@{
    key_id = $KeyId
    algorithm = "rsa-pkcs1v15-sha256"
    status = "active"
    modulus = Convert-Base64Url $Parameters.Modulus
    exponent = Convert-BigEndianInteger $Parameters.Exponent
}
$Trust.keys = @($Trust.keys) + @($Public)
New-Item -ItemType Directory -Path (Split-Path -Parent $TrustStorePath) -Force | Out-Null
$Temporary = "$TrustStorePath.$([Guid]::NewGuid().ToString('N')).tmp"
$Trust | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $Temporary -Encoding utf8
Move-Item -LiteralPath $Temporary -Destination $TrustStorePath -Force

Write-Host "Created release public key: $TrustStorePath"
Write-Host "Created release private key: $PrivateKeyPath"
Write-Warning "Keep the private key offline and out of version control. Back it up separately before the first signed release."
