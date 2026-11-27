# Instalador del taller de video de Creator OS (Windows).
# Lo abre "Instalar Creator OS.bat" con doble clic. Se puede volver a correr: no rompe lo instalado.
# Qué hace: revisa Python y ffmpeg, crea el entorno (.venv), instala lo necesario,
# pregunta cómo transcribir y deja todo listo para /creator-os:instalar.
#
# Opciones (desde una terminal: "Instalar Creator OS.bat" -Revisar):
#   -Revisar        solo revisa: no crea .venv, no instala nada, no pregunta y no escribe creator-os.env.
#   -SinPreguntar   no hace preguntas: ffmpeg no se instala si falta y la transcripción queda en el
#                   computador (o como ya estaba en creator-os.env).
# Al final muestra cuánto tardó cada paso y deja el registro en instalar.log (sin claves).
param(
  [switch]$Revisar,
  [switch]$SinPreguntar
)
$ErrorActionPreference = "Stop"
$motor = Split-Path -Parent $PSScriptRoot
Set-Location $motor
$log = Join-Path $motor "instalar.log"
$preguntar = -not ($Revisar -or $SinPreguntar)
$tiempos = New-Object System.Collections.Generic.List[object]
$pendientes = 0

function Write-Log($t) { Add-Content -Path $log -Value ("[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $t) -Encoding UTF8 }
function Paso($t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan; Write-Log "== $t"; $script:pasoNombre = $t; $script:pasoInicio = Get-Date }
function Fin-Paso($estado) {
  $s = [math]::Round(((Get-Date) - $script:pasoInicio).TotalSeconds, 1)
  $script:tiempos.Add([pscustomobject]@{ Paso = $script:pasoNombre; Estado = $estado; Segundos = $s })
  Write-Log "   ($estado, $s s)"
}
function Ok($t) { Write-Host "   OK  $t" -ForegroundColor Green; Write-Log "   OK  $t" }
function Falta($t) { Write-Host "   FALTA  $t" -ForegroundColor Yellow; Write-Log "   FALTA  $t"; $script:pendientes++ }
function Salir($codigo) {
  Write-Host ""
  Write-Host "Tiempo por paso:"
  foreach ($t in $tiempos) { $l = "   {0,-9} {1,6} s  {2}" -f $t.Estado, $t.Segundos, $t.Paso; Write-Host $l; Write-Log $l }
  if (-not $SinPreguntar) { Read-Host "Enter para cerrar" | Out-Null }
  exit $codigo
}

$inicio = Get-Date
Write-Host "Creator OS · instalador del taller de video" -ForegroundColor White
Write-Host "Carpeta del motor: $motor"
Write-Log "Inicio. Motor: $motor. Revisar=$Revisar SinPreguntar=$SinPreguntar"
if ($Revisar) { Write-Host "Modo revisar: no se crea ni se instala nada." -ForegroundColor White }

Paso "1/5 Python"
$py = $null
foreach ($c in @("py -3", "python", "python3")) {
  try { $v = & cmd /c "$c --version" 2>$null; if ($LASTEXITCODE -eq 0 -and $v -match "Python 3\.(1[0-9])") { $py = $c; Ok "$v ($c)"; break } } catch {}
}
if (-not $py) {
  Falta "Python 3.10 o más nuevo."
  Write-Host "   Instálalo con:  winget install -e --id Python.Python.3.12   (o desde python.org, marcando 'Add to PATH')"
  Write-Host "   Luego vuelve a abrir este instalador."
  Fin-Paso "FALTA"
  if (-not $Revisar) { Salir 1 }
} else { Fin-Paso "OK" }

Paso "2/5 ffmpeg"
$ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
$fp = Get-Command ffprobe -ErrorAction SilentlyContinue
if ($ff -and $fp) { Ok (& ffmpeg -version | Select-Object -First 1); Fin-Paso "OK" } else {
  Falta "ffmpeg y ffprobe (los usa el editor de video)."
  if ($preguntar) {
    $r = Read-Host "   ¿Lo instalo con winget ahora? (s/n)"
    if ($r -match "^[sS]") {
      winget install -e --id Gyan.FFmpeg
      Write-Host "   Cierra y vuelve a abrir este instalador para que Windows lo encuentre."
      Fin-Paso "INSTALADO"; Salir 0
    }
  }
  Write-Host "   Puedes seguir, pero el editor no funcionará hasta instalarlo."
  Fin-Paso "FALTA"
}

Paso "3/5 Entorno y librerías (la primera vez tarda 4 a 8 minutos)"
$vpy = Join-Path $motor ".venv\Scripts\python.exe"
if ($Revisar) {
  if (Test-Path $vpy) {
    Ok "Entorno .venv ya existe"
    & $vpy -c "import faster_whisper, fastapi, yaml, httpx, numpy, av" 2>$null
    if ($LASTEXITCODE -eq 0) { Ok "Librerías instaladas"; Fin-Paso "OK" } else { Falta "Faltan librerías (sin -Revisar se instalan)."; Fin-Paso "FALTA" }
  } else { Falta "No hay entorno .venv (sin -Revisar se crea)."; Fin-Paso "FALTA" }
} elseif (-not $py) {
  Falta "Sin Python no se puede crear el entorno."; Fin-Paso "FALTA"
} else {
  if (-not (Test-Path $vpy)) { & cmd /c "$py -m venv .venv"; Ok "Entorno .venv creado" } else { Ok "Entorno .venv ya existe" }
  & $vpy -m pip install --upgrade pip --quiet
  & $vpy -m pip install -r requirements.txt --quiet
  if ($LASTEXITCODE -ne 0) { Falta "No se pudieron instalar las librerías. Revisa tu internet y vuelve a correr."; Fin-Paso "FALTA"; Salir 1 }
  Ok "Librerías instaladas"; Fin-Paso "OK"
}

Paso "4/5 Cómo transcribir tus videos"
$envf = Join-Path $motor "creator-os.env"
$actual = $null
if (Test-Path $envf) { $actual = (Get-Content $envf -Encoding UTF8 | Where-Object { $_ -match "^TRANSCRIBER=" } | Select-Object -First 1) -replace "^TRANSCRIBER=", "" }
if (-not $preguntar) {
  if ($actual) { Ok "Transcripción: $actual (ya estaba en creator-os.env)" }
  elseif ($Revisar) { Write-Host "   Sin elegir todavía (sin -Revisar se pregunta)." }
  else { Set-Content -Path $envf -Encoding UTF8 -Value @("TRANSCRIBER=whisper", "WHISPER_MODEL=small"); Ok "Transcripción en tu computador (Whisper small)" }
  Fin-Paso "OK"
} else {
  Write-Host "   1) En tu computador (gratis; tarda más o menos lo que dura el video en este PC)"
  Write-Host "   2) AssemblyAI (de pago, mucho más rápido; envía solo el AUDIO a AssemblyAI)"
  $op = Read-Host "   Elige 1 o 2 [1]"
  if ($op -eq "2") {
    $k = Read-Host "   Pega tu clave de AssemblyAI (queda solo en este computador, en creator-os.env)" -AsSecureString
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($k))
    Set-Content -Path $envf -Encoding UTF8 -Value @("TRANSCRIBER=assemblyai", "ASSEMBLYAI_API_KEY=$plain")
    Ok "Transcripción con AssemblyAI"
  } else {
    Set-Content -Path $envf -Encoding UTF8 -Value @("TRANSCRIBER=whisper", "WHISPER_MODEL=small")
    Ok "Transcripción en tu computador (Whisper small)"
  }
  Fin-Paso "OK"
}

Paso "5/5 Revisión final"
if (Test-Path $vpy) {
  & $vpy scripts\validar_recetas.py --help *> $null
  if ($LASTEXITCODE -eq 0) { Ok "El motor responde"; Fin-Paso "OK" } else { Falta "El motor no responde: escribe al grupo de soporte con una captura de esta ventana."; Fin-Paso "FALTA" }
} else { Falta "Sin entorno .venv no se puede probar el motor."; Fin-Paso "FALTA" }

$min = [math]::Round(((Get-Date) - $inicio).TotalMinutes, 1)
Write-Host ""
if ($pendientes -eq 0) {
  Write-Host "Listo en $min minutos." -ForegroundColor Green
  Write-Host "Siguiente paso: abre la app de Claude (pestaña Code) y escribe /creator-os:instalar"
  Write-Host "Carpeta del motor (te la pedirá): $motor"
  Write-Log "Listo en $min minutos."
  Salir 0
}
Write-Host "Quedaron $pendientes cosas pendientes ($min minutos). Arréglalas y vuelve a abrir el instalador." -ForegroundColor Yellow
Write-Log "Terminó con $pendientes pendientes en $min minutos."
Salir 1
