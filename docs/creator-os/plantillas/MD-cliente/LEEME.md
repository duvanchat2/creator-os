# Cómo se arma el MD de un cliente (guía interna)

> **Esta guía es interna y NO se entrega al cliente.** Explica cómo se construye el MD. El cliente recibe solo su MD ya lleno.
> Está basada en el MD real de Kenny (`ESENCIA_KENNYPARTNER.md`, agosto 2026). Es una **propuesta**: Kenny y Sofía todavía no la aprueban.

## Qué es el MD

Es el documento de marca del cliente: quién es, qué vende, a quién le habla, cómo habla y cómo se ve.
Es lo único que hace que su Partner Content escriba y elija clips **como esa marca** y no de forma genérica.
Todos los agentes del cliente lo leen completo antes de trabajar.

## Las carpetas de cada cliente

```
Clientes/<cliente>/
├── 00_MD/
│   ├── MD.md                 ← el documento final (copia de MD_PLANTILLA.md, ya llena)
│   ├── ejemplos_aprobados/   ← 3 a 5 piezas que representan bien la marca
│   └── historial/            ← versiones anteriores: MD_v0.1.md, MD_v0.2.md…
├── 01_Insumos_cliente/
│   ├── brief.md              ← lo que llena el cliente al entrar
│   ├── entrevista_inicio.md  ← transcripción de la entrevista con el agente
│   └── instagram.md          ← análisis de su cuenta y sus referentes
├── 02_Sesiones/
│   └── AAAA-MM-DD_tema/
│       ├── transcripcion.md
│       └── propuesta_MD.md   ← qué cambiaría en el MD a partir de esta sesión
└── 03_Entrega/               ← lo que se le entrega al final de las fases
```

## Quién hace qué

| Quién | Qué hace |
|---|---|
| Cliente | Llena el brief, hace la entrevista de inicio y asiste a las sesiones. |
| Agente entrevistador (en el VPS) | Hace la entrevista de inicio y deja la transcripción en `01_Insumos_cliente/`. |
| Agente del MD (interno) | Lee insumos y sesiones y escribe `propuesta_MD.md`. **Nunca edita el MD directo.** |
| Sofía | Revisa cada propuesta y aprueba lo que entra al MD. |
| Dylan | Llena y aprueba la sección 7 (estilo visual), porque de ahí sale la plantilla de edición. |
| Duvan | Mantiene la plantilla y pasa la sección 7 a la plantilla del taller. |

## Las 5 reglas

1. **Cada dato lleva su fuente:** [B], [E], [IG], [S fecha minuto] o [D]. Sin fuente, no entra.
2. **Cada sección lleva su estado:** VACÍO, BORRADOR o APROBADO, en la tabla del inicio.
3. **Nada entra sin aprobación.** El agente propone y una persona aprueba.
4. **La sección 4 va textual.** Son las palabras del cliente sin pulir. Si se "mejoran", se pierde la voz.
5. **Las cifras solo si se pueden verificar.** Un número inflado destruye la confianza (lo dice el propio MD de Kenny).

Cada cambio aprobado sube la versión (v0.1 → v0.2), guarda la anterior en `historial/` y se anota en el historial de cambios del MD.

## En qué orden se llena (sugerencia)

| Orden | Secciones | De dónde sale casi todo |
|---|---|---|
| 1 | 4 (en su voz) y 1.1–1.3 | Entrevista de inicio y brief |
| 2 | 1.4–1.8 y 2 | Primeras sesiones |
| 3 | 3 (ADN) | Sesiones, cuando ya hay frases propias del cliente |
| 4 | 5 (estructura de contenido) | Sesión de contenido y análisis de Instagram |
| 5 | 6 (oferta) | Brief y sesión de oferta |
| 6 | 7 (estilo visual) | Dylan, con el cliente |

Primero la voz y después la estrategia: así las ideas salen de sus historias reales, no de conceptos genéricos. Es la "lección de oro" del MD de Kenny.

## Qué preguntar en cada sección

**1. Esencia**
- Roles: ¿quién eres?, ¿qué vendes?, ¿por qué te deberían creer?
- Qué vendemos de verdad: ¿de dónde a dónde llevas a tu cliente?
- A quién le hablamos: ¿quién es tu mejor cliente?, ¿qué le duele de fondo?, ¿a quién no quieres atraer?
- 4 Conexiones: ¿qué de ti engancha?, ¿en qué eres experto?, ¿cómo resuelves distinto?, ¿qué vendes y por qué lo quieren?
- Mensaje: ¿qué prometes?, ¿qué no te pueden copiar?, ¿qué creencia rompes?, ¿cuál es tu prueba?, ¿contra qué estás?
- Diferencia: ¿a quién sigues o con quién te comparan?, ¿qué no hacen bien?
- Reglas: ¿tú o usted?, ¿qué palabras nunca usarías?, ¿muestras cifras?, ¿qué temas no tocas?

**2. Visión:** ¿qué cambio quieres en tus clientes?, ¿en qué te quieres convertir?, ¿a dónde crece el negocio?, ¿cuál es la película a 10 años?

**3. ADN:** salen de frases que el cliente repite en las sesiones. Por cada una: la frase textual, qué significa y en qué se puede pasar de la raya.

**4. En su voz:** tu historia, qué quieres que sientan, tu vida y tu porqué, tus temas de expertise en orden, tu villano y tu prueba con números.

**5. Estructura de contenido:** ¿para qué es el contenido (crecer o vender, y en qué proporción)?, ¿cómo se debe sentir? Los pilares se proponen a partir de las secciones 1 a 4 y se validan con el cliente. Los pesos suman 100 %.

**6. Oferta:** ¿qué vendes?, ¿a quién?, ¿qué incluye?, ¿cuánto cuesta y si se puede decir?, ¿a dónde mandas a la gente?, ¿qué dudas te hacen siempre?

**7. Estilo visual:** ¿vertical u horizontal?, ¿qué color o look?, ¿cómo van los subtítulos?, ¿qué música sí y cuál nunca?, ¿cuánto dura un clip ideal?, ¿cómo cierra? Si el cliente graba con cámara profesional, pedir su LUT.

## Cómo lo usan los agentes

| Quién | Qué lee del MD |
|---|---|
| Director del Partner Content | Todo, antes de cada tarea. |
| Ficha Clips | Pilares (5.1), reglas (1.8), voz (4) y cómo cierran los clips (7). |
| Fichas de ideas, carruseles e historias | Todo, sobre todo 1.5, 4, 5 y 6. |
| Taller de edición | Solo lo marcado con ✂ en la sección 7, ya pasado a la plantilla del taller. |

## Revisión antes de entregar el MD

- [ ] Todas las secciones están en APROBADO.
- [ ] No queda ningún `[completar]` ni ningún corchete de la plantilla.
- [ ] Cada dato tiene su fuente.
- [ ] Los pesos de los pilares suman 100 %.
- [ ] Hay al menos 3 ejemplos aprobados.
- [ ] Las cifras de la sección 4 están verificadas.
- [ ] La sección 7 coincide con la plantilla del taller.
- [ ] Se quitaron notas internas y no va esta guía.

## De dónde sale cada parte (comparado con el MD de Kenny)

| MD de Kenny | Plantilla | Qué cambia |
|---|---|---|
| 1. La esencia (3 roles, qué vendemos, a quién, 4 Conexiones, stack del mensaje, diferenciación, producto, reglas) | 1. La esencia (1.1 a 1.8) | Igual. Los "3 roles" se generalizan a persona, negocio y prueba. |
| 2. La visión | 2. La visión | Igual. |
| 3. El ADN de la marca | 3. El ADN de la marca | Cada principio se ordena en: frase textual, qué significa y cuidado con. |
| 4. Kenny en su voz | 4. [Nombre] en su voz | Igual, con fuente en cada dato. |
| 5. Estructura de contenido (objetivo, feel, 5 pilares, territorios, historias, funnel, lección de oro) | 5. La estructura de contenido | Igual. Se agrega el canal principal. |
| Va en otro archivo (`PARTNER_CLUB_CONTEXTO_MAESTRO.md`) | 6. La oferta | Nueva dentro del MD, para que el cliente tenga un solo documento. |
| Va en otro archivo (`identidad-marca-estricta.md`) y en el código de Dylan | 7. El estilo visual | Nueva dentro del MD. Es la base de la plantilla de edición. |
| No existe | Estado por sección, fuentes, ejemplos aprobados, historial | Nuevo, para saber qué está aprobado y de dónde salió cada dato. |

## Preguntas para Kenny y Sofía

1. ¿Las 4 Conexiones van con ese nombre en el MD del cliente, o es parte del método que no se muestra?
2. ¿La oferta (6) y el estilo visual (7) van dentro del MD, o en archivos aparte como en el caso de Kenny?
3. ¿El MD del cliente vive en Notion (como el de Kenny) y se copia, o el MD.md es la versión principal?
4. ¿Quién aprueba: solo Sofía, o también el cliente antes de entregar?
5. ¿Esta estructura sirve igual para un negocio (por ejemplo, un consultorio) que para una marca personal?
