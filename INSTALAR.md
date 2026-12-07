# Instalar Creator OS (de cero, con Claude Code)

Esta guía es para **Claude Code**: el cliente solo pega el mensaje de abajo y Claude hace el resto.
Tiempo: 20–30 minutos (la mayor parte es esperar descargas).

## Lo único que hace el cliente antes
1. Instalar la **app de Claude** (claude.ai/download) y entrar con su cuenta (plan Pro o Max).
2. Abrir la pestaña **Code** y elegir como carpeta `Documentos`.
3. Pegar este mensaje (cambiando el link y el nombre):

```
Instala Creator OS siguiendo INSTALAR.md de https://github.com/duvanchat2/creator-os
Mi nombre de marca es <NOMBRE>. Mi MD está en <ruta del MD.md, o "pídemelo">.
```

---

## Pasos para Claude Code
Habla con el cliente en español, corto y sin tecnicismos. Antes de instalar cualquier programa, dile qué es y pide su «sí».
No pidas ni muestres claves en el chat. Mide el tiempo de cada paso.

1. **Programas base.** Comprueba `git`, Python 3.10+ y `ffmpeg`.
   - Windows: lo que falte, instálalo con `winget` (`Git.Git`, `Python.Python.3.12`, `Gyan.FFmpeg`) y abre una terminal nueva.
   - Mac: con `brew` (`git python ffmpeg`); si no hay brew, pide permiso para instalarlo.
2. **Descargar.** `git clone https://github.com/duvanchat2/creator-os` en `Documentos/CreatorOS` (si ya existe, `git pull`).
3. **Motor.** Ejecuta el instalador:
   - Windows: `powershell -ExecutionPolicy Bypass -File instalador/instalar.ps1`
   - Mac: `bash "instalador/Instalar Creator OS.command"`

   El instalador revisa Git, Python y ffmpeg y **instala solo lo que falte** (winget en Windows; Homebrew en Mac), crea el
   entorno, instala Whisper y descarga su modelo (unos 500 MB, una sola vez). Con el «sí» del cliente del paso 1 puedes añadir
   `-SinPreguntar` (Windows) o `--sin-preguntar` (Mac) para que no vuelva a preguntar. Windows o el Mac pueden pedir un permiso
   de administrador o la contraseña del Mac: lo aprueba el cliente, tú no.

   Cuando pregunte cómo transcribir, explica las dos opciones y usa la elección del cliente
   (1 = gratis en su PC; 2 = AssemblyAI). Con la 2, el instalador **le explica en 3 pasos cómo crear su cuenta y su clave**,
   le abre la página de AssemblyAI (assemblyai.com) y una **ventana con el botón «Pegar clave»** (en Mac, una ventana para
   pegarla con Cmd+V); comprueba la clave y la guarda solo en su PC. **La clave nunca se pide ni se muestra en el chat.**
   Antes de lanzar el instalador avísale: «Se va a abrir una ventana y una página de AssemblyAI; ahí pegas tu clave.
   Si prefieres no usarla, toca “Usar mi computador (gratis)”». Si el instalador queda esperando en una pestaña de
   terminal, dile al cliente dónde mirar; no lo dejes parado sin avisar. AssemblyAI cobra por uso: no prometas que es gratis.
4. **Plugin.** `claude plugin marketplace add <ruta de Documentos/CreatorOS>` y `claude plugin install creator-os@kennyco`.
   Comprueba con `claude plugin details creator-os` que aparecen `instalar`, `ronda` y `actualizar`.
5. **Carpeta del cliente.** Crea `Documentos/CreatorOS/clientes/<marca>/` con su `MD.md`
   (si no lo tiene, usa `docs/creator-os/plantillas/MD-cliente/` y llénalo con él; sin MD no se sigue).
6. **Instalar (en esta MISMA sesión).** Los comandos `/creator-os:...` recién instalados no se cargan hasta una sesión nueva,
   así que **no le pidas al cliente abrir otra**: lee `plugin/commands/instalar.md` y sigue sus pasos tú mismo, usando como
   carpeta del cliente `Documentos/CreatorOS/clientes/<marca>`. Donde ese archivo diga `/creator-os:respaldo` o `/ronda`,
   lee y sigue `plugin/commands/respaldo.md` o `plugin/skills/ronda-oficina/SKILL.md`.
   Al final: permisos de la plataforma («Dar permiso»), instalarla como app (Compartir → **Install as app**, lo toca el cliente)
   y respaldos en Drive/OneDrive.
7. **Ronda automática.** Crea la tarea programada cada 30 minutos con **la carpeta del cliente** como carpeta de trabajo
   y sesión nueva en cada ejecución. Ábrela, pulsa **«Run now»** y que el cliente apruebe **cada** permiso con
   **«Permitir siempre»** dentro de esa ejecución (los aprobados en otro chat no le sirven). Pide `ArtifactData`,
   `Artifact`, `Bash` y leer/escribir archivos. Espera la siguiente ronda y confirma en la lista de ejecuciones que
   terminó sola («succeeded», en menos de 2 min) y que `vivo/resumen.at` es de este minuto. Si queda en
   «needs_input», falta un permiso: ábrela, apruébalo con «Permitir siempre» y repite.
8. **Prueba.** El cliente pide 3 ideas al Banco de ideas desde la plataforma; confirma que llegan.
9. **Cierre.** Dale al cliente el link de su plataforma, qué hacer si la oficina aparece apagada (abrir la app de Claude)
   y el resumen de tiempos. Dile también: **«Si tienes una duda o algo falla, abre Claude Code en la carpeta
   `Documentos/CreatorOS` y cuéntamelo: ahí tienes a tu soporte»** (ese Claude lee `CLAUDE.md` y `SOPORTE.md`). La fila para `CLIENTES.md` se la das al equipo de KENNY&CO, no al repo del cliente.

## Si algo falla
Di el error exacto, qué intentaste y qué necesitas del cliente. No sigas al paso siguiente con uno en ❌.
