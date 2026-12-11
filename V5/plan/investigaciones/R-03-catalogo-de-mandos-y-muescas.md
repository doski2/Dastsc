# R-03 — Mandos, muescas y rangos de cada tren sin escribirlos a mano

- **Estado:** abierta (2026-12-11)
- **Pregunta:** PREGUNTAS § B.2, B.3
- **Relacionadas:** LO_QUE_SABEMOS J13–J15, J18, P8

## Qué se sabe

- FACT: V4 tiene 107 perfiles + 2 en `profiles/nexus/trains/`, escritos a mano con
  `nexus-debug.py`, `nexus-profile-wizard.py` y captura manual de muescas (`notch_capture.py`).
- FACT: la DLL lista los mandos de la cabina y sus mínimos/máximos (J15).
- FACT: `serz.exe` convierte los blueprints `.bin` a XML. Los blueprints de motor de TSC suelen
  describir los mandos (contenedor de controles, `InputMapper`, muescas). INFERENCE: ahí están los
  nombres, rangos y posiciones de muesca.
- FACT: soltar el freno puede necesitar varias líneas (ICE T, V2 de LO_QUE_SABEMOS).

## Qué hay que medir

1. Con la 323, el Acela y el ICE T: volcado de la DLL (`catalogo_dll`) y del blueprint (`blueprint`).
   ¿Salen los mismos nombres? ¿Salen las muescas (valor y nombre: B1, B2, «Initial», «Lap»)?
2. Comparar con `profiles/class323.json`, `acelaexpressexpert.json` e `icet.json`: qué saca la
   herramienta y qué no.
3. Qué mando es «el freno de servicio» y cuál «la tracción» en cada uno, y cómo se reconoce sin
   `if` (tipo de freno de `TIPOS_DE_FRENOS.md`: combinado, separado, EP, aire).

## Salida

Herramienta `herramientas.tren <loco>` que genera `trenes/<id>/campos.json` y `muescas.json`
(borrador revisable), y la lista de lo que sigue haciendo falta medir a mano.
