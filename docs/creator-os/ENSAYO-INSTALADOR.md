# Ensayo del instalador del motor (Windows y Mac)

Qué se prueba: `instalador/instalar.ps1` y `instalador/Instalar Creator OS.command` instalan solos lo que falte (Git, Python 3.12, ffmpeg) y descargan el modelo de Whisper.
Cuándo: antes de mezclar el PR del instalador y antes de entregarlo a clientes reales. Hasta ahora solo se probó en modo `-Revisar`/`--revisar`, nunca con una instalación real desde cero.
Dónde: PC o Mac **limpio** (usuario nuevo o máquina virtual). Anotar minutos por paso y el mensaje exacto de cualquier fallo.

## Windows
| Caso | Cómo prepararlo | Debe pasar | Anotar |
|---|---|---|---|
| W1. Sin nada | PC limpio, sin Git, Python ni ffmpeg | El instalador pide un «sí», instala los tres con winget y sigue **sin pedir reabrir la ventana**; termina en «Listo» | Minutos por paso; avisos de administrador |
| W2. Sin Python | Solo Git y ffmpeg | Instala Python 3.12, lo encuentra, crea `.venv` e instala las librerías | ¿Lo encontró de inmediato o pidió reabrir? |
| W3. Sin ffmpeg | Solo Git y Python | Instala ffmpeg, lo ve en la misma ventana y sigue | ¿`ffmpeg` y `ffprobe` responden? |
| W4. Sin Git | Solo Python y ffmpeg | Instala Git; si la ventana no lo ve, avisa y sigue sin fallar | Mensaje exacto |
| W5. Sin winget | Windows sin «Instalador de aplicación» | Mensaje claro sobre cómo instalarlo; no se cuelga | Mensaje exacto |
| W6. Sin internet | Cortar la red tras instalar las librerías | La descarga del modelo falla con **aviso** (no error) y el instalador termina | ¿Sigue pudiendo transcribir al volver la red? |
| W7. Con `-SinPreguntar` | Repetir W1 con la opción | No pregunta nada, instala todo y deja Whisper en el PC | ¿Escribió `creator-os.env` con Whisper? |
| W8. Con `-Revisar` | Repetir en un PC sin herramientas | **No instala ni descarga nada**; marca lo que falta y sale con pendientes | ¿Quedó algo instalado? (debe ser NO) |
| W9. Segunda vez | Correr el instalador de nuevo tras W1 | Todo «OK», sin reinstalar ni volver a descargar el modelo; tarda segundos | Minutos |

## Mac
| Caso | Cómo prepararlo | Debe pasar | Anotar |
|---|---|---|---|
| M1. Sin Homebrew | Mac sin `brew` | Pregunta, instala Homebrew (pide la contraseña **en esa ventana**), luego Python y ffmpeg | ¿`brew` quedó disponible sin reabrir? (Apple Silicon e Intel) |
| M2. Con Homebrew, sin Python/ffmpeg | Mac con brew | Instala Python 3.12 y ffmpeg con brew | Minutos |
| M3. Sin herramientas de Apple (Git) | Mac sin las Command Line Tools | Abre la ventana de Apple y avisa que hay que aceptarla y volver a abrir | ¿El mensaje se entiende? |
| M4. Doble clic | Abrir el `.command` con doble clic | Permite ejecutarlo (puede pedir permiso de macOS la primera vez) | Pasos que tuvo que hacer el cliente |
| M5. `--sin-preguntar` y `--revisar` | Repetir con cada opción | Igual que W7 y W8 | ¿Quedó algo instalado con `--revisar`? (debe ser NO) |
| M6. Linux (si aplica) | Ubuntu limpio | **No instala nada solo**; dice el comando `apt` de cada cosa que falte | Comandos que mostró |

## Whisper (Windows y Mac)
- [ ] Con «En tu computador»: el modelo `small` se descarga una sola vez al final (unos 500 MB) y existe en `~/.cache/huggingface/hub/models--Systran--faster-whisper-small`.
- [ ] El **primer video** transcribe **sin** una descarga larga al empezar (comparar con el tiempo de un equipo sin la precarga).
- [ ] Con AssemblyAI: **no** descarga el modelo y la clave **no** aparece en el chat ni en `instalar.log`.
- [ ] Revisar `instalar.log` después: sin claves; con los tiempos de cada paso.

## AssemblyAI (Windows y Mac)
- [ ] Al elegir la opción 2, el instalador muestra los **3 pasos** (crear cuenta, copiar la clave en «API Keys», pegarla) y **abre** assemblyai.com/dashboard/signup en el navegador.
- [ ] **Windows:** aparece una ventana con el botón **«Pegar clave»** (la clave se ve oculta). **Mac:** aparece una ventana para pegarla con Cmd+V (oculta).
- [ ] Clave **buena**: «AssemblyAI aceptó tu clave»; queda `TRANSCRIBER=assemblyai` en `creator-os.env` (solo en el PC).
- [ ] Clave **mala** (ej.: copiada a medias): avisa y pide otra; tras 3 intentos pasa a Whisper en el PC sin colgarse.
- [ ] **«Usar mi computador (gratis)»** (o cerrar la ventana): sigue con Whisper, sin error.
- [ ] **Sin internet:** avisa que no pudo comprobar la clave y la guarda igual.
- [ ] En Windows, después de pegar, el portapapeles queda **vacío** (se borra la clave).
- [ ] La clave **no** aparece en el chat, en `instalar.log` ni en la lista de procesos.

## Permisos del sistema (no se pueden saltar)
Anotar cada vez que Windows o el Mac pidió permiso de administrador o contraseña, en qué paso y si el cliente supo qué hacer. Si algún aviso se repite o confunde, convertirlo en un mensaje más claro del instalador.

## Criterio de éxito
- En cada caso el instalador termina en «Listo» (o avisa con un mensaje claro lo que falta) sin colgarse.
- `-Revisar` / `--revisar` no deja nada instalado ni descargado.
- Una segunda corrida no reinstala nada y tarda segundos.
- Ninguna clave aparece en el chat ni en `instalar.log`.
- Cada permiso de administrador o contraseña que pidió el sistema quedó anotado.

## Resultado (llenar)
- Fecha / persona / equipo:
- Casos con ❌ (y mensaje exacto):
- Decisión: mezclar el PR / falta corregir:
