param([string]$Sesion = $env:KAPSIM_SESION)
$ErrorActionPreference = 'Stop'
if (-not $Sesion) { $Sesion = 'datos_api/.perfil/sesion.json' }
$Perfil = Get-Content -LiteralPath $Sesion -Raw | ConvertFrom-Json
if ($Perfil.url -notmatch '^http://127\.0\.0\.1:[0-9]{4,5}$') {
    throw 'La sesión debe usar http://127.0.0.1:puerto.'
}
curl.exe --noproxy '*' --fail-with-body --silent --show-error -H "Authorization: Bearer $($Perfil.token)" "$($Perfil.url)/v1/info"
if ($LASTEXITCODE -ne 0) { throw "curl terminó con código $LASTEXITCODE." }
