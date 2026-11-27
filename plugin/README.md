# Creator OS (plugin)

Lo que se instala en el Claude de cada cliente de KENNY&CO.

| Pieza | Dónde |
|---|---|
| Agentes de texto (responden en la plataforma) | `equipo/equipo.json` → `/instalar` los carga en la base de datos |
| Agentes de trabajo pesado (Claude Code) | `agents/` (hoy: `editor`) |
| Ronda de la oficina (lee el buzón y responde) | `skills/ronda-oficina/` + `/ronda` (`commands/ronda.md`) |
| Instalación por cliente | `commands/instalar.md` + `plantillas/marca.ejemplo.json` |
| Actualizar a la plantilla nueva (mismo link; su app se actualiza sola) | `commands/actualizar.md` → `/creator-os:actualizar` |
| Contrato de datos (base de datos de la plataforma) | `docs/creator-os/CONTRATO-DATOS.md (raíz del repo)` |
| Qué se reutiliza del repo de Kenny | `docs/creator-os/INVENTARIO-AGENTES-KENNY.md (raíz del repo)` |

**Estado v0.1:** el motor de edición (`python -m app.cli`) y la ronda del Editor ya se probaron de punta a punta
con la plataforma de prueba (24-11). Falta probarlo en una cuenta de cliente limpia.

## Probarlo en local (sin marketplace)

```bash
claude plugin validate ./plugin --strict                      # formato del manifiesto y de cada comando, skill y agente
claude --plugin-dir ./plugin plugin details creator-os        # inventario: instalar, ronda, ronda-oficina y 4 agentes
cd <carpeta del cliente> && claude --plugin-dir <repo>/plugin # dentro: /creator-os:instalar o /creator-os:ronda
```

Los comandos quedan con el prefijo del plugin: `/creator-os:instalar`, `/creator-os:ronda`, `/creator-os:actualizar`; los agentes,
`creator-os:editor`, `creator-os:referenciador`, `creator-os:analizador` y `creator-os:community`.
