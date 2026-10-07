param([string]$AudioFile, [switch]$Demo)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
# Bound numerical thread pools on the 16 GB development machine.
$env:OMP_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '4'
try {
    $djaiPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $djaiPython)) { throw 'Run Setup.ps1 to prepare the local environment.' }
    if ($Demo) {
        & $djaiPython -m djai demo --open
    } else {
        if (-not $AudioFile) {
            Add-Type -AssemblyName System.Windows.Forms
            $audioDialog = New-Object System.Windows.Forms.OpenFileDialog
            $audioDialog.Title = 'DJAI — choose a recording to analyze'
            $audioDialog.Filter = 'Audio files|*.wav;*.mp3;*.flac;*.ogg;*.m4a;*.aac;*.aif;*.aiff;*.opus;*.wma'
            $audioDialog.InitialDirectory = Join-Path $PSScriptRoot 'input'
            try {
                if ($audioDialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { exit 0 }
                $AudioFile = $audioDialog.FileName
            } finally { $audioDialog.Dispose() }
        }
        & $djaiPython -m djai analyze $AudioFile --open
    }
    if ($LASTEXITCODE -ne 0) { throw "Analysis exited with code $LASTEXITCODE." }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Read-Host 'Press Enter to close'
    exit 1
}
