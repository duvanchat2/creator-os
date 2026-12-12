# Creator OS 0.3.39 · Acceso directo «Crudos de Creator OS» en el Escritorio (y anclado en el Acceso rápido).
# 0.3.40 · Además registra el enlace creatoros://crudos (solo para este usuario) para que el botón «Abrir mi carpeta»
# de la plataforma abra el Explorador en Crudos. Siempre abre esa carpeta fija: no usa nada del enlace.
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
$proto = 'HKCU:\Software\Classes\creatoros'
if ($Quitar) {
  if (Test-Path $lnk) { Remove-Item $lnk -Force }
  if (Test-Path $proto) { Remove-Item $proto -Recurse -Force }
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
# Enlace creatoros://crudos -> Explorador en la carpeta Crudos
New-Item -Path "$proto\shell\open\command" -Force | Out-Null
Set-ItemProperty -Path $proto -Name '(default)' -Value 'URL:Creator OS'
Set-ItemProperty -Path $proto -Name 'URL Protocol' -Value ''
Set-ItemProperty -Path "$proto\shell\open\command" -Name '(default)' -Value ('explorer.exe "' + $crudos + '"')
Write-Output "Listo: $lnk -> $crudos (y creatoros://crudos)"
