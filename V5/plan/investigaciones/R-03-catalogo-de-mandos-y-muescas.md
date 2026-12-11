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

## Resultados sin juego (2026-12-11)

- `nexus5.lab.blueprint <Engine\*.bin> --muescas` saca de la 323 cada mando con su rango y sus
  muescas con nombre y valor: `ThrottleAndBrake` −1..1 (Emergency −1, Brake 3 −0,75, Brake 2 −0,5,
  Brake 1 −0,25, Off 0, Power 1–4 de 0,25 a 1), `Reverser`, `UserVirtualReverser` y
  `TrainBrakeControl` (Release 0, GraduatedSelfLap 0,001). El perfil de V4 `class323.json` no tiene
  esos valores.
- Con `--seguir` sigue el `EngineSimFile`. El juego usa `Simulation\t\Class 323 Engine
  Simulation.bin` (2021): `MaxPower` 750, tracción `MaxForce` 40, `MaxSpeed` 100,
  `MaxContinuousForce` 3510, freno dinámico 1100, `MaxForcePercentOfVehicleWeight` 150 y masa del
  motor 46. **Ojo:** el `.xml` suelto de `Simulation\` (fecha de junio de 2026, no lo puso el juego)
  dice otra cosa (35 / 91 / 4,5). Hay que fiarse solo del `.bin` al que apunta el blueprint.
- Falta: el Acela y el ICE T (¿sueltos o dentro de un `.ap`?) y comparar con `dll`.

## Salida

Herramienta `herramientas.tren <loco>` que genera `trenes/<id>/campos.json` y `muescas.json`
(borrador revisable), y la lista de lo que sigue haciendo falta medir a mano.
