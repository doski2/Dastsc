# R-08 — Sistemas de seguridad en la v1

- **Estado:** abierta (2026-12-11)
- **Relacionadas:** V4 regla R3 (sin mandos si hay `SAFETY`), TSW6 0012 (ATC) y 0011 (el jugador
  toma la palanca)

## Qué se sabe

- FACT: el plugin lee AWS, AWSReset, DSD/vigilancia, DRA, puertas y arena (METRICAS § 3.8).
- FACT: en la sesión del 2026-12-11, a 120 mph, el agente mostró «AWS — intervención requerida» y
  poco después mandó B2; la sesión acabó un minuto más tarde.
- UNKNOWN: si el freno del AWS/TPWS se distingue del freno de servicio en la telemetría.

## Qué hay que decidir y medir

1. ¿V5 pulsa el AWS o el hombre muerto? (Recomendación: **no** en la v1; avisa en el panel y, si el
   sistema frena, cede y lo anota, como TSW6 0011/0012.)
2. Cómo se detecta que un sistema está frenando (presión sin orden nuestra, mando de emergencia).
3. Qué hay en Washington–Baltimore (ACSES/ATC) y en los trenes alemanes (PZB/LZB): solo inventario.

## Salida

ADR de seguridad de la v1 y la lista de sistemas por región para la Fase 7+.
