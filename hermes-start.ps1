# Start Hermes from this folder: the Desktop app, `cli [ARGS...]` for any hermes command,
# or `gateway` to run the gateway alone.
$ErrorActionPreference = 'Stop'

$app = Join-Path $PSScriptRoot 'app'
$receipt = Join-Path $app '.hermes\kit-install'
if ($args.Count -gt 0 -and $args[0] -notin 'cli', 'gateway') { throw "unknown argument: $($args[0]) (expected nothing, cli or gateway)" }
if (-not (Test-Path $receipt)) { throw 'Hermes is not installed yet. Run hermes-install.cmd first.' }
$recorded = @([System.IO.File]::ReadAllLines($receipt))
if ($recorded[0] -ne $app) {
    Write-Host 'This folder was moved; repairing the installation...'
    & (Join-Path $PSScriptRoot 'hermes-install.ps1') -Minimal:($recorded -contains '-Minimal')
}
$hermes = (Get-ChildItem (Join-Path $app '.hermes\bin\hermes.*') | Select-Object -First 1).FullName
if ($args.Count -gt 0) {
    $rest = @($args | Select-Object -Skip 1)
    if ($args[0] -eq 'gateway') { $rest = @('gateway', 'run') + $rest }
    & $hermes @rest
} else {
    & $hermes desktop --source --hermes-root $app
}
exit $LASTEXITCODE
