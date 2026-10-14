# Source proposal only. Requires PowerShell 7.4+/.NET 8+ on Windows.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('NewRecipient','Upload','VerifyReservation')][string]$Mode,
    [Parameter(Mandatory)][string]$PrivateKeyPath,
    [string]$PublicKeyPath,
    [string]$EnvelopePath,
    [string]$ExpectedEnvelopeSha256,
    [string]$ExpectedRunId,
    [string]$ExpectedSourceCommit,
    [string]$ExpectedPlaintextSha256,
    [string]$AudioPath,
    [string]$PrivateResultPath,
    [int]$ObservedBalanceBefore = -1,
    [int]$ObservedBalanceAfter = -1,
    [switch]$AutoTopUpObservedDisabled
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$entropy = [Text.Encoding]::UTF8.GetBytes('DJAI RoEx recipient v1')

function Save-NewBytes([string]$path, [byte[]]$data) {
    $stream = [IO.File]::Open($path, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
    try { $stream.Write($data, 0, $data.Length); $stream.Flush($true) }
    finally { $stream.Dispose() }
}

function Get-Sha([byte[]]$data) {
    return [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($data)).ToLowerInvariant()
}

function Check-UniqueJson([System.Text.Json.JsonElement]$element, [int]$depth = 0) {
    if ($depth -gt 16) { throw 'JSON rejected.' }
    if ($element.ValueKind -eq [System.Text.Json.JsonValueKind]::Object) {
        $keys = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
        foreach ($property in $element.EnumerateObject()) {
            if (-not $keys.Add($property.Name)) { throw 'JSON rejected.' }
            Check-UniqueJson $property.Value ($depth + 1)
        }
    } elseif ($element.ValueKind -eq [System.Text.Json.JsonValueKind]::Array) {
        foreach ($item in $element.EnumerateArray()) { Check-UniqueJson $item ($depth + 1) }
    }
}

function Decode-Json([byte[]]$data) {
    if ($data.Length -gt 131072) { throw 'JSON rejected.' }
    $text = [Text.UTF8Encoding]::new($false, $true).GetString($data)
    $document = [System.Text.Json.JsonDocument]::Parse($text)
    try { Check-UniqueJson $document.RootElement }
    finally { $document.Dispose() }
    return ConvertFrom-Json -InputObject $text -AsHashtable
}

function Check-Keys($value, [string[]]$expected) {
    if ($value -isnot [Collections.IDictionary] -or $value.Count -ne $expected.Count) { throw 'Fields rejected.' }
    $keys = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($name in $value.Keys) { [void]$keys.Add([string]$name) }
    foreach ($name in $expected) { if (-not $keys.Contains($name)) { throw 'Fields rejected.' } }
}

function Check-StorageUrl([string]$value) {
    if ($value.Length -gt 8192 -or $value -match '[\x00-\x20\\]') { throw 'Destination rejected.' }
    $uri = [Uri]::new($value, [UriKind]::Absolute)
    if ($uri.Scheme -cne 'https' -or $uri.Host -cne 'storage.googleapis.com' -or $uri.Port -ne 443 -or
        $uri.UserInfo -or $uri.Fragment -or -not $uri.Query -or $uri.AbsolutePath -eq '/') {
        throw 'Destination rejected.'
    }
    return $uri
}

$rsa = $null; $aes = $null; $client = $null; $stream = $null; $content = $null
$privateDer = $null; $key = $null; $plaintext = $null
try {
    if (-not $IsWindows -or [Environment]::Version.Major -lt 8) { throw 'Platform rejected.' }
    if ($Mode -eq 'NewRecipient') {
        if (-not $PublicKeyPath) { throw 'Public path required.' }
        if ([IO.File]::Exists($PrivateKeyPath) -or [IO.File]::Exists($PublicKeyPath)) { throw 'Recipient exists.' }
        $rsa = [Security.Cryptography.RSA]::Create(4096)
        $privateDer = $rsa.ExportPkcs8PrivateKey()
        $protected = [Security.Cryptography.ProtectedData]::Protect($privateDer, $entropy,
            [Security.Cryptography.DataProtectionScope]::CurrentUser)
        Save-NewBytes $PrivateKeyPath $protected
        Save-NewBytes $PublicKeyPath ([Text.Encoding]::ASCII.GetBytes($rsa.ExportSubjectPublicKeyInfoPem()))
        Write-Output ('Recipient public SHA-256: ' + (Get-Sha ($rsa.ExportSubjectPublicKeyInfo())))
        return
    }
    if ($ExpectedEnvelopeSha256 -cnotmatch '^[0-9a-f]{64}$' -or
        $ExpectedRunId -cnotmatch '^[0-9]{1,20}$' -or $ExpectedSourceCommit -cnotmatch '^[0-9a-f]{40}$') {
        throw 'External binding required.'
    }
    if ($Mode -eq 'Upload' -and (-not $PrivateResultPath -or [IO.File]::Exists($PrivateResultPath) -or
        [IO.File]::Exists($PrivateResultPath + '.completed') -or $ObservedBalanceBefore -lt 100 -or
        $ObservedBalanceAfter -ne $ObservedBalanceBefore -or -not $AutoTopUpObservedDisabled)) {
        throw 'Exclusive attempt and zero-debit observation required.'
    }
    if ($Mode -eq 'VerifyReservation' -and $ExpectedPlaintextSha256 -cnotmatch '^[0-9a-f]{64}$') {
        throw 'Expected offline reservation hash required.'
    }
    # This expected digest comes from the operator's fresh official artifact/run
    # verification, never from an untrusted field inside the envelope itself.
    $envelopeBytes = [IO.File]::ReadAllBytes($EnvelopePath)
    if ((Get-Sha $envelopeBytes) -cne $ExpectedEnvelopeSha256) { throw 'Envelope differs.' }
    $envelope = Decode-Json $envelopeBytes
    Check-Keys $envelope @('schema','aad_b64','wrapped_key_b64','nonce_b64','ciphertext_b64','tag_b64')
    if ($envelope.schema -cne 'roex-encrypted-handoff-v1') { throw 'Schema rejected.' }
    $aad = [Convert]::FromBase64String($envelope.aad_b64)
    $binding = Decode-Json $aad
    Check-Keys $binding @('pilot_id','purpose','run_id','source_commit','recipient_sha256')
    $expectedPurpose = if ($Mode -eq 'Upload') { 'upload_ticket' } else { 'credit_reservation' }
    if ($binding.pilot_id -cne 'right-now-roex-100-credit-20261014' -or
        $binding.purpose -cne $expectedPurpose -or $binding.run_id -cne $ExpectedRunId -or
        $binding.source_commit -cne $ExpectedSourceCommit) { throw 'Binding rejected.' }
    $privateDer = [Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes($PrivateKeyPath),
        $entropy, [Security.Cryptography.DataProtectionScope]::CurrentUser)
    $rsa = [Security.Cryptography.RSA]::Create()
    $consumed = 0
    $rsa.ImportPkcs8PrivateKey($privateDer, [ref]$consumed)
    if ($consumed -ne $privateDer.Length -or $rsa.KeySize -ne 4096 -or
        (Get-Sha ($rsa.ExportSubjectPublicKeyInfo())) -cne $binding.recipient_sha256) { throw 'Recipient rejected.' }
    $key = $rsa.Decrypt([Convert]::FromBase64String($envelope.wrapped_key_b64),
        [Security.Cryptography.RSAEncryptionPadding]::OaepSHA256)
    $nonce = [Convert]::FromBase64String($envelope.nonce_b64)
    $ciphertext = [Convert]::FromBase64String($envelope.ciphertext_b64)
    $tag = [Convert]::FromBase64String($envelope.tag_b64)
    if ($key.Length -ne 32 -or $nonce.Length -ne 12 -or $tag.Length -ne 16 -or $ciphertext.Length -gt 65536) {
        throw 'Cipher geometry rejected.'
    }
    $aes = [Security.Cryptography.AesGcm]::new($key, 16)
    $plaintext = [byte[]]::new($ciphertext.Length)
    $aes.Decrypt($nonce, $ciphertext, $tag, $plaintext, $aad)
    if ($Mode -eq 'VerifyReservation') {
        if ((Get-Sha $plaintext) -cne $ExpectedPlaintextSha256) { throw 'Reservation differs.' }
        [void](Decode-Json $plaintext)
        Write-Output 'Offline reservation decrypted with exact AAD and payload hash; no network or audio operation.'
        return
    }
    $ticket = Decode-Json $plaintext
    Check-Keys $ticket @('signed_url','readable_url','media_sha256','bytes','content_type','expires_unix')
    if ($ticket.media_sha256 -cnotmatch '^[0-9a-f]{64}$' -or
        ($ticket.bytes -isnot [long] -and $ticket.bytes -isnot [int]) -or
        ($ticket.expires_unix -isnot [long] -and $ticket.expires_unix -isnot [int])) { throw 'Ticket types rejected.' }
    $now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    if ($ticket.expires_unix -le ($now + 60) -or $ticket.expires_unix -gt ($now + 3600)) { throw 'Ticket expired.' }
    $destination = Check-StorageUrl $ticket.signed_url
    [void](Check-StorageUrl $ticket.readable_url)
    $mime = @{'.wav'='audio/wav';'.mp3'='audio/mpeg';'.flac'='audio/flac'}[[IO.Path]::GetExtension($AudioPath).ToLowerInvariant()]
    if (-not $mime -or $ticket.content_type -cne $mime) { throw 'MIME rejected.' }
    $stream = [IO.File]::Open($AudioPath, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    if ($stream.Length -ne $ticket.bytes -or $stream.Length -lt 1 -or $stream.Length -gt 67108864) { throw 'Audio size rejected.' }
    $hash = [Security.Cryptography.SHA256]::Create()
    try { $actual = [Convert]::ToHexString($hash.ComputeHash($stream)).ToLowerInvariant() }
    finally { $hash.Dispose() }
    if ($actual -cne $ticket.media_sha256) { throw 'Audio identity rejected.' }
    $stream.Position = 0
    # Exclusive durable operator/account acknowledgement exists before network.
    # Keep it on every uncertain outcome; this path can never permit another PUT.
    $attempt = [Text.Encoding]::UTF8.GetBytes((@{state='upload_attempt_reserved_before_put';
        media_sha256=$ticket.media_sha256;bytes=$ticket.bytes;run_id=$ExpectedRunId;
        source_commit=$ExpectedSourceCommit;observed_balance_before=$ObservedBalanceBefore;
        observed_balance_after=$ObservedBalanceAfter;auto_top_up_observed_disabled=$true;
        envelope_sha256=$ExpectedEnvelopeSha256;retry_permitted=$false} | ConvertTo-Json -Compress))
    $protectedAttempt = [Security.Cryptography.ProtectedData]::Protect($attempt, $entropy,
        [Security.Cryptography.DataProtectionScope]::CurrentUser)
    Save-NewBytes $PrivateResultPath $protectedAttempt
    [Array]::Clear($attempt, 0, $attempt.Length)
    $handler = [Net.Http.HttpClientHandler]::new(); $handler.AllowAutoRedirect = $false
    $client = [Net.Http.HttpClient]::new($handler); $client.Timeout = [TimeSpan]::FromSeconds(120)
    $content = [Net.Http.StreamContent]::new($stream)
    $content.Headers.ContentType = [Net.Http.Headers.MediaTypeHeaderValue]::new($mime)
    # Exactly one raw storage PUT, no API key, no redirect and no retry.
    $response = $client.PutAsync($destination, $content).GetAwaiter().GetResult()
    try { if ([int]$response.StatusCode -notin @(200,201,204)) { throw 'Upload refused.' } }
    finally { $response.Dispose() }
    $privateResult = [Text.Encoding]::UTF8.GetBytes((@{readable_url=$ticket.readable_url;
        media_sha256=$ticket.media_sha256;run_id=$ExpectedRunId;source_commit=$ExpectedSourceCommit;
        observed_balance_before=$ObservedBalanceBefore;observed_balance_after=$ObservedBalanceAfter;
        auto_top_up_observed_disabled=$true;envelope_sha256=$ExpectedEnvelopeSha256} | ConvertTo-Json -Compress))
    $protectedResult = [Security.Cryptography.ProtectedData]::Protect($privateResult, $entropy,
        [Security.Cryptography.DataProtectionScope]::CurrentUser)
    Save-NewBytes ($PrivateResultPath + '.completed') $protectedResult
    [Array]::Clear($privateResult, 0, $privateResult.Length)
    Write-Output 'Approved bytes uploaded once; private receipt saved with DPAPI. No capability was printed.'
} catch {
    throw 'RoEx handoff refused or uncertain. No retry was attempted; inspect private state before recovery.'
} finally {
    foreach ($buffer in @($privateDer,$key,$plaintext)) {
        if ($null -ne $buffer) { [Array]::Clear($buffer, 0, $buffer.Length) }
    }
    foreach ($resource in @($content,$stream,$client,$aes,$rsa)) {
        if ($null -ne $resource) { $resource.Dispose() }
    }
}
