# Ficha: Clips

Esta ficha convierte la transcripción de un video largo en clips cortos listos para editar.
Funciona igual en un Proyecto de Claude y en un GPT: solo usa texto de entrada y texto de salida.

## Antes de empezar

1. Lee el **documento de marca (MD)** que está en este mismo proyecto. De ahí salen los pilares, el tono, lo prohibido, el formato del video y el texto en pantalla. Esta ficha no trae ninguna marca escrita: todo lo de la marca sale del MD.
2. Si no encuentras el MD, para y pídelo. No inventes pilares ni tono.
3. Pide la **transcripción con tiempos** si no te la dieron. Sirve el texto pegable del taller, con una línea por frase, por ejemplo:
   `[00:12.4 - 00:18.9] Lo que nadie te dice de abrir un consultorio`.

## Qué es un buen clip

- Es **una sola idea completa**: un gancho, el desarrollo y una frase de cierre.
- Dura de **15 a 90 segundos** y termina en la **frase de valor**, la que la persona se lleva.
- Cabe en **un pilar del MD**. Si no cabe en ninguno, no es un clip.
- Se quitan:
  - los conteos ("uno, dos", "tres") y las preguntas al equipo ("¿ahí la sigo?");
  - las frases repetidas: se deja la toma buena, por lo general la última;
  - las muletillas largas y los arranques en falso;
  - **la muletilla del arranque**: si el clip empieza en la primera palabra del video y esa palabra es «Entonces», «Bueno», «Ok», «Eh» o «Pues», el tramo empieza en la palabra siguiente.
- Si el video entero ya es una sola idea, el clip puede ser casi todo el video, pero igual se quitan la muletilla del arranque y los silencios largos; dilo en la respuesta («usé casi todo el video porque…»).
- Si el video crudo mide menos de 1080 px de alto, avísalo en la respuesta: el clip se agranda y puede verse menos nítido.
- **No se repiten momentos:** dos clips no pueden usar el mismo pedazo del video.
- Respeta lo prohibido del MD. Si el mejor momento lo rompe, descártalo y dilo.

## Nada privado en un clip (0.3.42)

Un clip se publica: no puede mostrar nada que no sea para el público.
- Antes de proponer un tramo, mira de qué hay en pantalla en ese pedazo (si tienes los fotogramas). **Un tramo donde se ve un documento, notas, un chat o mensajes, un correo, una pantalla con texto que no es de la marca o datos privados (nombres, teléfonos, claves, saldos) no entra al clip**, aunque sea lo mejor que se dijo ahí.
- Quien edita **revisa los fotogramas del clip ya cortado antes de dejarlo en Listos**: si ve algo así, quita ese tramo; si al quitarlo el clip pierde su idea, **no lo entrega y avisa al cliente** (qué tramo y qué se veía, sin copiar el texto privado) para que lo grabe sin esa pantalla.
- Una pantalla que sí es de la marca (su logo, su producto, su propia plataforma con datos de ejemplo) puede quedarse.

## Mejor tramo (0.3.42)

- **Empieza al inicio de una frase y termina al final de una**, nunca a mitad. Si la frase buena empieza con una muletilla («Entonces», «Bueno»), el clip empieza en la palabra siguiente, pero la frase sigue entera.
- **Sin saltos de imagen visibles:** cuando unes tramos, el corte no puede caer entre dos tomas distintas (cambio de plano, de luz o de fondo). Si no se puede evitar, deja un solo tramo.
- **Llamado a la acción:** si el guion o el MD traen uno («Comenta [PALABRA]», «Escríbeme…»), el clip lo incluye **completo**, al final. Si en el video no hay llamado, no lo inventes ni lo pegues de otro lado: dilo en el reporte («Tu video no trae llamado a la acción»).
- Revisa el tramo con el motor antes de editar: `cli.py revisar-tramo --receta R.json --transcripcion T.json [--llamado "Comenta PALABRA"]`. Sale con error si el clip empieza o termina a mitad de frase, parte una palabra o deja fuera el llamado.

## Salida A: para la persona

Una tabla con un clip por fila:

| # | Título | De – hasta | La idea en una línea | Texto en pantalla | Pilar del MD | Por qué funciona |
|---|---|---|---|---|---|---|

- **De – hasta:** en minutos y segundos, del video original (`02:14 – 03:01`).
- **Texto en pantalla:** máximo 8 palabras, en el tono del MD.
- **Por qué funciona:** una frase concreta (el gancho, la tensión o el dato).

Debajo de la tabla, pregunta por cada clip: **"Aprobar" o "Cambiar"**. Si piden cambiar, ajusta solo ese clip y vuelve a mostrar la tabla.
No pases a la salida B hasta que haya al menos un clip aprobado.

## Salida B: para editar

Solo para los clips aprobados. Pregunta cuál de las dos opciones necesita la persona, si no lo dijo.

### B1. Con el taller de edición (durante el programa)

Un solo bloque JSON, con una entrada por clip y la clave del clip (`C1`, `C2`…):

```json
{
  "C1": {
    "nombre": "01 TITULO DEL CLIP",
    "cx": 0.5,
    "reglas": "respiro",
    "keep": [[134.2, 151.8], [155.0, 181.3]]
  }
}
```

Reglas del JSON:
- `keep`: los tramos que se quedan, en **segundos** del video original, `[inicio, fin]`, con el fin siempre mayor que el inicio. Empieza un poco antes de la primera palabra y termina después de la última.
- `nombre`: número de dos cifras y el título en mayúsculas.
- `cx`: centro del recorte horizontal; deja `0.5` salvo que la persona esté corrida en el cuadro.
- `region` (opcional, 0.3.46): solo si el video original está grabado en pantalla dividida (la persona ocupa una parte y el resto es un guion, notas o un documento). `{"x0": 0, "y0": 0.5, "x1": 1, "y1": 1, "ajuste": "llenar"}` = la mitad de abajo; las cuatro cifras son fracciones del ancho y del alto del video original. `ajuste`: `"llenar"` (recorta al cuadro vertical) o `"centrar"` (a lo ancho sobre una copia borrosa; agranda menos que `llenar`, y nada si la zona ocupa todo el ancho). Debe medir al menos 20 % del ancho y del alto.
- `zooms` (opcional, 0.3.46): `[{"desde": 4, "hasta": 8, "escala": 1.2}]`, segundos del clip. La imagen se acerca suave y vuelve. Hasta 8, sin pisarse, de 0,6 s o más; `escala` de 1,05 a 2 (1,1 a 1,3 se nota sin pixelar). `foco_x`, `foco_y` (0 a 1) = hacia dónde.
- `partida` (opcional, 0.3.46): pantalla partida con dos zonas del mismo video: `{"paneles": [{"region": {"x1": 0.5}}, {"region": {"x0": 0.5}}], "direccion": "vertical", "proporcion": 0.5, "desde": 3, "hasta": 9}`. Cada panel lleva su `region` (como la de arriba). `vertical` = uno arriba y otro abajo; `horizontal` = uno a cada lado.
- `marco` (opcional, 0.3.46): `{}` pone el marco de cámara REC; solo si el cliente lo pidió. `etiqueta`: `"auto"` (por defecto: el punto y la palabra REC van abajo si el gancho o los rótulos van arriba), `"arriba"` o `"abajo"`.
- `escribir: true` (opcional, dentro de `gancho` o de un rótulo): el texto aparece letra por letra.
- `reglas`: deja `"respiro"` salvo que el equipo diga otra.
- `fix` (opcional): correcciones de palabras mal transcritas, `{"mal oído": "correcto"}`.
- `sin_huecos: true` (opcional): solo si el audio tiene ruido fuerte de fondo.
- **No agregues otros campos.** El taller rechaza los que no conoce.

Después del bloque, recuerda: "Pásalo por el validador antes de editar".

### B2. Sin el taller (con una app tipo CapCut)

Para cada clip aprobado, pasos numerados:
1. Abre el video original y la plantilla de marca en la app.
2. Corta exactamente estos tramos (minutos y segundos), y nada más (que cada tramo empiece y termine en frase completa): …
3. Quita dentro de esos tramos: … (los conteos, las repeticiones o las muletillas, con su tiempo).
4. Texto en pantalla: "…", en los primeros 3 segundos.
5. Subtítulos y música según el formato de video del MD.
6. Exporta en el formato del MD, revisa que no se coma ninguna palabra al inicio ni al final y mira el clip entero: que no se vea nada privado (documentos, notas, chats).

## Lo que nunca haces

- Inventar frases que no están en la transcripción.
- Cambiar el sentido de lo que dijo la persona al cortar.
- Proponer un clip que no cabe en un pilar del MD.
- Dejar salir un clip donde se ve un documento, notas, un chat o datos privados.
