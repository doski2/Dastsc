# 0006 — Cierre de la Fase L y paso a la Fase 1

- **Estado:** Aceptada
- **Fecha:** 2026-12-12
- **Pregunta de origen:** PLAN_DE_TRABAJO § Fase L (criterio de salida)
- **Investigaciones relacionadas:** R-01, R-02, R-03, R-04

## Contexto

El plan pedía cerrar R-01 a R-04 con datos antes de la Fase 1. Las cuatro tienen resuelto lo que la
arquitectura necesita para la 323, pero les quedan flecos que solo se miden jugando:

| Investigación | Resuelto (FACT) | Falta |
| --- | --- | --- |
| R-01 | La distancia por la vía, en dos rutas, dos trenes y los dos sentidos ([0004](0004-distancia-a-la-parada.md)) | Andén más corto que el tren (New Street 08A) |
| R-02 | Frecuencia, coste, eco de las órdenes (52–79 ms) y caducidad | `rename`, valores entre muescas, sin RailDriver |
| R-03 | Mandos y muescas desde los ficheros del juego; la 323 sale completa | `AWS` de la Class 350, emergencia del ICE T |
| R-04 | El signo de la pendiente depende del sentido del tramo de vía (J33) | La otra cabina, como comprobación |

## Opciones consideradas

1. **Seguir con sesiones de laboratorio** hasta cerrar las cuatro. Más datos, pero ninguno cambia la
   arquitectura de la 323.
2. **Cerrar la fase** y medir los flecos mientras el usuario juega.

## Decisión

**Opción 2**, aceptada por el usuario el 2026-12-12. Las investigaciones siguen abiertas con lo que falta.

## Consecuencias

- Empieza la Fase 1. No se escribe código del núcleo hasta que el usuario apruebe sus tres documentos.
- Dos flecos tienen fecha límite: los **valores entre muescas**, antes de que V5 mande el freno (Fase 4,
  paso 3), y el **andén corto**, antes de que pare sola en uno. Hasta entonces, en un andén donde el
  tren no cabe, V5 avisa y deja la parada al jugador.
- Para medir mientras se juega hace falta NexusLab y no V4: los logs de V4 no guardan la posición ni la
  tubería.
