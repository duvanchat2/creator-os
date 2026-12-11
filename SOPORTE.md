# Soporte de Creator OS · problemas comunes

Para cada caso: **qué ve el cliente → qué revisar → cómo se arregla.**

## La oficina aparece apagada / los agentes no responden
- **Revisar:** ¿la app de Claude está abierta y el PC prendido? ¿Existe la tarea programada de la ronda y está activa?
  ¿Cuándo fue la última ronda? (`vivo/resumen.at` en la base de datos de la plataforma).
- **Arreglo:** abrir la app de Claude. Si la tarea no existe o está pausada, créala/actívala (cada 30 min, carpeta de
  trabajo = la del cliente, sesión nueva en cada ejecución) y lánzala una vez.

## La ronda se queda trabada / «Tu oficina no está revisando»
- **Causa típica:** la ronda espera un permiso que nadie aprobó, o corre en otra carpeta.
- **Arreglo:** abrir la tarea programada, comprobar que su carpeta es `clientes/<marca>` y lanzarla a mano. **En esa
  ejecución** aprobar cada permiso con **«Permitir siempre»** (los permisos aprobados en otro chat no le sirven).

## Un pedido o cadena dice «en cola» y no avanza
- Los pasos que necesitan el PC (por ejemplo, el Editor de video) esperan a la siguiente ronda (máx. 30 min).
- Si pasan más de 45 min: ver «la ronda se queda trabada». Si un pedido lleva más de 60 min en «curso», márcalo como
  `error` con el motivo y pide al cliente que lo reenvíe.

## La campana dice «Hay una actualización»
- Sigue `plugin/commands/actualizar.md` (o `/creator-os:actualizar clientes/<marca>`). Hace `git pull`, republica la
  plataforma en el MISMO link y no toca marca, MD ni contenido. Avisa que la app volverá a pedir permisos (es normal).

## La plataforma pide permisos o sale «Dar permiso»
- Normal tras instalar o actualizar: tocar **Permitir**. Si no carga datos, cerrar y abrir la app de la plataforma.

## Quiere la plataforma como app / la perdió
- En la plataforma: **Compartir → Install as app**. El link está en `clientes/<marca>/creator-os.local.json` (`url`).

## Otra persona no puede abrir la plataforma
- La plataforma es privada. El dueño la comparte desde **Compartir** en la plataforma.

## «No pude editar tu video» / el video no se sube
- Desde la 0.3.39 los videos van por la carpeta `CONTENIDO/Crudos` del cliente (acceso directo «Crudos de Creator OS» en el
  Escritorio; en el Estudio, «Copiar la ruta»). Por la plataforma solo pasan archivos chicos (hasta 5 MB por ahora).
- Que copie el video a Crudos y lo elija en el Estudio («Abrir editor») o le diga al Director «edita <nombre>».
- Si el Estudio no muestra el video: la lista se actualiza en cada ronda (máx. 30 min). Puede elegir «Uno que acabo de poner».
- Desde el celular: subirlo con la app de OneDrive o Google Drive a esa misma carpeta.

## El video tarda mucho en transcribir
- Con transcripción local tarda más o menos lo que dura el video. Para que sea más rápido: AssemblyAI (de pago). El
  cliente pone su clave **en la ventana del instalador** (`instalador/`), nunca en el chat.

## Respaldos
- Se hacen solos una vez al día (los últimos 30). Para uno ya: seguir `plugin/commands/respaldo.md`.
- Si la campana dice que el respaldo es viejo: revisar que la ronda corre. Recomendar Drive u OneDrive.

## El motor falla («El motor no responde», errores de Python o ffmpeg)
- Volver a correr el instalador: `powershell -ExecutionPolicy Bypass -File instalador/instalar.ps1` (Windows) o
  `bash "instalador/Instalar Creator OS.command"` (Mac). Comprobar: `.venv` + `scripts/validar_recetas.py --help`.

## Cambiar la marca, el tono o el MD
- Editar `clientes/<marca>/MD.md` con el cliente y volver a cargar el cerebro siguiendo `plugin/commands/instalar.md`
  (paso «Convertir el MD en el cerebro»), escribiendo solo `cerebro` y `md` con `if_version`.

## `git pull` falla
- Muestra los archivos con cambios locales. No los borres sin «sí»: normalmente basta con guardarlos aparte y repetir.

## Escalar al equipo de KENNY&CO
Si no se resuelve o es un fallo de Creator OS, arma este mensaje para que el cliente lo envíe a su contacto de KENNY&CO:
- qué intentaba hacer, qué pasó (error exacto o captura) y desde cuándo;
- versión (`plugin/.claude-plugin/plugin.json`), sistema (Windows/Mac) y qué ya se intentó.
Sin claves, contraseñas ni datos privados de terceros.
