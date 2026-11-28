param([string]$Sesion = $env:KAPSIM_SESION)
$ErrorActionPreference = 'Stop'
if (-not $Sesion) { $Sesion = 'datos_api/.perfil/sesion.json' }
$Perfil = Get-Content -LiteralPath $Sesion -Raw | ConvertFrom-Json
if ($Perfil.url -notmatch '^http://127\.0\.0\.1:[0-9]{4,5}$') {
    throw 'La sesión debe usar http://127.0.0.1:puerto.'
}
$Cabecera = @{ Authorization = "Bearer $($Perfil.token)" }
$Base = $Perfil.url
$Documento = Invoke-RestMethod -Uri "$Base/v1/ejemplos/buck" -Headers $Cabecera
$Entrada = @{ documento = $Documento } | ConvertTo-Json -Depth 100 -Compress
$Opciones = @{
    Uri = "$Base/v1/simulaciones"
    Headers = $Cabecera
    Method = 'Post'
    ContentType = 'application/json; charset=utf-8'
    Body = [Text.Encoding]::UTF8.GetBytes($Entrada)
}
$Trabajo = Invoke-RestMethod @Opciones
$UrlTrabajo = "$Base/v1/simulaciones/$($Trabajo.id)"
$Reloj = [Diagnostics.Stopwatch]::StartNew()
while ($Reloj.Elapsed.TotalSeconds -lt 120) {
    $Estado = Invoke-RestMethod -Uri $UrlTrabajo -Headers $Cabecera
    if ($Estado.estado -eq 'completada') {
        Invoke-RestMethod -Uri "$UrlTrabajo/resultados?senales=v%3Aout&puntos=2000" -Headers $Cabecera
        return
    }
    if ($Estado.estado -in 'cancelada', 'tiempo_agotado', 'error') {
        throw "La simulación terminó con estado $($Estado.estado)."
    }
    Start-Sleep -Milliseconds 200
}
throw "Se agotó el plazo de espera. Trabajo $($Trabajo.id)."
