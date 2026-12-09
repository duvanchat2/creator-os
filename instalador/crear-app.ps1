# Crea la plataforma de Creator OS como aplicación en el escritorio (Windows).
# Uso: powershell -ExecutionPolicy Bypass -File instalador/crear-app.ps1 -Url https://claude.ai/artifact/... -Nombre "Mi marca" [-Navegador chrome|edge|brave] [-Revisar] [-Quitar]
# Hace un acceso directo en el Escritorio y en el menú Inicio, con el icono de KENNY&CO, que abre la plataforma
# en una ventana propia (modo aplicación de Chrome, Brave o Edge). No instala nada ni pide permisos de administrador.
param(
  [Parameter(Mandatory = $true)][string]$Url,
  [string]$Nombre = 'Creator OS',
  [ValidateSet('', 'chrome', 'edge', 'brave')][string]$Navegador = '',
  [switch]$Revisar,
  [switch]$Quitar
)
$ErrorActionPreference = 'Stop'
if ($Url -notmatch '^https://claude\.ai/[A-Za-z0-9_/\-]+$') { Write-Output 'ERROR url: debe ser el link de la plataforma (https://claude.ai/...)'; exit 2 }

function Buscar-Exe($exe) {
  foreach ($raiz in 'HKCU:', 'HKLM:') {
    $k = "$raiz\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\$exe"
    try { $v = (Get-ItemProperty -Path $k -ErrorAction Stop).'(default)'; if ($v -and (Test-Path $v)) { return $v } } catch {}
  }
  foreach ($c in @("$env:ProgramFiles", "${env:ProgramFiles(x86)}", "$env:LOCALAPPDATA")) {
    if (-not $c) { continue }
    foreach ($sub in 'Google\Chrome\Application', 'BraveSoftware\Brave-Browser\Application', 'Microsoft\Edge\Application') {
      $p = Join-Path (Join-Path $c $sub) $exe; if (Test-Path $p) { return $p }
    }
  }
  return $null
}

# El navegador predeterminado del cliente, si es Chrome, Brave o Edge (ahí suele tener su sesión de Claude); si no, Edge.
$progId = ''
try { $progId = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice' -ErrorAction Stop).ProgId } catch {}
$orden = @()
if ($Navegador) { $orden += @{ chrome = 'chrome.exe'; edge = 'msedge.exe'; brave = 'brave.exe' }[$Navegador] }
elseif ($progId -like 'ChromeHTML*') { $orden += 'chrome.exe' }
elseif ($progId -like 'BraveHTML*') { $orden += 'brave.exe' }
elseif ($progId -like 'MSEdgeHTM*') { $orden += 'msedge.exe' }
$orden += 'msedge.exe', 'chrome.exe', 'brave.exe'
$nav = $null
foreach ($e in $orden) { $nav = Buscar-Exe $e; if ($nav) { break } }

$limpio = ($Nombre -replace '[\\/:*?"<>|]', '').Trim(); if (-not $limpio) { $limpio = 'Creator OS' }
$titulo = "$limpio · Creator OS"
$escritorio = [Environment]::GetFolderPath('Desktop')
$inicio = Join-Path ([Environment]::GetFolderPath('Programs')) 'Creator OS'
$lnks = @((Join-Path $escritorio "$titulo.lnk"), (Join-Path $inicio "$titulo.lnk"))

if ($Quitar) { foreach ($l in $lnks) { if (Test-Path $l) { Remove-Item $l -Force } }; Write-Output 'OK quitada'; exit 0 }
if (-not $nav) { Write-Output 'ERROR navegador: no encontré Chrome, Brave ni Edge'; exit 3 }
if ($Revisar) { Write-Output "REVISAR navegador=$nav"; foreach ($l in $lnks) { Write-Output "REVISAR crearía=$l" }; exit 0 }

# El icono se copia a una carpeta fija para que no dependa de dónde quedó el repo.
$dirIcono = Join-Path $env:LOCALAPPDATA 'CreatorOS'
New-Item -ItemType Directory -Force -Path $dirIcono | Out-Null
$icono = Join-Path $dirIcono 'creator-os.ico'
Copy-Item -Force (Join-Path $PSScriptRoot 'icono\creator-os.ico') $icono
New-Item -ItemType Directory -Force -Path $inicio | Out-Null

$sh = New-Object -ComObject WScript.Shell
foreach ($l in $lnks) {
  $s = $sh.CreateShortcut($l)
  $s.TargetPath = $nav
  $s.Arguments = "--app=$Url"
  $s.IconLocation = "$icono,0"
  $s.Description = "Tu plataforma de Creator OS"
  $s.WorkingDirectory = Split-Path $nav
  $s.Save()
}
Write-Output "OK navegador=$nav"
foreach ($l in $lnks) { Write-Output "OK acceso=$l" }
