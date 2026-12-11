# Bitácora de sesiones (planificación V5)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba.

---

## Siguiente — empezar por aquí

1. **Leer** [LO_QUE_SABEMOS.md](LO_QUE_SABEMOS.md) (10 min) y contestar [PREGUNTAS.md](PREGUNTAS.md)
   § A, B y C. Vale «ok a todas» o «ok salvo…».
2. Con A.1 y C.1 contestadas, pasar 0001 y 0002 a `Aceptada`.
3. **Sin juego** (se puede empezar ya): R-05 (limpiar `brake_events.json` y ver qué logs hay), R-03
   (`serz.exe` sobre el blueprint de la 323) y R-01 punto 4 (de dónde sale `scenarios.db`).
4. **Con juego**, cuando esté el plugin de lab: la primera sesión de la Fase L en Cross City.

Ojo: en `RailWorks\plugins\` sigue `NexusApplyCommands.flag` de la sesión de V4 del 2026-12-11. Si
los mandos no responden al jugador sin Nexus abierto, borrarlo (el Lua lo purga al cargar un
escenario nuevo).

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
