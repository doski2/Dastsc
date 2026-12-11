# Bitácora de sesiones (planificación V5)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba.

---

## Siguiente — empezar por aquí

Primera sesión de lab **con juego** (Fase L). Todo se ejecuta desde `V5/`; las órdenes, solo con el
tren parado.

1. `powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo lab`. Sustituye
   el Lua de V4 por NexusLab y guarda una copia en `datos/plugin_respaldo/`. Para la prueba de R-02
   «¿carga el juego cualquier `.lua`?», usar antes `-Modo aparte`: si aparece
   `plugins\NexusLab_ciclo.txt` con V4 instalado, sí lo carga.
2. Abrir un escenario de la 323 en Cross City (por ejemplo «2. [323] Morning Rush Hour», que ya
   está analizado: empieza a 60 m de Four Oaks Platform 3).
3. En dos terminales: `uv run python -m nexus5.lab.captura --nota "323 Four Oaks"` y
   `uv run python -m nexus5.lab.panel` (abrir <http://127.0.0.1:8766>).
4. Parado: `uv run python -m nexus5.lab.dll --posicion` (catálogo, R-03) y
   `uv run python -m nexus5.lab.orden ThrottleAndBrake=-0.5` (eco y latencia, R-02). Repetir la
   captura con `--escritura rename` y con `--cada 1`.
5. Conducir a mano hasta 2 o 3 paradas, anotando la distancia del HUD a 1 000, 500, 200 y 50 m
   (R-01). Pasar una cadena de carteles (R-06) y hacer un tramo en deriva en subida y bajada (R-04).
6. Con el juego abierto: buscar `CurrentSave*` en la carpeta del escenario y en `Content\` (R-01,
   vía A).
7. `uv run python -m nexus5.lab.resumen datos\lab\<fichero>.jsonl` y apuntar las cifras en R-01,
   R-02, R-04 y R-06.
8. Volver a V4: `herramientas\lab_instalar.ps1 -Modo v4` (y `-Modo estado` para comprobarlo).

Sin juego queda: R-03 con el Acela y el ICE T (`blueprint --muescas`; ¿están sueltos o dentro de
un `.ap`?) y comparar con lo que saca `dll`.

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
