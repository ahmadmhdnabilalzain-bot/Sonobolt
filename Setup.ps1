$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$djaiPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $djaiPython)) {
    & py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 is required to create this local environment.' }
}
$uvTool = Get-Command uv -ErrorAction SilentlyContinue
if ($uvTool) {
    & $uvTool.Source pip install --python $djaiPython -r requirements-windows.lock.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
    & $uvTool.Source pip install --python $djaiPython --no-deps -e .
} else {
    & $djaiPython -m ensurepip --upgrade
    & $djaiPython -m pip install -r requirements-windows.lock.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
    & $djaiPython -m pip install --no-deps -e .
}
if ($LASTEXITCODE -ne 0) { throw 'Project installation failed.' }
$ffmpegTarget = Join-Path $PSScriptRoot '.runtime\ffmpeg'
if (-not ((Test-Path -LiteralPath (Join-Path $ffmpegTarget 'ffmpeg.exe')) -and (Test-Path -LiteralPath (Join-Path $ffmpegTarget 'ffprobe.exe')))) {
    # FFmpeg's official download page links to these Windows builds. The latest
    # release archive is verified against its publisher's SHA-256 before extraction.
    $downloadFolder = Join-Path $PSScriptRoot ('.runtime\ffmpeg-download-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $downloadFolder -Force | Out-Null
    $archive = Join-Path $downloadFolder 'ffmpeg.zip'
    $baseUrl = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
    Invoke-WebRequest -Uri $baseUrl -OutFile $archive -UseBasicParsing
    $checksumText = (Invoke-WebRequest -Uri ($baseUrl + '.sha256') -UseBasicParsing).Content
    $checksumMatch = [regex]::Match([string]$checksumText, '\b[0-9a-fA-F]{64}\b')
    if (-not $checksumMatch.Success) { throw 'The publisher checksum could not be parsed.' }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $checksumMatch.Value) { throw 'FFmpeg checksum mismatch.' }
    $expanded = Join-Path $downloadFolder 'expanded'
    Expand-Archive -LiteralPath $archive -DestinationPath $expanded
    $downloadedBinary = Get-ChildItem -LiteralPath $expanded -Filter ffmpeg.exe -Recurse | Select-Object -First 1
    if (-not $downloadedBinary) { throw 'FFmpeg was not found in the verified archive.' }
    New-Item -ItemType Directory -Path $ffmpegTarget -Force | Out-Null
    Copy-Item -LiteralPath $downloadedBinary.FullName -Destination $ffmpegTarget
    Copy-Item -LiteralPath (Join-Path $downloadedBinary.DirectoryName 'ffprobe.exe') -Destination $ffmpegTarget
    $downloadRoot = Split-Path $downloadedBinary.DirectoryName -Parent
    Get-ChildItem -LiteralPath $downloadRoot -File | Where-Object { $_.Name -match 'license|readme' } | Copy-Item -Destination $ffmpegTarget
    [PSCustomObject]@{ url=$baseUrl; sha256=$checksumMatch.Value; installedAt=(Get-Date).ToString('o') } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $ffmpegTarget 'download.json') -Encoding UTF8
}
& $djaiPython -m djai doctor
if ($LASTEXITCODE -ne 0) { throw 'Local runtime check failed.' }
Write-Host 'DJAI is ready. Run Start-DJAI.ps1 to select a recording.' -ForegroundColor Green
