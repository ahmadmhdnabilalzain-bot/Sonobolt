$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$djaiPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $djaiPython)) { throw 'Run Setup.ps1 first.' }
& $djaiPython -m ensurepip --upgrade
& $djaiPython -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw 'CPU runtime installation failed.' }
& $djaiPython -m pip install openai-whisper==20250625 faster-whisper==1.2.1
if ($LASTEXITCODE -ne 0) { throw 'Transcription package installation failed.' }
foreach ($djaiInstaller in @('install-stem-model','install-sound-model','install-lyric-model')) {
    & $djaiPython -X utf8 -m djai $djaiInstaller
    if ($LASTEXITCODE -ne 0) { throw "Model setup failed: $djaiInstaller" }
}
