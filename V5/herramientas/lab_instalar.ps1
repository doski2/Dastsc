<#
.SYNOPSIS
  Pone en RailWorks\plugins el plugin de laboratorio (NexusLab), el de V5 (NexusV5) o el de V4.

.DESCRIPTION
  Modos:
    estado   Qué plugin hay instalado y qué ficheros de intercambio quedan (no cambia nada).
    lab      Pone NexusLab.lua como Railworks_GetData_Script.lua (el nombre que carga el juego
             con V4). Guarda antes el que hubiera en V5\datos\plugin_respaldo\. V4 deja de
             recibir telemetría hasta volver con -Modo v4.
    v5       Igual que lab, pero con NexusV5.lua, el plugin de producción de V5.
    v4       Vuelve a poner el Lua de V4 del repo (lua\Railworks_GetData_Script.lua).
    aparte   Prueba de R-02: copia NexusLab.lua como plugins\NexusLab.lua sin tocar el de V4.
             Si aparece plugins\NexusLab_ciclo.txt, el juego carga cualquier .lua de plugins.
    quitar   Quita plugins\NexusLab.lua (lo que pone -Modo aparte).

  Antes de copiar un Lua al juego lo comprueba con luac.exe -p de RailWorks (Lua 5.0.2).
  Siempre borra los ficheros de órdenes de V4 que pueden bloquear la palanca
  (SendCommand.txt, NexusApplyCommands.flag). Los cambios valen al cargar un escenario nuevo.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File V5\herramientas\lab_instalar.ps1 -Modo lab
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('estado', 'lab', 'v5', 'v4', 'aparte', 'quitar')]
    [string]$Modo,
    [string]$RailWorks = $(if ($env:NEXUS_RAILWORKS_DIR) { $env:NEXUS_RAILWORKS_DIR } else { 'C:\Program Files (x86)\Steam\steamapps\common\RailWorks' })
)

$ErrorActionPreference = 'Stop'
$V5 = Split-Path -Parent $PSScriptRoot
$Repo = Split-Path -Parent $V5
$Plugins = Join-Path $RailWorks 'plugins'
$Luac = Join-Path $RailWorks 'luac.exe'
$Destino = Join-Path $Plugins 'Railworks_GetData_Script.lua'
$Aparte = Join-Path $Plugins 'NexusLab.lua'
$Lab = Join-Path $V5 'plugin\lab\NexusLab.lua'
$Prod = Join-Path $V5 'plugin\NexusV5.lua'
$LuaV4 = Join-Path $Repo 'lua\Railworks_GetData_Script.lua'
$Respaldo = Join-Path $V5 'datos\plugin_respaldo'

function Get-Huella([string]$Ruta) {
    if (-not (Test-Path $Ruta)) { return '' }
    return (Get-FileHash -Algorithm SHA256 $Ruta).Hash
}

function Test-Lua([string]$Ruta) {
    if (-not (Test-Path $Luac)) { throw "No encuentro $Luac" }
    & $Luac -p $Ruta
    if ($LASTEXITCODE -ne 0) { throw "luac -p falla con ${Ruta}: no se instala" }
}

function Clear-OrdenesV4 {
    foreach ($n in 'SendCommand.txt', 'NexusApplyCommands.flag') {
        $r = Join-Path $Plugins $n
        if (Test-Path $r) { Remove-Item $r -Force; Write-Output "Borrado $n (podía bloquear la palanca)" }
    }
}

function Clear-Lab {
    Get-ChildItem $Plugins -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -like 'NexusLab_*' -or $_.Name -like 'NexusSonda_*' -or $_.Name -like 'NexusV5_*' } | ForEach-Object {
        Remove-Item $_.FullName -Force
        Write-Output "Borrado $($_.Name)"
    }
}

function Install-Plugin([string]$Origen) {
    Test-Lua $Origen
    if ((Test-Path $Destino) -and ((Get-Huella $Destino) -ne (Get-Huella $Origen))) {
        New-Item -ItemType Directory -Force $Respaldo | Out-Null
        $copia = Join-Path $Respaldo ("Railworks_GetData_Script_{0:yyyyMMddTHHmmss}.lua" -f (Get-Date))
        Copy-Item $Destino $copia
        Write-Output "Respaldo del plugin anterior: $copia"
    }
    Clear-OrdenesV4
    Copy-Item $Origen $Destino -Force
}

function Show-Estado {
    $h = Get-Huella $Destino
    $quien = 'otro (ni V4, ni el lab, ni V5 del repo)'
    if ($h -eq '') { $quien = 'ninguno' }
    elseif ($h -eq (Get-Huella $Lab)) { $quien = 'LAB (NexusLab)' }
    elseif ($h -eq (Get-Huella $Prod)) { $quien = 'V5 (NexusV5)' }
    elseif ($h -eq (Get-Huella $LuaV4)) { $quien = 'V4 (lua\ del repo)' }
    Write-Output "Railworks_GetData_Script.lua: $quien"
    if (Test-Path $Aparte) { Write-Output 'plugins\NexusLab.lua: presente (modo aparte)' }
    Get-ChildItem $Plugins -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -like 'NexusLab_*' -or $_.Name -like 'NexusSonda_*' -or $_.Name -like 'NexusV5_*' -or $_.Name -in 'SendCommand.txt', 'NexusApplyCommands.flag', 'GetData.txt', 'GetData_Error.txt' } |
        ForEach-Object { Write-Output ("  {0,-28} {1:yyyy-MM-dd HH:mm:ss}" -f $_.Name, $_.LastWriteTime) }
    if (Get-Process -Name 'RailWorks*' -ErrorAction SilentlyContinue) {
        Write-Output 'El juego está abierto: los cambios valen al cargar un escenario nuevo.'
    }
}

if (-not (Test-Path $Plugins)) { throw "No existe $Plugins (usa -RailWorks o NEXUS_RAILWORKS_DIR)" }

switch ($Modo) {
    'estado' { Show-Estado }
    'lab' {
        Install-Plugin $Lab
        Write-Output 'Instalado NexusLab. Carga un escenario y entra en cabina; luego: python -m nexus5.lab.captura'
        Show-Estado
    }
    'v5' {
        Install-Plugin $Prod
        Write-Output 'Instalado NexusV5. Carga un escenario y entra en cabina; luego: python -m nexus5.herramientas.humo <tren>'
        Show-Estado
    }
    'v4' {
        Test-Lua $LuaV4
        Clear-OrdenesV4
        Clear-Lab
        if (Test-Path $Aparte) { Remove-Item $Aparte -Force }
        Copy-Item $LuaV4 $Destino -Force
        Write-Output 'Instalado el Lua de V4.'
        Show-Estado
    }
    'aparte' {
        Test-Lua $Lab
        Copy-Item $Lab $Aparte -Force
        Write-Output 'Copiado plugins\NexusLab.lua (V4 sigue igual). Si al cargar un escenario aparece'
        Write-Output 'plugins\NexusLab_ciclo.txt, el juego carga cualquier .lua de plugins (R-02).'
        Write-Output 'Si V4 deja de recibir telemetría, comparten estado: -Modo quitar.'
    }
    'quitar' {
        if (Test-Path $Aparte) { Remove-Item $Aparte -Force; Write-Output 'Quitado plugins\NexusLab.lua' }
        Clear-Lab
        Show-Estado
    }
}
