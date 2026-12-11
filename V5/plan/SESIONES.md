# Bitácora de sesiones (planificación V5)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba.

---

## Siguiente — empezar por aquí

NexusLab ya funciona en el juego (build `20261212b`). Todo se ejecuta desde `V5/` (`cd V5`: si no,
`uv run` no encuentra `nexus5`); las órdenes, solo con el tren parado.

1. `herramientas\lab_instalar.ps1 -Modo estado`. Si pone V4, `-Modo lab`, y cargar el escenario.
2. `uv run python -m nexus5.lab.captura --nota "..."` y `uv run python -m nexus5.lab.panel`.
3. Pendiente de R-02: captura con `--escritura rename`, captura con `--sin-raildriver` (¿hace falta
   la DLL conectada?), muescas (mandar un valor entre B1 y B2 parado) y el modo `aparte`.
4. Conducir a mano 2 o 3 paradas anotando la distancia del HUD (R-01), una cadena de carteles
   (R-06) y deriva en subida y bajada (R-04). Después, `resumen` sobre la captura.
5. Con el juego abierto: buscar `CurrentSave*` (R-01, vía A).
6. Volver a V4: `-Modo v4`.

---

## 2026-12-12 (3) — Primera sesión de lab con juego

Se instaló NexusLab en la 323 de «Morning Rush Hour» y no escribía nada. Con una sonda mínima
(`plugin/lab/NexusSonda.lua`) se encontró la causa y salieron cuatro hechos nuevos (J4 corregido,
J23–J26):

- El juego llama a **`getdata()`**, no a `Update` (el `Update` de V4 es código muerto).
- Corre **una copia del plugin por vehículo** (41); solo debe escribir la que tiene la llave.
- Los números del Lua son **float32**: el `seq` de las órdenes tiene que ser < 2²⁴.
- El juego no se pausa al perder el foco.

Además, con NexusLab funcionando: 10 ciclos por segundo de juego a 1 ms por ciclo, órdenes con
eco en 52–79 ms, `getFarPosition` y `GetNextStation` dan `nil`, 5 carteles y 4 señales por ciclo, y
la DLL ve 96 mandos más la latitud y longitud. Cambios en el código: entrada `getdata`, escribir
solo con llave, `seq` pequeño, y la captura conecta `RailDriver64.dll` como V4.

**No hecho:** conducir entre paradas (R-01, R-04, R-06), `rename`, muescas, modo `aparte` y la
prueba sin la DLL conectada.

---

## 2026-12-11 (2) — Fase 0 cerrada; herramientas de la Fase L (sin juego)

El usuario respondió «ok a todas las preguntas, empieza con la fase L».

**Hecho:**

- Fase 0: ADR 0001 y 0002 aceptadas, y nueva [0003](decisiones/0003-cierre-de-la-fase-0.md) con
  las respuestas A.1–G.2.
- C.3 en V4 (excepción aceptada): la rotación de logs pasa a 200 sesiones (la UI lista 20). Se
  apartaron las 106 frenadas de prueba de `brake_events.json` (quedan 285; hay copia). Los 213 tests
  del backend pasan.
- Historia de R-01 recuperada de git: V3 ya tuvo `scenario_index.py`, que leía `Tracks.bin` con
  serz y adivinaba el tile por la entidad más cercana. Se actualizaron J9, J10, J20 y J22.
- Plugin `plugin/lab/NexusLab.lua` (contrato `lab-1`, pasa `luac -p`) y el instalador
  `herramientas/lab_instalar.ps1`.
- Paquete `nexus5.lab`: contrato, rutas, captura, orden, posición (seguidor de tile), resumen,
  escenario, dll, blueprint, frenadas_v4 y panel. Pasan ruff, pyright estricto y 30 tests (el
  plugin se prueba con lupa y un `Call` falso).
- **R-01:** en «Morning Rush Hour» la posición inicial del escenario (`cFarMatrix`) cae a 60 m del
  marcador de Four Oaks Platform 3 de `scenarios.db`. Escenario y ruta usan las mismas coordenadas,
  así que se puede seguir el tile desde el inicio sin adivinarlo.
- **R-03:** el blueprint del motor de la 323 trae las muescas con su valor (`ThrottleAndBrake`:
  Brake 3 = −0,75 … Power 4 = 1). El juego usa `Simulation\t\Class 323 Engine Simulation.bin`, y
  el `.xml` suelto de `Simulation\` (de junio de 2026) **no** coincide con él.
- Con el juego cerrado no hay ningún `CurrentSave` en disco. El `.flag` huérfano de V4 ya no está en
  `plugins\`.

**No hecho:** todo lo que necesita el juego (lista de arriba). Nada confirmado en git.

---

## 2026-12-11 (1) — Borrador del plan V5 (sin juego)

Petición del usuario: rediseñar el proyecto desde cero, como se hizo en TSW6 V3, con lo que ya
sabemos, y dejar el plan y lo que hay que investigar.

**Hecho:**

- Revisados el plan de TSW6 V3 (`plan/`, ADR 0001–0012, fases L–7, arquitectura, mantenimiento) y
  V4 entero (docs, análisis F1–F25, pendientes P0–P3, Lua v12, perfiles, datos).
- Analizado el log de la sesión de hoy (`logs/nexus-v4/session_2026-12-11_22-07-07.json`,
  Washington–Baltimore, AUTO, 14 min): 303 mandos (120 «Mantener freno en andén» cada 0,5 s, 131
  «Aplicar B3»), distancia a la parada en −1 tras Baltimore, AWS a 120 mph, tick inicial con datos
  de prueba y `session_start`/`session_end` duplicados.
- Comprobado con `RailWorks\luac.exe`: el Lua del juego es **5.0.2** y no acepta `%` ni `#`; el
  script de V4 pasa `luac -p`.
- Encontrado `backend/data/scenarios.db`: 512 escenarios, 1 457 paradas (113 con posición en el
  mundo) y 234 entidades de ruta, sin código que la use.
- Escritos: `V5/README.md` y `V5/plan/` (README, LO_QUE_SABEMOS, PREGUNTAS A–G, PLAN_DE_TRABAJO
  fases 0–7, ADR 0001 y 0002 propuestos, investigaciones R-01–R-08, ideas, documentación).

**No hecho:** nada de código; V4 sin tocar. Nada confirmado en git (a decidir por el usuario).
