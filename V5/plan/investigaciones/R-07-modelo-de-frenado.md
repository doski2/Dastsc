# R-07 — Modelo de frenado por tipo de freno y formación

- **Estado:** abierta (2026-12-11)
- **Pregunta:** PREGUNTAS § E.1, E.2
- **Relacionadas:** LO_QUE_SABEMOS V3, V4, V6, P10; TSW6 T5 (`fisica.json` y simulador)

## Qué se sabe

- FACT: V4 planifica con 65 % de la media y 35 % del máximo aprendido por muesca, `reaction_time_s:
  3` y bandas de velocidad; no simula el llenado del cilindro ni la mezcla dinámico/aire.
- FACT: en TSW6 V3 bastó un `fisica.json` con la curva palanca → deceleración, el tiempo de
  respuesta y la deriva, medido en el lab, para que el simulador predijera bien las paradas.
- INFERENCE: el 350 doble (P10) paró 300 m antes porque usó la física de una unidad. Pero en la
  323 la deceleración simple y doble es casi igual (R-05, primer análisis): la causa puede ser otra.
- FACT (R-05): el pico de deceleración de cada frenada es ruidoso (hasta 2,7 m/s² en B3); hay
  datos incoherentes en el Acela (80 % < 40 %) y el ICE T (S6 < S3).

## Qué hay que medir

1. Con la 323: B1, B2, B3 desde 30, 50 y 70 mph en llano; tiempo hasta la deceleración estable
   (llenado) y deceleración estable. Repetir con doble unidad si el escenario lo permite.
2. Con el Acela: lo mismo en 3 bandas (dinámico frente a aire).
3. Comparar con `brake_events.json` limpio (R-05).

## Salida

Esquema `fisica.json` (curva por banda de velocidad, tiempo de respuesta, factor por formación) y
el simulador de la Fase 3 que lo usa.
