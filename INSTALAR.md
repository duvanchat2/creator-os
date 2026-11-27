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

   Cuando pregunte cómo transcribir, explica las dos opciones y usa la elección del cliente
   (1 = gratis en su PC; 2 = AssemblyAI: la clave la escribe él en la ventana, nunca en el chat).
4. **Plugin.** `claude plugin marketplace add <ruta de Documentos/CreatorOS>` y `claude plugin install creator-os@kennyco`.
   Comprueba con `claude plugin details creator-os` que aparecen `instalar`, `ronda` y `actualizar`.
5. **Carpeta del cliente.** Crea `Documentos/CreatorOS/clientes/<marca>/` con su `MD.md`
   (si no lo tiene, usa `docs/creator-os/plantillas/MD-cliente/` y llénalo con él; sin MD no se sigue).
6. **Instalar.** Corre `/creator-os:instalar Documentos/CreatorOS/clientes/<marca>` y sigue sus pasos:
   plataforma, permisos («Dar permiso»), instalarla como app (Compartir → Install as app) y respaldos en Drive/OneDrive.
7. **Ronda automática.** Crea la tarea programada cada 5 minutos con **la carpeta del cliente** como carpeta de trabajo
   y sesión nueva en cada ejecución. Lánzala una vez y que el cliente apruebe cada permiso con **«Permitir siempre»**
   dentro de esa ejecución. Espera la siguiente ronda y confirma que terminó sola.
8. **Prueba.** El cliente pide 3 ideas al Banco de ideas desde la plataforma; confirma que llegan.
9. **Cierre.** Dale al cliente el link de su plataforma, qué hacer si la oficina aparece apagada (abrir la app de Claude)
   y el resumen de tiempos. La fila para `CLIENTES.md` se la das al equipo de KENNY&CO, no al repo del cliente.

## Si algo falla
Di el error exacto, qué intentaste y qué necesitas del cliente. No sigas al paso siguiente con uno en ❌.
