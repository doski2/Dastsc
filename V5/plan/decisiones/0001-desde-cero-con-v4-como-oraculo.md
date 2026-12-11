# 0001 — Base nueva desde cero usando V4 como oráculo

- **Estado:** Aceptada (2026-12-11, usuario: «ok a todas las preguntas»; [0003](0003-cierre-de-la-fase-0.md))
- **Fecha:** 2026-12-11
- **Pregunta de origen:** PREGUNTAS § A.1
- **Investigaciones relacionadas:** R-05

## Contexto

FACT (2026-12-11, detalle en [LO_QUE_SABEMOS](../LO_QUE_SABEMOS.md)):

- V4 funciona: AUTO frena en el juego con cinco trenes, y tras la depuración del 2026-12-10 (F1–F25)
  tiene 397 tests en verde y 0 vulnerabilidades.
- Pero sus fallos grandes son de forma: la decisión de AUTO repartida entre navegador, backend y un
  sidecar Node (P3); la distancia a la parada colgada del OCR (P1); 107 perfiles escritos a mano
  (P8); mandos huérfanos y repetidos (P4, P5); objetivos elegidos por prioridad con excepciones
  (P6); logs que se pierden (P9).
- TSW6 V3 demostró en el mismo año que «desde cero con oráculo» funciona: en una semana pasó de
  plan a frenar en el juego, y su simulador mejoró al sistema viejo antes de tocar el juego.
- Lo valioso de V4: el conocimiento del juego (Lua 5.0, nombres de mandos, soltar con varias
  líneas, `SetControlValue`), 391 frenadas reales, los golden tests y la experiencia de qué falla.

## Opciones consideradas

1. **Refactorizar V4 poco a poco.** Menos riesgo inmediato, pero arreglar P1, P3 y P8 es cambiar la
   forma entera; se arrastran tres lenguajes y dos procesos.
2. **Desde cero sin oráculo.** Diseño libre, pero se perdería lo calibrado y habría que redescubrir
   los fallos jugando.
3. **Desde cero con V4 como oráculo (propuesta).** V5 nuevo en `V5/`; V4 congelado (sigue la regla
   «solo depurar»). V5 se juzga por **resultados** en las mismas situaciones (métricas de A.3,
   episodios sacados de los logs), no por decidir igual tick a tick (TSW6 0008).

## Decisión

**Aceptada (2026-12-11): opción 3.**

## Consecuencias

- V4 se congela: solo arreglos (y los de C.3 para no perder datos).
- Hay que construir primero el **arnés**: normalizador de logs de V4, línea base y episodios.
- Los logs pasan a ser un activo: no se rotan ni se borran (F.1).
- Hasta la Fase 6 conviven V4 y V5; cada uno con su lanzador y su carpeta de intercambio en
  `plugins\`, para que nunca manden los dos a la vez.
