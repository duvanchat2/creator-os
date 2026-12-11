# Creator OS 0.3.39 · Acceso directo «Crudos de Creator OS» en el Escritorio (y anclado en el Acceso rápido).
# Uso: powershell -ExecutionPolicy Bypass -File instalador/acceso-crudos.ps1 -Carpeta "<carpeta del cliente>"   [-Quitar]
param(
  [Parameter(Mandatory = $true)][string]$Carpeta,
  [switch]$Quitar
)
$ErrorActionPreference = 'Stop'
$crudos = Join-Path $Carpeta 'CONTENIDO\Crudos'
$refs = Join-Path $Carpeta 'CONTENIDO\Referencias'
$escritorio = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $escritorio 'Crudos de Creator OS.lnk'
if ($Quitar) {
  if (Test-Path $lnk) { Remove-Item $lnk -Force }
  Write-Output 'Acceso directo quitado.'
  exit 0
}
New-Item -ItemType Directory -Force -Path $crudos | Out-Null
New-Item -ItemType Directory -Force -Path $refs | Out-Null
$sh = New-Object -ComObject WScript.Shell
$a = $sh.CreateShortcut($lnk)
$a.TargetPath = $crudos
$a.Description = 'Pon aquí tus videos para que el Editor de Creator OS los edite'
$a.Save()
# Anclar en el Acceso rápido del Explorador (si falla, el acceso del Escritorio basta)
try { (New-Object -ComObject Shell.Application).Namespace($crudos).Self.InvokeVerb('pintohome') } catch {}
Write-Output "Listo: $lnk -> $crudos"
