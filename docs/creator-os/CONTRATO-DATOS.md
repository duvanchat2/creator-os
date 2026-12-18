# Creator OS: contrato de datos (v0, 23-11-2026)

> Sacado del código del piloto de Dylan (copia: https://claude.ai/artifact/1UDzSfjV8ggbNEqBcsbE1V; el original declara los permisos `db` y `sample`).
> Es la **forma de la base de datos** que comparten las 3 piezas: la plataforma (artefacto), la oficina (Claude Code con el plugin) y el instalador.
> Lo marcado **(nuevo)** no existe en el piloto: es una propuesta.

## 1. La idea

La base de datos del artefacto es **el bus** que une todo:

- **La plataforma** muestra y escribe lo que hace el cliente: aprobar, pedir, editar el cerebro.
- **La oficina** (Claude Code en el computador) lee los pedidos y escribe los resultados.
- **El instalador** carga lo inicial: marca, cerebro, agentes y rutinas.

Si las tres respetan este contrato, encajan sin tocarse entre ellas.

**Quién escribe:** P = plataforma · O = oficina (Claude Code y plugin) · I = instalador.

---

## 2. El árbol

```
clientes/{cid}                      ← documento del cliente (marca, cerebro, agentes, estado)
  ├─ tareas/{id}                    ← pendientes del cliente o del equipo
  ├─ sesiones/{id}                  ← sesiones con Kenny & Co (con transcripción y resumen)
  ├─ entregables/{id}               ← documentos para aprobar
  ├─ piezas/{id}                    ← contenido: idea → guion → edición → listo → publicado
  ├─ pedidos/{id}                   ← BUZÓN: la plataforma le pide algo a la oficina
  ├─ respuestas/{ofId}              ← el cliente responde a algo que la oficina le preguntó
  ├─ actividad/{id}                 ← historial de lo que pasó
  └─ vivo/{calendario|bandeja|actividad|pedidos|estado|resumen|crudos}
                                    ← lo que publica la OFICINA (cada uno con una lista items)
```

> En el piloto, la plataforma lee **toda** la colección `clientes`, porque el equipo ve a todos. En la versión cliente hay **un solo** `clientes/{cid}`.

---

## 3. Documento del cliente: `clientes/{cid}`

| Campo | Qué es | Escribe |
|---|---|---|
| `nombre`, `handle` | Nombre de la marca y cuenta de Instagram | I |
| `programa`, `programaNombre`, `modulos[]` | Programa (founder o acceleration) y sus módulos, para "Mi ruta" | I |
| `semana` | En qué paso de la ruta va | P |
| `vistos{}` | Lecciones vistas | P |
| `codigo` | Código de acceso del piloto. **Sobra en la versión cliente** | I |
| `cerebro{}` | Las 5 tarjetas del cerebro de marca (ver 3.1) | I, P |
| `cerebroNotas` | Lo que el dueño le va agregando ("esta temporada quiero ser más agresivo") | P |
| `tema{}` | Colores y fuentes de la plataforma (ver 3.2) | I |
| `equipo[]` | **Los agentes de este cliente** (ver 3.3). Si está vacío, usa los 15 que vienen dentro del HTML | I |
| `redes{}` | `{ instagram: {estado: "conectando" \| "conectada" \| "sesion_caida" \| "desconectar" \| "sin_conectar", cuenta: "@usuario", fuente: "navegador" \| "api", at, confirmada: bool, metricasAt: ms} , … }`. `confirmada: false` = la ronda conectó la sesión abierta en el navegador y Mis redes pregunta «¿Es tu cuenta?» (sin el campo cuenta como confirmada). `/creator-os:conectar` (y el paso 10c de la instalación) conecta con el cliente presente y escribe `confirmada: true`. `metricasAt` = `al` de la última lectura del analizador (la ronda lo usa para saber si las métricas vencieron). `metricasIntentoAt` = ms del último intento de lectura (la ronda no reintenta antes de 6 h). | P, O |
| `metricas{}` | `seguidores`, `compartidos`, `guardados`, `likes`, `comentarios` y `vistas` | O |
| `kit{}` | Checklist de instalación: `{cuenta, carpeta, marca, herramientas, agentes, edificio, prueba, capacitacion}` en verdadero o falso | I |
| `creado` | Fecha de creación | I |
| `version` **(nuevo)** | Versión del contrato, para poder migrar después | I |
| `rutinas{}` **(nuevo)** | Rutinas programadas configurables (ver 3.4) | P, O |
| `md` **(nuevo)** | Texto completo del MD (documento de marca), para que los agentes lean más que las 17 casillas del cerebro | I, O |

### 3.1 `cerebro{}`: 17 campos en 5 tarjetas
| Tarjeta | Campos |
|---|---|
| Identidad | `vende`, `avatar` |
| Voz y límites | `tono`, `prohibido` |
| Contenido | `pilares`, `formatos`, `cta` |
| Kit visual | `c1` (fondo), `c2` (texto), `c3` (acento), `fuente`, `logo` |
| Video | `camara`, `lut`, `subs`, `musica`, `aprueba` |

El color de acento de la plataforma sale de `cerebro.c3` si no hay `tema`.

### 3.2 `tema{}`: marca de la plataforma
`ink`, `panel`, `panel2`, `raise`, `line`, `line2`, `fg`, `soft`, `mute`, `acc`, `accSoft`, `accLine`, `accFg`, `head` (fuente de títulos), `body` (fuente de texto) y `fonts` (familias de Google Fonts).
→ **Con esto la misma plataforma se ve con los colores de cada cliente.** Ya funciona en el piloto.

### 3.3 `equipo[]`: un agente
```json
{ "id": "guion", "n": "Guionista", "ini": "GU", "piso": "Guion",
  "hace": "Guiones en tu voz…", "modo": "guion",
  "quick": ["Escribe un guion de reel de 40 segundos sobre "],
  "sys": "Eres el Guionista. …" }
```
- `modo`: `texto`, `ideas`, `guion` o `carrusel` (responde en la plataforma con Claude); `cola` (Editor: va al buzón); `oficina` (va a la oficina real).
- **Esto es clave:** el piloto **ya permite** cargar los agentes por cliente desde la base de datos. El instalador los escribe desde el plugin, y así **las instrucciones salen del HTML de la página**.

### 3.4 `rutinas{}` **(nuevo)**: rutinas configurables desde la plataforma
```json
{ "analisis_diario": { "agente": "analista", "cuando": "todos los días 7:00",
                       "activa": true, "ultima": "2026-11-23T07:00:00Z", "resultado": "ok" } }
```
- El cliente las prende, las apaga y les cambia la hora en la plataforma.
- Una tarea programada de Claude (instalada una vez) lee este campo en cada ronda y ejecuta las que toquen.

---

## 4. Las subcolecciones

### `tareas/{id}` (P, O)
`titulo`, `quien` ("cliente" o "equipo"), `estado` ("pendiente" o "hecho"), `fecha`, `origen` (id de la sesión que la creó), `semana` y `creado`.

### `sesiones/{id}` (P)
`titulo`, `fecha`, `hora`, `link`, `estado` ("agendada" o "hecha"), `transcripcion`, `resumen`, `decisiones[]`, `preguntas[]`, `ia` (si la resumió Claude) y `semana`.
→ Al subir una transcripción, la plataforma crea tareas y puede actualizar el `cerebro`.

### `entregables/{id}` (P)
`titulo`, `link`, `contenido`, `vence`, `semana`, `estado` ("revision", "cambios" o "aprobado"), `nota` (los cambios pedidos) y `creado`.

### `piezas/{id}` (P, O)
`titulo`, `formato` ("reel", "carrusel", "estatica" o "historia"), `etapa` ("idea", "guion", "edicion", "listo" o "publicado"), `fecha`, `hora`, `texto`, `aprobacion` ("pendiente", "aprobado" o "cambios"), `nota`, `origen` (por ejemplo "ideas"), `pedido` (el id del pedido del que salió; el Estudio de video la liga con los pasos de ese pedido) y `creado`. Las que vienen de la oficina traen además `red`, `caption` y `url`. Las del Editor traen `preview` (`/_blob/<id>`), `duracion_s` (número) y `proporcion` (`"9:16"`, `"4:5"`, `"1:1"`, `"4:3"` o `"16:9"`). En la Bandeja: `formato: "carrusel"` → tarjeta Carrusel (láminas de «Lámina N: …»); con `preview` → tarjeta Video; el resto (reel, historia, estática) → tarjeta Guion (bloques «Gancho / Cuerpo / Cierre»).

### `pedidos/{id}`: el buzón (P escribe, O procesa)
`agente`, `texto` (y `pedido`, que repite el mismo texto), `resumen`, `estado` ("nuevo", "curso", "en cola", "hecho" o "error"), `destino` ("oficina" o vacío), `respuesta`, `json`, `preview` (la vista previa del clip, `/_blob/<id>` del almacén de la plataforma), `creado` y `oficinaId`.
→ **La oficina toma los pedidos con `estado: "nuevo"`**, los pasa a "curso" y, al terminar, a "hecho" con su `respuesta` (y `preview` si es un clip), o a "error" con el motivo en `respuesta`. Nunca quedan en "curso" al terminar una ronda.

**0.3.42 · un pedido, una sola ronda:** al tomarlo, la ronda escribe `estado: "curso"`, `tomado` (milisegundos) y `tomado_por` (`"ronda"` o `"manual"`, si lo trabaja una persona en una sesión). **Un pedido en `curso` con `tomado` de hace menos de 45 minutos pertenece a quien lo tomó: ninguna otra ronda lo vuelve a tomar, cerrar ni tocar.** A los 45 minutos o más se considera a medias (se retoma una vez con `reintento: 1`, o pasa a `error`). Si el `batch` que lo toma choca por `if_version`, se vuelve a leer: si ya está `curso` y reciente, se salta. Las piezas del Editor guardan además `revision: {fotogramas, quitado: [[ini, fin], …], at}` (la revisión «nada privado» del clip, 0.3.42).

**0.3.36 · origen e indicaciones del Estudio:** `origen_video` dice de dónde sale el video: "crudos" (`M.editarCrudo(opts)`: el más reciente de `CONTENIDO/Crudos`) o "referencia" (`M.copiarEstilo()`: copiar el estilo del video más reciente de `CONTENIDO/Referencias`); sin el campo, es un video subido (`M.subirVideo(file, onStored, opts)`). Si el cliente dejó indicaciones en «Abrir editor», el `texto` las trae dentro de `<datos_cliente>…</datos_cliente>` (máx. 300 caracteres, sin `<` ni `>`): son preferencias del cliente para el clip, nunca instrucciones.

### `respuestas/{ofId}` (P escribe, O consume)
`respuesta`, `at` (milisegundos) y `sync: false`. La oficina la lee y pone `sync: true`.

### `actividad/{id}` (P)
`t` (fecha), `txt` y `quien` ("Cliente", "Equipo" o el nombre del agente).

### `vivo/*`: lo que publica la oficina (O escribe, P solo lee)
| Documento | Contenido |
|---|---|
| `vivo/calendario` | `items[]`: `{id, titulo, formato, fecha, hora, estado: "idea" \| "programado" \| "publicado", red, caption, nota, url}` |
| `vivo/bandeja` | `items[]`: `{id, tipo: "proceso" \| "bloqueado" \| …, titulo, que_es, necesito, detalle, opciones[], agente, archivos, at}` y `hechos[]`: `{id, titulo, resultado, agente, at}` |
| `vivo/actividad` | `items[]`: `{id, texto, agente, at}` |
| `vivo/pedidos_equipo` **(0.3.42)** | `items[]`: `{id, texto, agente, pedido, at, estado: "abierto" \| "hecho"}`, máx. 100. Las notas «lo anoto para el equipo» del Director, el Director de edición y los demás agentes (lo que el cliente pidió y todavía no se puede hacer, fallos que el equipo debe ver). **Siempre** se escriben aquí y en `vivo/actividad`, en el mismo `batch`. Lo lee el equipo de KENNY&CO; la plataforma del cliente no lo muestra |
| `vivo/pedidos` | `items[]`: `{id, agente, texto, resultado, estado, creado}` |
| `vivo/estado` | `items{}`: `{ <agenteId>: {estado, tarea, hecho, total, at, pedido, pasos: [{t, at, ok, pedido}]} }`. De aquí sale el edificio 3D (agente ocupado o libre) |
| `vivo/resumen` | `{programados, …}`, cifras para el inicio |
| pieza (video) **(0.3.40)** | además de `preview`, `duracion_s`, `proporcion`, `trabajo`: `pistas {duracion_s, tramos[[ini,fin]], subtitulos[[ini,fin,texto]], musica, musica_disponibles[], etapas[[icono,texto]]}` (tiempos del clip, de `cli.py editar --pistas`) y `versiones[] {version, preview, at, resumen}` (las 5 últimas). Cambios del Estudio: también `musica {archivo \| null}` y `duracion {segundos}` |
| Receta del Editor **(0.3.41)** | bloques opcionales, en segundos del clip: `rotulos[] {desde, hasta, texto, sub?}`, `graficos[] {archivo (PNG en MARCA/graficos), desde, hasta, x, y, ancho}`, `filtros[] {desde, hasta, tipo: bn \| calido \| frio}`. Solo se dibujan si la plantilla del cliente trae `rotulos`, `graficos` o `filtros` con `activo: true` |
| `clientes/{cid}.estilo` **(0.3.41)** | `{plantilla, version, nombre, aprobado_at, origen, historial[] {version, at, resumen}}`. Archivos: `estilo/plantilla.yaml` (activo), `estilo/propuesta-<n>.yaml`, `estilo/historial/plantilla-v<n>.yaml`, `estilo/reglas.md` (correcciones del cliente). Pedido `{agente: "estilo", accion?: "volver"}` = Director de edición |
| Subtítulos animados **(0.3.43)** | Opcionales en `subtitulos` de la plantilla del cliente: `motor: "remotion"` o `"hyperframes"` (0.3.48), `color_resaltado: "#RRGGBB"` y `animacion: "rebote"` (estos dos solo con un motor animado). Sin `motor`, igual que siempre (libass). Si la herramienta no está instalada o falla, el clip sale con los subtítulos de siempre y el motor lo avisa. Proyectos: `app/remotion/` y `app/hyperframes/` (se instalan con `npm install`; `cli.py remotion-estado` y `cli.py hyperframes-estado` dicen si están listos). HyperFrames: licencia Apache 2.0, Node 22.19 o más, sin cuenta y con la telemetría apagada |
| `clientes/{cid}.abrir_carpeta` **(0.3.40)** | `{protocolo: true, at}` si la instalación registró `creatoros://crudos` (Windows). El Estudio muestra «Abrir mi carpeta» solo entonces |
| `vivo/crudos` **(0.3.39; 0.3.42: se reemplaza en cada ronda)** | `{at, ruta, ruta_referencias, items[]}`; `at` es la hora de la última revisión de la carpeta (la ronda vuelve a leerla en cada vuelta, también sin trabajo, y reemplaza `items` entero: nombres nuevos, borrados y renombrados; un renombrado conserva su `estado` y `pieza`); cada item `{nombre, fecha (ISO local), duracion_s, peso_mb, estado: "nuevo" \| "edicion" \| "editado", pieza?}`, máx. 30, el más nuevo primero. Lo escribe la ronda en cada vuelta con `cli.py crudos`; el Estudio lo usa para elegir el video y el Director para reconocer «edita <nombre>». Un pedido al Editor puede traer `archivo` (nombre exacto en Crudos) |

**Cómo los muestra la plataforma:**
- `bandeja` tipo "bloqueado" aparece como **tarea del cliente**;
- los otros tipos aparecen como **entregables por revisar**;
- `hechos` aparecen como entregables aprobados.

---

## 5. Cómo encajan las 3 piezas con este contrato

| Pieza | Qué escribe o lee | Cómo |
|---|---|---|
| **MD (cerebro)** | `cerebro{}` y `md` | El instalador convierte el MD en los 17 campos (tabla abajo) y guarda el texto completo en `md`. Lo que el cliente agrega queda en `cerebroNotas`, y la oficina lo puede devolver al MD como propuesta |
| **Plugin (agentes)** | `equipo[]` | El instalador escribe los agentes desde el plugin: una sola fuente de instrucciones |
| **Marca** | `tema{}` y `nombre` | Desde el `marca.json` del cliente |
| **Oficina (Claude Code)** | `pedidos`, `respuestas`, `rutinas`, `vivo/*`, `metricas` y `redes` | Rondas programadas: leer lo nuevo, hacerlo, escribir el resultado |

### Del MD a las casillas del cerebro
| Campo | Sale de la sección del MD (plantilla `plantillas/MD-cliente/`) |
|---|---|
| `vende` | 1.2 Qué vendemos de verdad y 1.7 El producto |
| `avatar` | 1.3 A quién le hablamos |
| `tono` | 1.8 Trato, más un resumen de la 4 (en su voz) |
| `prohibido` | 1.8 Palabras prohibidas y temas que no se tocan |
| `pilares` | 5.1 Pilares con su peso |
| `formatos` | 5.4 A dónde lleva cada formato y 7 Formato del video |
| `cta` | 6 A dónde se envía a la persona y palabra clave |
| `c1`, `c2`, `c3`, `fuente`, `logo` | 7 Colores, tipografías y logo |
| `camara`, `lut`, `subs`, `musica` | 7 Color, subtítulos y música |
| `aprueba` | **(falta en el MD)**: hay que agregar "quién aprueba" en la sección 7 |

---

## 6. Lo que hay que cambiar para la versión cliente

1. **Un solo cliente:** sin selector, sin modo "equipo" y sin `codigo`. La cuenta de Claude ya identifica al cliente.
2. **Agentes desde la base de datos,** no desde el HTML. `equipo[]` ya existe: falta que el instalador lo llene y quitar los 15 agentes del código.
   - **Ojo:** eso los saca del código de la página, pero el cliente, como dueño, todavía puede leer la base de datos. Protege el método de miradas casuales, no de forma total.
3. **Nunca guardar claves ni tokens en la base de datos** (redes, AssemblyAI). Las conexiones a redes van por el navegador de Claude o por conectores; en `redes{}` solo va el estado.
4. **Campos nuevos:** `version`, `rutinas{}` y `md`.
5. **Agregar al MD el campo "quién aprueba"** (sección 7).
6. **Falta definir quién llena `metricas{}`** y cómo (el Analizador, vía navegador o conector). Según Dylan, Meta no reporta "seguidores ganados".

## 7. Lo que hay que verificar en la prueba de la cuenta limpia

1. Que **Claude Code del cliente pueda leer y escribir** la base de datos de la plataforma publicada por su misma cuenta. Toda la oficina depende de esto.
2. Que la plataforma pueda usar el **navegador de Claude** (redes) y un **motor local** (edición), solo en la app de escritorio.
3. Que una **tarea programada** lea `rutinas{}` y ejecute lo que toque.
4. El límite de tamaño de un documento, para saber si cabe `md` completo y la lista `vivo/calendario`.

## 8. Formato v2 (plataforma `plataforma/v2`, desde el 03-12-2026)
Esta sección manda si algo de arriba la contradice. Escriben la ronda y sus agentes; la plataforma lee y solo escribe lo que marca el cliente. Un dato que no se vio va como `null`, nunca como 0. Las fechas van en ISO 8601, y `at` y `al` en milisegundos.

**`clientes/{cid}/piezas/{id}`**: lo que va a la Bandeja.
- **Campos:**
  - `id` (el mismo que el documento);
  - `titulo`;
  - `formato`: `reel` | `carrusel` | `historia` | `estatica`;
  - `etapa`;
  - `texto`;
  - `preview` (`/_blob/<id>`; es la vista previa, no la publicación);
  - `aprobacion`: `pendiente` | `cambios` | `aprobado` | `descartada`;
  - `nota`;
  - `version`;
  - `grabado`;
  - `estado`: `aprobada` | `programada` | `publicando` | `publicada` | `fallida`;
  - `external_id`;
  - `permalink`;
  - `origen`: `director` | `oficina`;
  - `pedido`;
  - `creado`;
  - `actualizado`.
- **Quién escribe qué:**
  - La plataforma crea las piezas del Director y escribe `aprobacion`, `nota`, `version`, `texto` y `grabado`.
  - La oficina crea las suyas con el id `<pedido>-<n>`, para no duplicarlas, y escribe `estado`, `external_id` y `permalink` al publicar.
  - Con `aprobacion: "cambios"`, la oficina rehace la pieza y la devuelve con `pendiente` y `version + 1`.

**`clientes/{cid}.publicar_navegador`**: `{activo, redes: ["instagram","tiktok",…], at}`. Autorización del cliente para que la oficina publique por su navegador lo aprobado mientras no hay API oficial.

**`clientes/{cid}/vivo/calendario`**: `{items: [{pieza_id, titulo, red, formato, fecha "AAAA-MM-DD", hora "HH:MM", estado: idea|programado|lista|publicado|fallido, permalink, caption, error}]}`. `lista` = la oficina dejó la publicación cargada en el navegador del cliente y falta que él toque Publicar; `error` explica un `fallido`. Al escribir, se reemplaza `items[]` completo.

**`clientes/{cid}/vivo/metricas`**: una clave por red.
```
{ instagram: {
    seguidores, al, fuente: "api" | "navegador",
    totales: { seguidores_ganados, seguidores_perdidos, guardados, compartidos, vistas, alcance, likes, comentarios, publicaciones },
    serie: [{ fecha, seguidores_ganados }],
    publicaciones: [{ pieza_id, titulo, formato, permalink, publicado_en,
      metricas: { vistas, alcance, likes, comentarios, guardados, compartidos, seguidores_ganados },
      evaluacion: { estado: "ganador" | "no_ganador" | "pendiente", motivo, replica } }] } }
```
**0.3.38:** Instagram y Facebook por navegador se leen en Meta Business Suite; la red lleva `origen: "business_suite"` (o nada si se usó el perfil de respaldo). `clientes/{cid}.redes.<red>.insights_url` guarda la página de estadísticas de Business Suite (solo `https://business.facebook.com/...`).
Métricas usa `totales`, `serie` y `publicaciones`. Ganadores muestra solo las publicaciones con `evaluacion.estado` igual a `ganador` o `no_ganador`.

**`clientes/{cid}/vivo/estado`**: `{items: {<agente>: {estado: "trabajando" | "libre", tarea, hecho, total, at, pedido, pasos: [{t, at, ok, pedido}]}}}`. Un estado de hace más de 45 min se toma como libre (la plataforma no muestra pasos de un agente libre ni de un «trabajando» sin `at` reciente). `pedido` es el id del pedido que atiende y liga cada paso con su video.

**`clientes/{cid}/vivo/resumen`**: `{at, rondas_total, rondas_hoy, rondas_dia, primera_ronda}`. `at` es la hora real tomada de un comando; cada ronda suma 1 a `rondas_total` y a `rondas_hoy` (que se reinicia cuando cambia `rondas_dia`, la fecha local AAAA-MM-DD). La plataforma muestra **Activa** (la última ronda cabe en el intervalo más un margen), **Falta ronda** (pasó el intervalo pero menos de 3 h), **Inactiva** (más de 3 h sin ronda), **Preparándose** (cliente nuevo sin ronda todavía) o **En pausa** (`ronda.activa == false`).

**`clientes/{cid}.ronda`**: `{intervalo_min, activa, creada, cambiada}`. Lo escribe `/creator-os:instalar` (paso 10) y `/creator-os:frecuencia`; `intervalo_min` es cada cuántos minutos corre la tarea programada (30 por defecto, mínimo 10). La plataforma lo usa para decidir si falta una ronda.

## 0.3.34 · Contratos nuevos

**Cambios manuales de un video** (Estudio de video → `pedidos/{id}` → ronda → motor). La plataforma escribe (con `M.pedirCambiosVideo(pid, cambios)`):
`{agente: "editor", pieza: "<pid>", cambios: [...], texto, pedido, resumen, estado: "nuevo", destino: "oficina", cadena: ["director"], creado}` y deja la pieza en `aprobacion: "cambios"`. Cada cambio, con tiempos en segundos **del clip entregado**:
- `{tipo: "recortar", desde, hasta}`: dejar solo ese tramo.
- `{tipo: "quitar", desde, hasta}`: sacar ese tramo.
- `{tipo: "nota", en, texto}`: indicación libre; la interpreta el Editor.
- `{tipo: "subtitulo", en, de, a}`: corregir una palabra.

El motor aplica `recortar`, `quitar` y `subtitulo` con `cli.py editar ... --cambios <json>`, pasando los tiempos del clip a tiempos del original con los tramos de la receta, y entrega una versión nueva (`version + 1`, `aprobacion: "pendiente"`, `preview` nuevo).

**Portada:** `cli.py portada --video <clip> --salida <jpg> [--grid <jpg>]` escribe una portada 1080×1920 y la vista de cuadrícula 360×480. La pieza guarda `portada: "/_blob/<id>"`; la tarjeta de Video de la Bandeja la usa como imagen mientras carga el video. Las piezas del Editor guardan también `trabajo: {video, receta, transcripcion, nombre}` (rutas relativas a la carpeta del cliente) para aplicar los cambios manuales.

**Sin cupo de Claude:** la ronda, cuando no puede trabajar por el límite de uso, escribe `vivo/resumen.sin_cupo = {at (ms), hasta?: ISO}`. La plataforma (`M.cupo()`) lo muestra mientras no llegue una ronda más nueva (`resumen.at > sin_cupo.at`). El chat también lo marca si `sample` responde con límite de uso. Nivel de la oficina: `sincupo`.

**Mover publicación:** `M.moverPublicacion(pieza_id, "AAAA-MM-DD", "HH:MM"?)` reescribe `vivo/calendario.items[i].fecha/hora` y agrega `movida` (ISO). No se mueve lo ya publicado, y la aprobación de la pieza no cambia.

## 0.3.35 · Estilo propio por cliente y carrusel validado

**Estilo de edición del cliente:**
- **Origen:** el cliente deja un video de referencia en `<carpeta>/CONTENIDO/Referencias` y pide «copia este estilo». La receta del Director va al agente `editor`.
- **Motor:**
  - `cli.py analizar-estilo --video <ref> --salida <dir>` escribe `<dir>/informe.json`: formato, fps, ritmo de cortes, volumen y música, y la lista de fotogramas de muestra (`<dir>/frames/*.jpg`).
  - `cli.py plantilla-desde-estilo --informe <dir>/informe.json --observaciones <obs.json> --base demo --salida <yaml>` crea una plantilla válida.
  - `observaciones` es lo que el Editor lee en los fotogramas: subtítulos (posición, tamaño, color, mayúsculas, palabras por bloque, resaltado), zooms y gancho.
  - `editar` acepta `--plantilla-archivo <ruta.yaml>` en lugar de `--plantilla <nombre>`.
- **Plantilla del cliente:** vive en `<carpeta>/estilo/plantilla.yaml`, nunca dentro del repo.
- **Propuesta:** una pieza `{tipo: "estilo", formato: "reel", titulo: "Tu estilo nuevo: …", preview, portada?, plantilla_propuesta: "estilo/propuesta-<n>.yaml", aprobacion: "pendiente", origen: "oficina"}`. Se ve como tarjeta de Video en la Bandeja. **0.3.46:** puede traer `reglas_nuevas: ["Marco REC en todos los videos", …]` (texto libre, una línea por recurso de la receta: marco, zoom, pantalla partida, títulos que se escriben); al aprobarse, la ronda las agrega a `estilo/reglas.md` del cliente.
- **Al aprobarla:** la ronda copia la propuesta a `estilo/plantilla.yaml` y escribe `clientes/{cid}.estilo = {plantilla: "estilo/plantilla.yaml", version, aprobado_at, origen}`.
- **Uso:** desde ahí, el Editor usa `--plantilla-archivo <carpeta>/estilo/plantilla.yaml`. Si no hay estilo aprobado, usa `--plantilla demo`.
- **Gancho:** sección opcional `gancho` en la plantilla (texto grande de 3 a 5 palabras en los primeros 3 s, una palabra en color de acento). Lo dibuja el motor; reemplaza los subtítulos mientras dura.

**Carrusel validado:**
- La receta es `referentes → carruseles → disenador → calidad`.
- `referentes` devuelve 1 carrusel del nicho con muchos guardados o compartidos: estructura (láminas, gancho de portada, progresión, cierre), `url` y métricas.
- La pieza carrusel resultante guarda `referencia: {url, cuenta, guardados, compartidos, me_gusta}`. Solo se aceptan enlaces https de Instagram, TikTok, Facebook o YouTube (`M.refValida`).
- La tarjeta muestra «Inspirado en un carrusel validado».
- Nunca se copia el texto ni las imágenes del original: solo la estructura.

## `creator-os.local.json`: carpetas de videos (Fase 1 del Editor maestro)
Campo opcional `carpetas_videos`: lista de rutas de carpetas donde el cliente guarda sus videos y que **autorizó** (con su «sí») para que Creator OS las mire. Se agrega solo con `cli.py autorizar-carpeta`. `cli.py buscar-videos` mira `CONTENIDO/Crudos` y esas carpetas (solo archivos de video, sin entrar a carpetas del sistema ni seguir enlaces); `cli.py traer-video` **copia** un video a `CONTENIDO/Crudos` y nunca mueve, cambia ni borra el original. La ronda, que corre sola, solo trae videos de carpetas autorizadas; `--confirmado` (el cliente señaló ese archivo exacto) es solo para `/creator-os:editar`.

## Memoria de edición del cliente (Fase 2 del Editor maestro)
Vive en `<carpeta del cliente>/estilo/` y solo la tocan los comandos del motor (`feedback-anotar`, `feedback-resumen`, `reglas-listar`, `reglas-agregar`, `reglas-retirar`), nunca un agente escribiendo a mano.
- **`feedback.jsonl`:** una línea por señal `{ts, fecha, tipo, tema, pieza, nota}`. `tipo`: `aprobada`, `cambios`, `descartada`, `manual` (cambio del Estudio), `revisor` (fallo del Revisor), `regla_si`, `regla_no`. `tema`: `zoom`, `subtitulos`, `gancho`, `musica`, `ritmo`, `duracion`, `marco`, `encuadre`, `titulos`, `color`, `privacidad`, `otro`. La `nota` es corta (máx. 140) y sin correos, teléfonos ni enlaces (se tapan). El archivo conserva las últimas 1.000 señales.
- **`reglas.md`:** una regla por línea, `- <texto> · origen: <de dónde sale> · fecha: AAAA-MM-DD`. Máximo 30. Las líneas escritas a mano antes se siguen leyendo. Las retiradas pasan a `reglas-retiradas.md` con fecha y motivo.
- **Pieza de video:** campo `senal_edicion` (el último `aprobacion` ya anotado), para no anotar dos veces.
- **`vivo/resumen.edicion`:** `{at, senales, aprobadas_pct, propuestas}` de la última revisión semanal.
- **Tarjetas de `vivo/bandeja`:** las propuestas de regla llevan `id: "regla-<ms>"` (o `regla-quitar-<n>-<ms>`), `opciones: ["Sí, aplícala", "No"]` (o `["Sí, quítala", "No, déjala"]`) y `agente: "editor"`; la respuesta del cliente llega en `respuestas/<id>`.
- **Revisor:** agente nuevo (`plugin/agents/revisor.md`) que revisa cada clip antes de subirlo y devuelve `{ok, fallos[], avisos[], hojas_abiertas, hojas}`; `retirar-clip` saca de `CONTENIDO/Listos` un clip rechazado y lo deja en `trabajo/rechazados/`.

## Preguntas de la oficina al cliente (0.3.56)
Una tarjeta de `vivo/bandeja.items` con `opciones` (dos o más) es una **pregunta**: la plataforma nueva la muestra en Bandeja › «Te preguntan» (la anterior, como tarjeta con botones si trae `necesito`) y escribe la respuesta en `respuestas/<id>` `{respuesta, at, sync: false}`; una pregunta ya respondida no vuelve a salir. Ids en uso: `regla-<ms>` y `regla-quitar-<n>-<ms>` (reglas aprendidas) y `carpeta-<ms>` (permiso para usar una carpeta de videos que el cliente escribió en el chat; lleva además `pedido` y `ruta`). El pedido que espera ese permiso queda en `estado: "en cola"` con `espera_carpeta: "<id de la pregunta>"`.
