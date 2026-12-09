# Instalador del taller de video de Creator OS (Windows).
# Lo abre "Instalar Creator OS.bat" con doble clic. Se puede volver a correr: no rompe lo instalado.
# Qué hace: revisa Git, Python y ffmpeg y, si falta alguno, lo instala con winget (el instalador oficial de
# Windows); crea el entorno (.venv), instala las librerías, pregunta cómo transcribir, descarga el modelo de
# transcripción y deja todo listo para /creator-os:instalar.
#
# Opciones (desde una terminal: "Instalar Creator OS.bat" -Revisar):
#   -Revisar        solo revisa: no crea .venv, no instala nada, no descarga, no pregunta y no escribe creator-os.env.
#   -Transcripcion  whisper | assemblyai: la elección que el cliente ya hizo en el chat. Con ella el instalador no
#                   pregunta cómo transcribir; con assemblyai solo abre la página y la ventana para pegar la clave.
#   -SinPreguntar   no hace preguntas: instala solo lo que falte (Git, Python, ffmpeg) sin pedir confirmación y la
#                   transcripción queda en el computador (o como ya estaba en creator-os.env).
# Windows puede mostrar un aviso de permiso al instalar un programa: lo acepta la persona, no se puede saltar.
# Al final muestra cuánto tardó cada paso y deja el registro en instalar.log (sin claves).
param(
  [switch]$Revisar,
  [switch]$SinPreguntar,
  [ValidateSet('', 'whisper', 'assemblyai')][string]$Transcripcion = ''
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
function Aviso($t) { Write-Host "   AVISO  $t" -ForegroundColor Yellow; Write-Log "   AVISO  $t" }
function Salir($codigo) {
  Write-Host ""
  Write-Host "Tiempo por paso:"
  foreach ($t in $tiempos) { $l = "   {0,-9} {1,6} s  {2}" -f $t.Estado, $t.Segundos, $t.Paso; Write-Host $l; Write-Log $l }
  if (-not $SinPreguntar) { Read-Host "Enter para cerrar" | Out-Null }
  exit $codigo
}

# Después de instalar algo con winget, Windows no actualiza el PATH de esta ventana: lo recargamos
# para no pedirle a la persona que cierre y vuelva a abrir el instalador.
function Actualizar-Path {
  $m = [Environment]::GetEnvironmentVariable("Path", "Machine")
  $u = [Environment]::GetEnvironmentVariable("Path", "User")
  $env:Path = (@($m, $u) | Where-Object { $_ }) -join ";"
}
function Confirmar-Instalar($que) {
  if (-not $preguntar) { return $true }
  $r = Read-Host "   Voy a instalar $que. ¿Continúo? (s/n) [s]"
  return ($r -eq "" -or $r -match "^[sS]")
}
function Instalar-Con-Winget($id, $nombre) {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Aviso "Este Windows no tiene winget. Abre Microsoft Store, busca 'Instalador de aplicación' (App Installer), actualízalo y vuelve a abrir este instalador."
    return $false
  }
  Write-Host "   Instalando $nombre con winget (puede tardar unos minutos). Si Windows pide permiso, acéptalo."
  Write-Log "   winget install $id"
  try { & winget install -e --id $id --silent --accept-package-agreements --accept-source-agreements | Out-Host; $codigo = $LASTEXITCODE } catch { $codigo = 1 }
  Actualizar-Path
  # 0 = instalado; -1978335189 = ya estaba al día
  return ($codigo -eq 0 -or $codigo -eq -1978335189)
}

# Devuelve @{ Exe = ...; Args = @(...) } con un Python 3.10 o más nuevo, o $null.
function Buscar-Python {
  foreach ($c in @("py -3", "python", "python3")) {
    try {
      $v = & cmd /c "$c --version" 2>$null
      if ($LASTEXITCODE -eq 0 -and $v -match "Python 3\.(1[0-9])") {
        $p = $c -split " "
        return @{ Exe = $p[0]; Args = @($p | Select-Object -Skip 1); Texto = "$v ($c)" }
      }
    } catch {}
  }
  # Recién instalado con winget: a veces el PATH aún no lo ve, pero está en su carpeta de siempre.
  foreach ($d in @("Python313", "Python312", "Python311", "Python310")) {
    foreach ($base in @("$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles)) {
      $exe = Join-Path (Join-Path $base $d) "python.exe"
      if (Test-Path $exe) {
        try { $v = & $exe --version; if ($v -match "Python 3\.(1[0-9])") { return @{ Exe = $exe; Args = @(); Texto = "$v ($exe)" } } } catch {}
      }
    }
  }
  return $null
}

# --- AssemblyAI: instrucciones, ventana con botón «Pegar clave» y comprobación (la clave NUNCA va por el chat) ---
function Leer-Clave-Ventana {
  try {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $f = New-Object System.Windows.Forms.Form
    $f.Text = "Creator OS · Clave de AssemblyAI"
    $f.ClientSize = New-Object System.Drawing.Size(520, 190)
    $f.StartPosition = "CenterScreen"; $f.TopMost = $true; $f.FormBorderStyle = "FixedDialog"; $f.MaximizeBox = $false; $f.MinimizeBox = $false
    $l = New-Object System.Windows.Forms.Label
    $l.Text = "En la página de AssemblyAI entra a «API Keys», toca copiar junto a tu clave y vuelve aquí. Luego toca «Pegar clave»."
    $l.Location = New-Object System.Drawing.Point(16, 14); $l.Size = New-Object System.Drawing.Size(488, 44)
    $t = New-Object System.Windows.Forms.TextBox
    $t.UseSystemPasswordChar = $true
    $t.Location = New-Object System.Drawing.Point(16, 66); $t.Size = New-Object System.Drawing.Size(488, 24)
    $bp = New-Object System.Windows.Forms.Button
    $bp.Text = "Pegar clave"; $bp.Location = New-Object System.Drawing.Point(16, 104); $bp.Size = New-Object System.Drawing.Size(140, 32)
    $bp.Add_Click({ try { $x = [System.Windows.Forms.Clipboard]::GetText(); if ($x) { $t.Text = $x.Trim() } else { [System.Windows.Forms.MessageBox]::Show("No hay nada copiado. Copia la clave en la página de AssemblyAI y vuelve a tocar «Pegar clave».", "Creator OS") | Out-Null } } catch {} }.GetNewClosure())
    $bg = New-Object System.Windows.Forms.Button
    $bg.Text = "Guardar"; $bg.Location = New-Object System.Drawing.Point(364, 148); $bg.Size = New-Object System.Drawing.Size(140, 32); $bg.DialogResult = [System.Windows.Forms.DialogResult]::OK
    $bo = New-Object System.Windows.Forms.Button
    $bo.Text = "Usar mi computador (gratis)"; $bo.Location = New-Object System.Drawing.Point(16, 148); $bo.Size = New-Object System.Drawing.Size(200, 32); $bo.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
    $f.AcceptButton = $bg; $f.CancelButton = $bo
    $f.Controls.AddRange(@($l, $t, $bp, $bg, $bo))
    $r = $f.ShowDialog()
    $k = ($t.Text -replace "\s", "")
    $f.Dispose()
    if ($r -eq [System.Windows.Forms.DialogResult]::OK) {
      if ($k) { try { [System.Windows.Forms.Clipboard]::Clear() } catch {}; return $k }
      return ""   # tocó Guardar sin pegar nada
    }
    return $null   # eligió usar su computador
  } catch {
    # Sin ventana (por ejemplo, sesión remota): se pide en la terminal, sin mostrar la clave.
    $s = Read-Host "   Pega tu clave de AssemblyAI (o Enter para usar tu computador)" -AsSecureString
    $p = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
    if ($p) { return ($p -replace "\s", "") }
    return $null
  }
}
function Verificar-Clave-AssemblyAI($k) {
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}
  try { Invoke-RestMethod -Uri "https://api.assemblyai.com/v2/transcript?limit=1" -Headers @{ authorization = $k } -TimeoutSec 20 | Out-Null; return "ok" }
  catch {
    $c = 0; try { $c = [int]$_.Exception.Response.StatusCode } catch {}
    if ($c -eq 401 -or $c -eq 403) { return "invalida" }
    return "sin_red"
  }
}
# Devuelve la clave (ya comprobada) o $null si la persona prefiere transcribir en su computador.
function Pedir-Clave-AssemblyAI {
  Write-Host ""
  Write-Host "   Cómo conseguir tu clave de AssemblyAI (3 pasos):" -ForegroundColor White
  Write-Host "   1) Crea tu cuenta en assemblyai.com (te abro la página; si ya tienes cuenta, inicia sesión)."
  Write-Host "   2) En el menú entra a «API Keys» y toca copiar junto a tu clave."
  Write-Host "   3) Vuelve aquí: se abre una ventana con el botón «Pegar clave». La clave se escribe ahí, nunca en el chat."
  Write-Host "   AssemblyAI cobra por uso: mira su precio en su página antes de seguir."
  Write-Log "   AssemblyAI: se abrió la página de cuenta y la ventana de clave"
  try { Start-Process "https://www.assemblyai.com/dashboard/signup" } catch { Write-Host "   Abre a mano: https://www.assemblyai.com/dashboard/signup" }
  for ($i = 1; $i -le 3; $i++) {
    $k = Leer-Clave-Ventana
    if ($null -eq $k) { return $null }
    if (-not $k) { Aviso "No pegaste ninguna clave."; continue }
    $v = Verificar-Clave-AssemblyAI $k
    if ($v -eq "ok") { Ok "AssemblyAI aceptó tu clave"; return $k }
    if ($v -eq "sin_red") { Aviso "No pude comprobar la clave (¿internet?). La guardo tal cual; si falla, se cambia en creator-os.env."; return $k }
    Aviso "AssemblyAI no aceptó esa clave. Revisa que la copiaste completa (intento $i de 3)."
  }
  return $null
}

# Paso 5: cómo transcribir. $eleccion es lo que el cliente ya eligió en el chat (-Transcripcion): así no se le
# pregunta nada en la terminal. Sin elección y sin -SinPreguntar, se pregunta aquí (doble clic del instalador).
function Elegir-Transcripcion($envf, $eleccion) {
  $actual = $null
  if (Test-Path $envf) { $actual = (Get-Content $envf -Encoding UTF8 | Where-Object { $_ -match "^TRANSCRIBER=" } | Select-Object -First 1) -replace "^TRANSCRIBER=", "" }
  if ($Revisar) {
    if ($actual) { Ok "Transcripción: $actual (ya estaba en creator-os.env)" } else { Write-Host "   Sin elegir todavía (sin -Revisar se elige)." }
    return
  }
  if (-not $eleccion -and $preguntar) {
    Write-Host "   1) En tu computador (gratis; tarda más o menos lo que dura el video en este PC)"
    Write-Host "   2) AssemblyAI (de pago, mucho más rápido; envía solo el AUDIO a AssemblyAI)"
    $op = Read-Host "   Elige 1 o 2 [1]"
    $eleccion = if ($op -eq "2") { "assemblyai" } else { "whisper" }
  }
  if (-not $eleccion) {
    if ($actual) { Ok "Transcripción: $actual (ya estaba en creator-os.env)"; return }
    $eleccion = "whisper"
  }
  if ($eleccion -eq "assemblyai") {
    $plain = Pedir-Clave-AssemblyAI
    if ($plain) {
      Set-Content -Path $envf -Encoding UTF8 -Value @("TRANSCRIBER=assemblyai", "ASSEMBLYAI_API_KEY=$plain")
      Ok "Transcripción con AssemblyAI (la clave queda solo en este computador, en creator-os.env)"
      return
    }
    Set-Content -Path $envf -Encoding UTF8 -Value @("TRANSCRIBER=whisper", "WHISPER_MODEL=small")
    Ok "Sin clave de AssemblyAI: transcripción en tu computador (Whisper small). Puedes volver a correr el instalador para cambiarlo."
    return
  }
  Set-Content -Path $envf -Encoding UTF8 -Value @("TRANSCRIBER=whisper", "WHISPER_MODEL=small")
  Ok "Transcripción en tu computador (Whisper small)"
}

$inicio = Get-Date
Write-Host "Creator OS · instalador del taller de video" -ForegroundColor White
Write-Host "Carpeta del motor: $motor"
Write-Log "Inicio. Motor: $motor. Revisar=$Revisar SinPreguntar=$SinPreguntar"
if ($Revisar) { Write-Host "Modo revisar: no se crea ni se instala nada." -ForegroundColor White }

Paso "1/6 Git"
if (Get-Command git -ErrorAction SilentlyContinue) { Ok (& git --version); Fin-Paso "OK" } else {
  Falta "Git (sirve para recibir las actualizaciones de Creator OS)."
  if (-not $Revisar -and (Confirmar-Instalar "Git")) {
    if (Instalar-Con-Winget "Git.Git" "Git") {
      if (Get-Command git -ErrorAction SilentlyContinue) { $script:pendientes--; Ok (& git --version); Fin-Paso "INSTALADO" }
      else { Aviso "Git se instaló, pero esta ventana aún no lo ve. Sigue: al terminar, cierra y vuelve a abrir el instalador."; Fin-Paso "FALTA" }
    } else { Fin-Paso "FALTA" }
  } else { Fin-Paso "FALTA" }
}

Paso "2/6 Python"
$py = Buscar-Python
if ($py) { Ok $py.Texto; Fin-Paso "OK" } else {
  Falta "Python 3.10 o más nuevo."
  if (-not $Revisar -and (Confirmar-Instalar "Python 3.12")) {
    if (Instalar-Con-Winget "Python.Python.3.12" "Python 3.12") { $py = Buscar-Python }
    if ($py) { $script:pendientes--; Ok $py.Texto; Fin-Paso "INSTALADO" }
    else {
      Write-Host "   Python no quedó listo. Si se instaló, cierra esta ventana y vuelve a abrir el instalador."
      Write-Host "   Si no, instálalo a mano desde python.org marcando 'Add python.exe to PATH'."
      Fin-Paso "FALTA"; Salir 1
    }
  } else {
    Fin-Paso "FALTA"
    if (-not $Revisar) { Salir 1 }
  }
}

Paso "3/6 ffmpeg"
$ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
$fp = Get-Command ffprobe -ErrorAction SilentlyContinue
if ($ff -and $fp) { Ok (& ffmpeg -version | Select-Object -First 1); Fin-Paso "OK" } else {
  Falta "ffmpeg y ffprobe (los usa el editor de video)."
  if (-not $Revisar -and (Confirmar-Instalar "ffmpeg")) {
    if (Instalar-Con-Winget "Gyan.FFmpeg" "ffmpeg") {
      if ((Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
        $script:pendientes--; Ok (& ffmpeg -version | Select-Object -First 1); Fin-Paso "INSTALADO"
      } else {
        Aviso "ffmpeg se instaló, pero esta ventana aún no lo ve. Al terminar, cierra y vuelve a abrir el instalador para comprobarlo."
        Fin-Paso "FALTA"
      }
    } else { Write-Host "   Puedes seguir, pero el editor no funcionará hasta instalarlo."; Fin-Paso "FALTA" }
  } else {
    Write-Host "   Puedes seguir, pero el editor no funcionará hasta instalarlo."
    Fin-Paso "FALTA"
  }
}

Paso "4/6 Entorno y librerías (la primera vez tarda 4 a 8 minutos)"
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
  if (-not (Test-Path $vpy)) { & $py.Exe @($py.Args) -m venv .venv; Ok "Entorno .venv creado" } else { Ok "Entorno .venv ya existe" }
  & $vpy -m pip install --upgrade pip --quiet
  & $vpy -m pip install -r requirements.txt --quiet
  if ($LASTEXITCODE -ne 0) { Falta "No se pudieron instalar las librerías. Revisa tu internet y vuelve a correr."; Fin-Paso "FALTA"; Salir 1 }
  Ok "Librerías instaladas"; Fin-Paso "OK"
}

Paso "5/6 Cómo transcribir tus videos"
$envf = Join-Path $motor "creator-os.env"
Elegir-Transcripcion $envf $Transcripcion
Fin-Paso "OK"

# Con Whisper en el computador, el modelo (unos 500 MB) se baja una vez aquí y no en el primer video.
Paso "6/6 Modelo de transcripción y revisión final"
$modo = $null; $modelo = "small"
if (Test-Path $envf) {
  $modo = (Get-Content $envf -Encoding UTF8 | Where-Object { $_ -match "^TRANSCRIBER=" } | Select-Object -First 1) -replace "^TRANSCRIBER=", ""
  $m = (Get-Content $envf -Encoding UTF8 | Where-Object { $_ -match "^WHISPER_MODEL=" } | Select-Object -First 1) -replace "^WHISPER_MODEL=", ""
  if ($m -match "^[A-Za-z0-9._-]+$") { $modelo = $m }
}
if ($modo -eq "assemblyai") {
  Ok "Transcripción con AssemblyAI: no hace falta descargar el modelo"
} elseif (-not (Test-Path $vpy)) {
  Aviso "Sin entorno .venv no se puede preparar el modelo."
} else {
  $hf = if ($env:HF_HOME) { Join-Path $env:HF_HOME "hub" } else { Join-Path $env:USERPROFILE ".cache\huggingface\hub" }
  $yaEsta = Test-Path (Join-Path $hf "models--Systran--faster-whisper-$modelo")
  if ($yaEsta) { Ok "Modelo de transcripción '$modelo' ya descargado" }
  elseif ($Revisar) { Aviso "El modelo '$modelo' (unos 500 MB) todavía no está descargado; sin -Revisar se descarga." }
  else {
    Write-Host "   Descargando el modelo '$modelo' (unos 500 MB, solo esta vez)..."
    try { & $vpy -c "from faster_whisper.utils import download_model; download_model('$modelo')"; $cm = $LASTEXITCODE } catch { $cm = 1 }
    if ($cm -eq 0) { Ok "Modelo de transcripción '$modelo' descargado" }
    else { Aviso "No se pudo descargar ahora (¿internet?). No es grave: se descargará la primera vez que transcribas, y esa vez tardará más." }
  }
}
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
