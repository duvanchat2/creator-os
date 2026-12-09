---
description: Cambia cada cuánto corre la ronda de la oficina (la revisión automática) y explica cuánto gasta; también sirve para pausarla.
argument-hint: [minutos]
---

# /frecuencia · Creator OS

Carpeta del cliente: la actual. Lee `creator-os.local.json` (`url`, `cid`, `carpeta`). Si no existe, para: primero hay que correr `/creator-os:instalar`.
El cliente no es técnico: habla corto, sin rutas ni nombres de archivos de configuración.

1. **Explica** en pocas líneas: la ronda es la revisión automática de la oficina; cada vez mira si pediste algo que necesita tu computador (editar un video, publicar, traer métricas), trabaja en eso y lo deja en tu Bandeja. Las ideas y los guiones no la esperan: el Director los escribe al momento en tu plataforma. **Mientras más seguido revisa, más rápido llegan videos, publicaciones y métricas, pero gasta más de tu uso de Claude** (cada ronda gasta algo, aunque no hayas pedido nada). Lo recomendado es cada 30 minutos; el mínimo, 10.
2. **Pregunta una sola cosa**, con opciones: «Cada 10 minutos», «Cada 20 minutos», «Cada 30 minutos (recomendado)», «Cada hora» y «Pausar la ronda»; acepta otro número (mínimo 10). Si `$ARGUMENTS` trae los minutos, no preguntes: úsalos (si son menos de 10, explica el mínimo).
3. **Cámbialo tú**: actualiza la tarea programada de la ronda de este cliente con `mcp__scheduled-tasks__update_scheduled_task` (nuevo intervalo; no cambies su texto ni su carpeta). Si la tarea no existe, créala como en `/creator-os:instalar`, paso 10. Con «Pausar», desactívala (no la borres).
4. **Guárdalo** en `clientes/{cid}.ronda = {intervalo_min, activa, cambiada}` (con `if_version`) y en `creator-os.local.json` (`ronda_min`). La plataforma lo usa para decir si la oficina está activa o si falta una ronda.
5. **Confirma en una línea:** «Listo: tu oficina revisará cada N minutos» (o «Pausé tu ronda: tu oficina solo trabajará cuando corras `/creator-os:ronda`»).

Nunca cambies permisos ni el texto de la tarea desde aquí.
