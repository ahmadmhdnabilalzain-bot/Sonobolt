param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$djConfig = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'windows-install.json') -Raw | ConvertFrom-Json
$env:PATH = $djConfig.ffmpegBin + ';' + $env:PATH
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$djExitCode = 1
try {
    if ($CheckOnly) {
        & $djConfig.python -X utf8 (Join-Path $PSScriptRoot 'local_launcher.py') --check
        exit $LASTEXITCODE
    }
    Write-Host 'AI DJ Mixing System - local test' -ForegroundColor Cyan
    Write-Host 'Uses the OpenAI API for song selection and audio transcription. API usage is billed separately.'
    Write-Host 'This repository uses first-chorus echo transitions; exact mix duration and second-chorus instructions are not implemented.'
    $djSongsFolder = Join-Path $PSScriptRoot 'songs'
    $djSongs = @(Get-ChildItem -LiteralPath $djSongsFolder -File -Filter '*.mp3')
    if ($djSongs.Count -lt 2) {
        Write-Host ('Copy at least two MP3 songs into: ' + $djSongsFolder) -ForegroundColor Yellow
        & explorer.exe $djSongsFolder
        Read-Host 'Once the files are copied, press Enter to continue' | Out-Null
        $djSongs = @(Get-ChildItem -LiteralPath $djSongsFolder -File -Filter '*.mp3')
        if ($djSongs.Count -lt 2) { throw 'At least two MP3 files are needed. Add them and launch again.' }
    }
    $djKeyFile = Join-Path $djConfig.runtimeRoot 'openai-key.xml'
    if (-not $env:OPENAI_API_KEY) {
        if (-not (Test-Path -LiteralPath $djKeyFile)) {
            Write-Host 'Enter your OpenAI API key below. Input is hidden and saved encrypted for this Windows user.'
            Write-Host 'Create a key at https://platform.openai.com/api-keys and configure API billing there.'
            $djNewKey = Read-Host 'OpenAI API key' -AsSecureString
            if ($djNewKey.Length -eq 0) { throw 'No key entered. Installation is ready; launch again when you have an API key.' }
            $djNewKey | Export-Clixml -LiteralPath $djKeyFile
            $djNewKey.Dispose()
        }
        $djSavedKey = Import-Clixml -LiteralPath $djKeyFile
        $djKeyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($djSavedKey)
        try { $env:OPENAI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($djKeyPointer) }
        finally {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($djKeyPointer)
            $djSavedKey.Dispose()
        }
    }
    & $djConfig.python -X utf8 (Join-Path $PSScriptRoot 'local_launcher.py')
    $djExitCode = $LASTEXITCODE
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
} finally {
    Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
    if (-not $CheckOnly) { Read-Host 'Press Enter to close' | Out-Null }
}
exit $djExitCode
