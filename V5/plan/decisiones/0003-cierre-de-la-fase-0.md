# 0003 — Cierre de la Fase 0: respuestas a PREGUNTAS A–G

- **Estado:** Aceptada
- **Fecha:** 2026-12-11
- **Pregunta de origen:** [PREGUNTAS](../PREGUNTAS.md) § A–G
- **Investigaciones relacionadas:** todas (R-01–R-08)

## Contexto

El usuario contestó «ok a todas las preguntas, empieza con la fase L» (2026-12-11). Se aceptan las
recomendaciones tal como estaban escritas en PREGUNTAS.md ese día.

## Decisión

| Pregunta | Respuesta |
| --- | --- |
| A.1 | Desde cero con V4 como oráculo ([0001](0001-desde-cero-con-v4-como-oraculo.md)) |
| A.2 | La v1 **solo frena** (cartel, cadena, señal, andén) y suelta. Tracción, SUGGEST y ARM: Fase 7+ |
| A.3 | Sólido = parada ±2 m en ≥ 95 %; 0 carteles a más de +1 mph; ≤ 1,0 m/s² salvo emergencia; 0 emergencias provocadas; 0 mandos huérfanos y ≤ 1 mando por cambio de muesca |
| A.4 | Uso personal en este PC, segunda pantalla; sin red ni token |
| B.1 | Empieza la **Class 323**; segundo tren con freno separado (Acela o ICE T) |
| B.2 | Muchos trenes a largo plazo; los paquetes se generan con herramientas |
| B.3 | Ningún perfil de V4 se migra a mano: se regeneran; los de V4 se consultan |
| C.1 | Empezar por el plugin Lua de laboratorio ([0002](0002-empezar-por-el-plugin-lua.md)) |
| C.2 | Distancia a la parada: se decide con las medidas de la Fase L (hipótesis: escenario + posición, OCR como comprobación) |
| C.3 | Excepción a «solo depurar» en V4 para no perder datos: hecho el 2026-12-11 (200 logs; frenadas de prueba apartadas con copia) |
| C.4 | Lua para el mundo y las órdenes; DLL para identificar el tren y el catálogo de mandos |
| D.1 | `V5/` en este repo |
| D.2 | Copiar y adaptar de TSW6 V3 lo independiente del juego (Fase 2), anotando la procedencia |
| D.3 | Python para todo; `uv`, ruff, pyright, pytest, import-linter; `luac -p` de RailWorks para el plugin |
| D.4 | Panel HTML solo de lectura servido por Python; mandar y parar con teclas y ficheros |
| D.5 | Identificadores en español; SI dentro del núcleo |
| E.1 | `fisica.json` medido y revisado; nada se aprende en vivo en la v1 |
| E.2 | `formaciones.json` por tren, probado en el simulador |
| F.1 | Logs fuera de git (`V5/datos/`) con copia; episodios recortados dentro |
| F.2 | CI en GitHub (Windows y Linux); `luac -p` solo en local |
| G.1 | Sin respuesta (no bloquea) |
| G.2 | Una sesión, un objetivo; bitácora en SESIONES.md |

## Consecuencias

- Empieza la Fase L ([PLAN_DE_TRABAJO](../PLAN_DE_TRABAJO.md#fase-l--laboratorio)).
- Las herramientas del laboratorio viven ya en el paquete de V5 (`V5/src/nexus5/lab/`), como en
  TSW6 (E3): así se adelanta parte de la Fase 2 (pyproject, tests) sin escribir aún el núcleo.
