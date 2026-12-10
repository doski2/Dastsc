# Análisis de fallos y mejoras — Nexus V4

**Fecha:** 2026-10-13
**Alcance:** `Dastsc-V4/src` (hooks, lib, components), `nexus-kernel/src`, `nexus-agent/src` y
`scripts/`, `Dastsc-V3/backend` (main.py, core/*.py, tests), `lua/Railworks_GetData_Script.lua`.
**Excluido:** `Dastsc-V3/src` (retirado).

**Estado de tests al cierre del análisis (FACT, ejecutados):**

| Suite                                 | Resultado   |
| ------------------------------------- | ----------- |
| `Dastsc-V3/backend` (pytest/unittest) | 181 OK      |
| `nexus-agent` (vitest)                | 102 OK      |
| `nexus-kernel` (vitest)               | 48 OK       |

Los tests pasan; los hallazgos de abajo son **huecos de cobertura y fallos de diseño no detectados
por esos tests**.

**Leyenda:**

- Severidad: 🔴 crítica · 🟠 alta · 🟡 media · 🔵 baja
- Evidencia: **FACT** = verificado leyendo el código · **INFERENCE** = razonamiento, pendiente de

  reproducir en sim/log

---

## Resumen ejecutivo

| #   | Hallazgo                                                                              | Sev.   | Evidencia        | Área                 |
| --- | ------------------------------------------------------------------------------------- | ------ | ---------------- | -------------------- |
| F1  | `SELECT_PROFILE` no resuelve perfil enriquecido (AUTO deja `null`)                    | 🟠     | FACT             | Backend perfiles     |
| F2  | `GET /api/profiles/{id}` devuelve JSON sin herencia ni `runtime`                      | 🟠     | FACT             | Backend perfiles     |
| F3  | Brake learning no avanza por tiempo sin cambio de velocidad                           | 🟠     | FACT             | UI learning          |
| F4  | Sidecar: `stderr=PIPE` sin drenar → posible bloqueo                                   | 🟠     | FACT + INFERENCE | Sidecar              |
| F5  | Race en `AgentSidecar.start()` sin lock                                               | 🟠     | FACT + INFERENCE | Sidecar              |
| F6  | Lectura de `GetData.txt` puede ver escritura parcial                                  | 🟠     | FACT             | IPC                  |
| F7  | Escrituras concurrentes a `SendCommand.txt` (AUTO + manual) sin serialización         | 🟠     | INFERENCE        | IPC / comandos       |
| F8  | WebSocket en `0.0.0.0` sin autenticación en comandos                                  | 🟠     | FACT             | Seguridad            |
| F9  | Latch `speedLimitCoast` no se resetea en sidecar `reset`                              | 🟡     | FACT             | Agente               |
| F10 | INIT envía `isConnected: true` siempre (ambiguo)                                      | 🟡     | FACT             | Backend/UI           |
| F11 | `sidecar config` marca key aunque falle                                               | 🟡     | FACT             | Backend AUTO         |
| F12 | `_safe_send` traga errores; clientes muertos no se eliminan                           | 🟡     | FACT             | Backend WS           |
| F13 | `SESSION_EVENTS` sin límite → crecimiento del JSON de sesión                          | 🟡     | FACT             | Backend sesiones     |
| F14 | `brake_events.json` read-modify-write sin lock                                        | 🟡     | FACT             | Backend persistencia |
| F15 | Llamadas RailDriver (ctypes) en path async                                            | 🟡     | FACT             | Backend async        |
| F16 | `purge_lua_commands` ignora errores de `os.remove`                                    | 🟡     | FACT             | IPC                  |
| F17 | Rutas de GetData hardcodeadas a Steam                                                 | 🟡     | FACT             | Operativo            |
| F18 | `useAutoCommand` hace fallback ante cualquier ACK fallido                             | 🟡     | FACT             | UI AUTO              |
| F19 | `planBrake*` ejecutado dos veces en `tick.ts`                                         | 🔵     | FACT             | Rendimiento          |
| F20 | `localhost:8000` hardcodeado en varios módulos                                        | 🔵     | FACT             | Mantenibilidad       |
| F21 | Docs citan `AUTO_APPLY_RETRY_S` en Python (ya no existe)                              | 🔵     | FACT             | Documentación        |
| F22 | Sidecar sin límite de tamaño de línea NDJSON                                          | 🔵     | INFERENCE        | Sidecar              |
| F23 | Dedup AUTO no se resetea al reconectar WS                                             | 🔵     | INFERENCE        | Backend AUTO         |
| F24 | `brake_log` 240 s (agente) vs 300 s (backend)                                         | 🔵     | FACT             | Consistencia         |
| F25 | `_GAME_LINK_STALE_S` y lectura vacía pueden marcar `gameLinked: false` con sim activo | 🔵     | INFERENCE        | Telemetría           |

---

## Detalle — Backend perfiles

### F1 🟠 `SELECT_PROFILE` no usa resolución enriquecida — FACT

`Dastsc-V3/backend/main.py` ~L406–412:

```python
```

- Para `profile_id == "AUTO"`, `manual_profile` es `None`, así que `current_profile` queda vacío

  hasta el siguiente `sync_auto_profile`.

- No pasa por `resolve_active_profile` ni por la cadena `extends` / `runtime.profile_completeness`.
- Consecuencia: la UI y el sidecar pueden recibir un perfil sin muescas heredadas (ver F2 y el hueco

  de tests).

**Recomendación:** tras cualquier cambio de perfil, usar la misma ruta que `sync_auto_profile`
(resolución + enriquecimiento + completeness) y nunca difundir `null` como perfil activo en AUTO.

### F2 🟠 `GET /api/profiles/{id}` sin enriquecimiento — FACT

`main.py` ~L858–863 devuelve `get_by_id` directo. El path de sincronización sí aplica
`resolve_profile_chain` y `enrich_profile`.

**Recomendación:** factorizar un único `load_enriched_profile(id)` y usarlo en REST, WS y sync.

### F16 🟡 `purge_lua_commands` silencia errores — FACT

`core/command_bus.py` ~L64–69: si `os.remove` falla con `OSError`, se hace `pass`. El flag de
comandos queda activo y Lua puede seguir aplicando comandos Nexus aunque se haya pedido purgar.

**Recomendación:** loguear a nivel warning y devolver `ok: False` al llamador; reintentar o informar
a la UI.

### F14 🟡 `brake_events.json` sin lock — FACT

`core/brake_log.py` ~L87–91: `_load()` → `append` → `_save()` sin exclusión. Dos `POST
/api/brake/event` concurrentes pueden perder eventos o corromper el JSON.

**Recomendación:** `threading.Lock` alrededor del ciclo completo, o escritura atómica (tmp +
`os.replace`) con lock.

### F12 🟡 WebSocket: errores tragados y clientes muertos — FACT

`main.py` ~L392–402: `broadcast` crea una tarea por cliente y `_safe_send` hace `except: pass`. Un
cliente caído permanece en `active_connections` hasta que termine su bucle de recepción.

**Recomendación:** quitar el cliente de la lista en la excepción de envío; limitar concurrencia o
usar una cola por cliente.

### F13 🟡 `SESSION_EVENTS` sin tope — FACT

`main.py` ~L509–522 y `core/session_log.py` ~L165–175: `events.extend(...)` sin máximo por sesión ni
por lote. Un cliente (o un bucle de UI defectuoso) puede inflar el JSON indefinidamente. Ya existe
un problema de tamaño documentado (P2.7 en `PENDIENTES_V4.md`).

**Recomendación:** tope por sesión con rotación/compactación y validación de tamaño de lote.

### F15 🟡 RailDriver en el event loop — FACT

`main.py` ~L534–541 `sync_auto_profile` llama `rd.snapshot()` (ctypes) desde un contexto async que
se ejecuta en el bucle de telemetría (~100 Hz). Puede retrasar heartbeats y lectura de GetData.

**Recomendación:** `asyncio.to_thread` para las llamadas RailDriver, o ejecutar el sync a menor
frecuencia.

### F17 🟡 Rutas de GetData fijas — FACT

`main.py` ~L36–39 usa rutas bajo `C:\Program Files (x86)\Steam\...`. Una instalación distinta deja
AUTO sin canal de comandos (`send_command_path_unavailable`) sin un error claro en la UI.

**Recomendación:** variable de entorno `NEXUS_RAILWORKS_DIR` con fallback, y mensaje de diagnóstico
explícito.

---

## Detalle — Sidecar y agente

### F4 🟠 `stderr` del sidecar sin drenar — FACT (bloqueo: INFERENCE)

`core/agent_sidecar.py` ~L44–52: `stderr=subprocess.PIPE` y solo se lee en la rama de stdout vacío
(~L90). Si Node escribe suficiente en stderr, el proceso puede bloquearse en la escritura y
`readline()` quedar colgado dentro del lock.

**Recomendación:** `stderr=subprocess.DEVNULL` o un hilo lector que vuelque a `logger.debug`.

### F5 🟠 Race en `start()` — FACT (impacto: INFERENCE)

`start()` (~L33) no toma `_lock`, pero `request()` puede llamarlo desde el thread pool
(`asyncio.to_thread`). Dos hilos pueden arrancar dos procesos Node y desincronizar stdin/stdout.

**Recomendación:** mover la comprobación y creación de `_proc` dentro de `_lock`.

### F9 🟡 Latch `speedLimitCoast` no se resetea — FACT

`nexus-agent/src/command/commandBus.ts` ~L126–130 define `resetSpeedLimitCoastLatch()`, pero
`scripts/backend-sidecar.ts` `handleReset()` solo llama `hub.reset()`. El latch puede sobrevivir a
un cambio SUGGEST → AUTO, afectando la lógica de coast en límites de velocidad.

**Recomendación:** llamar `resetSpeedLimitCoastLatch()` en `handleReset()` y en cambio de perfil.

### F11 🟡 Config del sidecar marca key aunque falle — FACT

`core/auto_loop.py` ~L94–99: `_sidecar_config_key` se asigna sin mirar la respuesta. Un `{ok:
false}` deja el hub con perfil/gradiente equivocados hasta que cambie la key.

**Recomendación:** asignar la key solo si `response.get("ok")`.

### F22 🔵 Sin límite de línea NDJSON — INFERENCE

`backend-sidecar.ts` ~L139–145 parsea cada línea sin tope. Un tick muy grande (perfil completo +
telemetría en cada frame) consume memoria/CPU. Bajo riesgo en uso normal.

**Recomendación:** tope de bytes por línea y rechazo con error.

---

## Detalle — IPC (Lua ↔ backend)

### F6 🟠 Lectura parcial de GetData — FACT

Lua reescribe `plugins/GetData.txt` con `io.open(..., "w")` + `write` (no es atómico). El backend
detecta cambio por `mtime` y lee una línea (`main.py` ~L631–638). Si lee durante la escritura, puede
obtener una línea truncada → `parse_telemetry_line` produce campos incorrectos o vacíos.

**Impacto:** ticks erróneos a WS, OCR y AUTO durante unos ms; con AUTO activo puede generar un
frenado con datos corruptos (aunque el kernel y el agente tienen guardas de rango).

**Recomendación:** (a) en backend, validar que la línea termine en el formato esperado y reintentar
la lectura si no; o (b) en Lua, escribir a `GetData.tmp` y renombrar (el rename es atómico en NTFS).

### F7 🟠 Escrituras concurrentes a SendCommand — INFERENCE

`command_bus.write_send_command` usa escritura atómica por archivo (tmp + `os.replace`), pero no hay
un lock entre escritores. AUTO (vía `auto_loop`) y el comando manual (`COMMAND` WS) pueden escribir
casi a la vez; el último gana y el otro se pierde antes de que Lua lo lea.

**Recomendación:** lock de proceso (`threading.Lock`) alrededor de `dispatch_command` y de la purga;
comprobar que AUTO y manual no compiten (AUTO ya bloquea `COMMAND`, así que el riesgo real es menor
— verificar en sim).

### F25 🔵 Falsos `gameLinked: false` — INFERENCE

`_GAME_LINK_STALE_S` = 4 s. Si Lua trunca el archivo y el backend lee vacío (`if line:` no avanza
`last_game_telemetry_at`), la UI puede mostrar sim desconectado durante un tick con sim activo.

**Recomendación:** reproducir con log de sesión; considerar histéresis (2 lecturas vacías
consecutivas antes de marcar desconexión).

---

## Detalle — Seguridad

### F8 🟠 WebSocket expuesto en `0.0.0.0` — FACT

`main.py` ~L970–974: `uvicorn.run(..., host="0.0.0.0", port=8000)`. Cualquier equipo en la red local
puede conectarse a `/ws/telemetry` y enviar `COMMAND` (cuando AUTO está apagado) o `SET_POLICY`,
`SELECT_PROFILE`, etc., sin autenticación.

**Impacto:** un tercero en la misma red podría emitir comandos de control del tren.

**Recomendación:** por defecto `host="127.0.0.1"`; si hace falta LAN, token compartido en el
handshake WS y en `POST /api/brake/event`.

### F22b 🔵 `POST /api/brake/event` sin autenticación — FACT

Mismo riesgo que F8, de menor impacto (solo escribe estadísticas).

---

## Detalle — UI (V4)

### F3 🟠 Brake learning sin reloj propio — FACT

`Dastsc-V4/src/hooks/useBrakeLearning.ts` ~L49–73: el efecto depende de `speedMs`, `tripDistanceM`,
`brake.combined`, `brake.position`. `tickBrakeLearning` decide confirmación (`CONFIRM_SECS` 1.5 s) y
liberación (`RELEASE_SECS` 3 s) con `Date.now()`, pero si la velocidad y los frenos no cambian el
efecto no se ejecuta de nuevo. Un evento puede no confirmarse o no cerrarse hasta el siguiente
cambio de snapshot.

**Impacto:** eventos de frenado pueden no enviarse, o enviarse tarde, en tramos estables (p. ej.
velocidad constante con freno aplicado).

**Recomendación:** `setInterval` (~250 ms) mientras `activeEvent` exista, o reevaluar en cada tick
del backend (`AGENT_TICK` como reloj).

### F18 🟡 Fallback AUTO ante cualquier ACK fallido — FACT

`Dastsc-V4/src/hooks/useAutoCommand.ts` ~L41–44: cualquier `lastAck` con `ok: false` en AUTO dispara
`onFallback()`, incluidos ACK de otros comandos no relacionados con frenado.

**Recomendación:** filtrar por tipo de comando de frenado y por origen (`AUTO_COMMAND_ACK`), y no
duplicar fallback si el backend ya lo hizo.

### F20 🔵 `localhost:8000` repetido — FACT

Presente en `profileBrake.ts`, `sessionDiagnostic.ts`, `useManualOcrCapture.ts`,
`brakeLearningUtils.ts` y `telemetry WS` en `nexus-kernel`. Cambiar de puerto o host exige tocar
varios archivos.

**Recomendación:** una sola constante de configuración (`import.meta.env.VITE_NEXUS_API`).

---

## Detalle — Rendimiento

### F19 🔵 Planificación duplicada en `tick.ts` — FACT

`nexus-agent/src/tick.ts`: `resolveActiveBrakePlan` (~L113–159) llama
`planBrakeForLimit/Station/Signal`, y `pickHeadline` (~L200–256) vuelve a llamarlas. Coste extra por
tick (~100 Hz en AUTO backend).

**Recomendación:** reutilizar el plan seleccionado para el titular.

### F21 🔵 Auto tick en thread pool a cada cambio de GetData — INFERENCE

`main.py` ~L737–744 ejecuta `process_telemetry` con `asyncio.to_thread` en cada lectura nueva. Con
la lectura a ~100 Hz la cola de hilos puede acumularse. Coalescer o limitar a la tasa del simulador.

---

## Detalle — Consistencia y documentación

### F10 🟡 INIT con `isConnected` ambiguo — FACT

`main.py` ~L375–386 envía `"isConnected": True` siempre que el WebSocket está aceptado, aunque no
haya TSC enlazado. La UI (`useAgent.ts`) lo usa para estado de conexión, mientras
`gameLinked`/`HEARTBEAT` describen el juego.

**Recomendación:** renombrar a `backendConnected` o derivarlo de `gameLinked`; alinear con
`HEARTBEAT`.

### F21b 🔵 Documentación desactualizada — FACT

`docs/FLUJO_DIRECTO_V4.md` (~L131) y `docs/FLUJO_FRENOS_V4.md` citan `auto_loop.py` con
`AUTO_APPLY_RETRY_S`. Esas constantes ya no existen en Python: la lógica de dedup está en
`nexus-agent/src/command/autoCommandDispatch.ts` y se invoca vía sidecar (`should_dispatch`).

**Recomendación:** actualizar ambos documentos.

### F24 🔵 Duración máxima de frenado inconsistente — FACT

`nexus-agent/src/brake/brakeLearningSession.ts` usa `MAX_DURATION_SECS = 240`;
`Dastsc-V3/backend/core/brake_log.py` valida hasta 300 s. Un evento de 250 s se descarta en UI pero
el backend lo aceptaría si llegara.

**Recomendación:** una constante compartida o documentar la diferencia intencional.

### F23 🔵 Dedup AUTO no se resetea al reconectar — INFERENCE

`BackendAutoLoop` conserva `_last_sent_key` entre conexiones WS. Si la UI se reconecta con TSC
todavía frenando, la deduplicación puede suprimir un comando necesario.

**Recomendación:** resetear el estado de dedup cuando cambia la política o al conectar un cliente
nuevo.

---

## Huecos de test

| Área             | Hueco                                                                             | Prioridad   |
| ---------------- | --------------------------------------------------------------------------------- | ----------- |
| Perfiles backend | `SELECT_PROFILE` en AUTO y perfil enriquecido (F1)                                | alta        |
| Perfiles backend | `GET /api/profiles/{id}` con `extends` (F2)                                       | alta        |
| Learning UI      | Confirmación/liberación por tiempo sin cambio de snapshot (F3)                    | alta        |
| Sidecar          | Integración Python ↔ `backend-sidecar.ts` real (NDJSON, reset, `should_dispatch`) | media       |
| Sidecar          | Reset no limpia `speedLimitCoast` (F9)                                            | media       |
| IPC              | Lectura parcial de GetData (F6)                                                   | media       |
| IPC              | Escritura concurrente SendCommand (F7)                                            | media       |
| UI AUTO          | Fallback solo ante ACK de frenado (F18)                                           | media       |
| React            | `useBrakeLearning`, `useAutoCommand`, `useAgent` sin tests                        | media       |

---

## Plan de trabajo propuesto

#### Fase 1 — Correctitud de AUTO y perfiles (alta prioridad)

1. F1 + F2: pipeline único de perfil enriquecido (WS, REST, `SELECT_PROFILE`).
2. F3: reloj para brake learning.
3. F9 + F11: reset de latch y key de config del sidecar.
4. F4 + F5: sidecar (stderr y lock en `start`).

#### Fase 2 — IPC y robustez

5. F6: escritura atómica de GetData en Lua o validación en backend.
6. F7: lock de escritura en `command_bus`.
7. F14, F16: persistencia y purga con errores explícitos.
8. F12, F13: WS (desconexión de clientes muertos, tope de sesión).

#### Fase 3 — Seguridad y operativa

9. F8: bind a localhost por defecto + token opcional para LAN.
10. F17: ruta de RailWorks configurable.
11. F15: RailDriver fuera del event loop.

#### Fase 4 — Mantenibilidad y docs

12. F10, F18, F19, F20, F21b, F24: limpieza y consistencia.
13. Cerrar huecos de test listados arriba.

---

## Cómo validar cada hallazgo

Los tests unitarios pasan, así que estos hallazgos deben confirmarse con reproducción:

- **F6:** simular escritura de GetData mientras el backend lee (script que alterna `open("w")` y

  `readline`).

- **F4:** forzar warnings en `tsx` y observar si `readline` se bloquea.
- **F5:** dos hilos llamando `request()` con el sidecar apagado; contar procesos Node.
- **F7:** `dispatch_command` concurrente desde dos hilos; inspeccionar contenido final de

  SendCommand.

- **F3:** sesión con freno constante a velocidad fija; comprobar si aparece `brake_event` en

  `brake_events.json`.

- **F8:** escaneo de red desde otra máquina a `ws://<ip>:8000/ws/telemetry`.

No se ha modificado código en este análisis; solo documentación.
