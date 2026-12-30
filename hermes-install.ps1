# Install Hermes from this folder. Run hermes-install.cmd once; start with hermes-start.cmd.
#   -Minimal   skip Chromium (agent browser) and cua-driver (computer use)
param([switch]$Minimal)
$ErrorActionPreference = 'Stop'

$app = Join-Path $PSScriptRoot 'app'
$receipt = Join-Path $app '.hermes\kit-install'
if (-not (Test-Path $receipt)) {
    $free = (New-Object System.IO.DriveInfo ([System.IO.Path]::GetPathRoot($app))).AvailableFreeSpace
    if ($free -lt 5e9) { throw "about 5 GB of free disk space is needed, $([math]::Round($free / 1e9, 1)) GB is free" }
}

$setup = @{}
if ($Minimal) { $setup.Without = @('chromium', 'cua-driver') }
# Another Hermes on this machine keeps its hermes command. The kit starts from its own launcher.
$hermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $env:LOCALAPPDATA 'hermes' }
if (@(Get-ChildItem (Join-Path $hermesHome 'bin\hermes.*') -ErrorAction SilentlyContinue).Count -gt 0) {
    Write-Host 'Keeping the existing hermes command; use hermes-start.cmd cli for this copy.'
    $setup.NoPublish = $true
}
& (Join-Path $app 'setup-hermes.ps1') @setup

$hermes = Get-ChildItem (Join-Path $app '.hermes\bin\hermes.*') | Select-Object -First 1
if (-not $hermes) { throw "setup finished without a launcher in $app\.hermes\bin" }
& $hermes.FullName desktop --source --build-only --hermes-root $app
if ($LASTEXITCODE -ne 0) { throw 'the Desktop build failed - see output above' }
$lines = @($app)
if ($Minimal) { $lines += '-Minimal' }
[System.IO.File]::WriteAllLines($receipt, [string[]]$lines)
Write-Host "`nHermes is installed. Start it with hermes-start.cmd" -ForegroundColor Green
