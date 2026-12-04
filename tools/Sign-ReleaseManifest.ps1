[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$ManifestPath,
    [Parameter(Mandatory=$true)][string]$PrivateKeyPath,
    [string]$OutputPath = ""
)

$ErrorActionPreference = "Stop"
$ManifestPath = [System.IO.Path]::GetFullPath($ManifestPath)
$PrivateKeyPath = [System.IO.Path]::GetFullPath($PrivateKeyPath)
if (-not $OutputPath) { $OutputPath = $ManifestPath + ".sig" }
$OutputPath = [System.IO.Path]::GetFullPath($OutputPath)
$Key = Get-Content -LiteralPath $PrivateKeyPath -Raw | ConvertFrom-Json
if ($Key.schema_version -ne 1 -or $Key.algorithm -ne "rsa-pkcs1v15-sha256" -or -not $Key.key_id) {
    throw "The release private key contract is unsupported."
}
$Parameters = New-Object System.Security.Cryptography.RSAParameters
$Parameters.Modulus = [Convert]::FromBase64String([string]$Key.modulus)
$Parameters.Exponent = [Convert]::FromBase64String([string]$Key.exponent)
$Parameters.D = [Convert]::FromBase64String([string]$Key.d)
$Parameters.P = [Convert]::FromBase64String([string]$Key.p)
$Parameters.Q = [Convert]::FromBase64String([string]$Key.q)
$Parameters.DP = [Convert]::FromBase64String([string]$Key.dp)
$Parameters.DQ = [Convert]::FromBase64String([string]$Key.dq)
$Parameters.InverseQ = [Convert]::FromBase64String([string]$Key.inverse_q)
$Bytes = [System.IO.File]::ReadAllBytes($ManifestPath)
$Rsa = [System.Security.Cryptography.RSA]::Create()
try {
    $Rsa.ImportParameters($Parameters)
    $Signed = $Rsa.SignData(
        $Bytes,
        [System.Security.Cryptography.HashAlgorithmName]::SHA256,
        [System.Security.Cryptography.RSASignaturePadding]::Pkcs1
    )
}
finally { $Rsa.Dispose() }
$Envelope = [ordered]@{
    schema_version = 1
    key_id = [string]$Key.key_id
    algorithm = "rsa-pkcs1v15-sha256"
    manifest_sha256 = (Get-FileHash -LiteralPath $ManifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
    signature = [Convert]::ToBase64String($Signed)
}
$Envelope | ConvertTo-Json | Set-Content -LiteralPath $OutputPath -Encoding utf8
Write-Host "Signed release manifest: $OutputPath"
