$ErrorActionPreference = 'Stop'
$djaiSecretDirectory = Join-Path $env:USERPROFILE '.djai\secrets'
$djaiSecretFile = Join-Path $djaiSecretDirectory 'gemini-api-key.dpapi'
if (Test-Path -LiteralPath $djaiSecretFile) {
    throw 'An encrypted Gemini key already exists. No existing key was overwritten.'
}
$djaiSecureKey = Read-Host 'Paste your Google AI Studio Gemini API key (hidden input)' -AsSecureString
try {
    if ($djaiSecureKey.Length -lt 20) { throw 'The supplied key is too short.' }
    New-Item -ItemType Directory -Path $djaiSecretDirectory -Force | Out-Null
    $djaiEncryptedKey = ConvertFrom-SecureString -SecureString $djaiSecureKey
    [IO.File]::WriteAllText($djaiSecretFile, $djaiEncryptedKey, [Text.Encoding]::ASCII)
    Write-Host 'Gemini key saved with Windows user encryption. The key was not printed.'
    Write-Host 'Return to Codex and say: Gemini key saved.'
}
finally {
    if ($null -ne $djaiSecureKey) { $djaiSecureKey.Dispose() }
    $djaiEncryptedKey = $null
}
