---
description: Conecta tus redes (Instagram, Facebook, TikTok, YouTube) ahora mismo, en el navegador de la app de Claude, sin esperar la ronda.
argument-hint: [instagram|facebook|tiktok|youtube]
---

# /conectar · Creator OS

Carpeta del cliente: la actual. Lee `creator-os.local.json` (`url`, `cid`, `carpeta`). Si no existe, para: primero hay que correr `/creator-os:instalar`.
El cliente no es técnico: habla corto, sin rutas ni nombres de archivos de configuración. **Nunca escribas usuario, contraseña ni códigos de verificación: el cliente inicia sesión él mismo.**

1. **Qué redes.** Lee `clientes/{cid}.redes` (con su `version`). Si `$ARGUMENTS` nombra redes, usa esas. Si no, toma las que están en `conectando` con `fuente: "navegador"` (las que el cliente tocó en la plataforma). Si no hay ninguna, pregunta UNA vez, con opciones de selección múltiple: Instagram, Facebook, TikTok, YouTube. Salta las que ya están `conectada` **con números** (`metricasAt` lleno) y las que tienen `fuente: "api"` (esas van por la API oficial de Meta; díselo en una línea). Si una está `conectada` pero **sin números** (`metricasAt` vacío, la tarjeta dice «Leyendo tus números…»), no la reconectes: ábrela, comprueba que la sesión sigue abierta y haz solo la primera lectura (paso 4).
2. **Navegador.** Carga con una sola búsqueda de ToolSearch las herramientas del **navegador integrado de la app de Claude** (`mcp__Claude_Browser__*`) y pide `tabs_context`. Si no responde, usa la **extensión de Claude** en Chrome o Brave (`mcp__claude-in-chrome__*`, `tabs_context_mcp`). Si ninguno responde, dile: «Abre el panel del navegador de la app de Claude (o la extensión de Claude en Chrome o Brave) y vuelve a escribir /creator-os:conectar». Para, sin tocar las redes.
3. **Una red a la vez:**
   - Dile: «Voy a abrir <Red> en el navegador de Claude para que entres a tu cuenta.» Abre la página (Instagram: `instagram.com`; Facebook: `business.facebook.com`; TikTok: `tiktok.com/tiktokstudio`; YouTube: `studio.youtube.com`).
   - Si pide iniciar sesión, dile: «Entra a tu cuenta de <Red> en la ventana del navegador (tú escribes tu usuario y contraseña). Avísame aquí cuando estés dentro.» Espera su respuesta. No escribas nada en esa página.
   - Ya dentro, lee el nombre de la cuenta (@usuario, canal o página) y pregunta: «¿<@cuenta> es tu cuenta de <Red>?». Con sí, escribe en `clientes/{cid}.redes.<red>` `{estado: "conectada", cuenta, fuente: "navegador", at, confirmada: true}` con `if_version` (relee la `version` si cambió). Con no, dile que cierre esa sesión y entre con la suya, y repite; si no puede, deja la red como estaba.
   - Si aparece un captcha o una verificación, el cliente la resuelve él mismo; tú esperas. Si no se puede, deja la red como estaba y sigue con la próxima.
4. **Primera lectura de números, ahora mismo (tú, no un subagente):** con la sesión ya abierta, lee los números de cada red conectada en esta misma sesión siguiendo `plugin/agents/analizador.md` (secciones «Navegador», «Cómo mides» y «Qué entregas»). Antes escribe `clientes/{cid}.redes.<red>.metricasIntentoAt` (ms) y, al terminar, `vivo/metricas.<red>` y `metricasAt` en un solo `batch` con `if_version`. Tope: 3 minutos por red. Si no alcanzas o algo falla, dilo en una línea: la ronda lo intentará en la próxima.
5. **Aviso en la plataforma:** agrega una línea en `clientes/{cid}/vivo/actividad` por cada red conectada: «Conecté tu <Red> como <@cuenta> y ya leí tus números» (o, si la lectura no alcanzó, «…; tus números llegan en la próxima ronda») (lee el documento justo antes y conserva todas las líneas que ya había, como en la ronda).
6. **Cierre (corto):** qué redes quedaron conectadas, que sus números ya están en Mis redes (o llegan en la próxima ronda si la lectura no alcanzó), y que la sesión queda abierta en ese navegador: no la cierre, porque la oficina la usa para leer sus números. Si alguna no se pudo, dile cuál y qué hace falta.
