# Pendientes — depuración Nexus V4

**Última sesión:** 2026-12-10
**Referencia:** [docs/ANALISIS_FALLOS_Y_MEJORAS.md](docs/ANALISIS_FALLOS_Y_MEJORAS.md) (IDs F1…F25)
**Regla actual:** solo depurar, sin funcionalidades nuevas, hasta reorganizar el proyecto.

## Estado de tests (2026-12-10)

| Suite | Resultado |
| --- | --- |
| `Dastsc-V3/backend` (unittest) | 208 OK con el runner que corrige `json` en memoria |
| `nexus-agent` (vitest) | 102 OK |
| `nexus-kernel` (vitest) | 48 OK |
| `tsc` Dastsc-V4 y nexus-agent | sin errores |

---

## ⚠️ Urgente (fuera del repo)

### Python 3.13 del sistema con `json` roto

`C:\Users\doski\AppData\Local\Programs\Python\Python313\Lib\json\__init__.py` fue sustituido
(10-mar-2026) por un stub de 17 líneas. `json.loads(b'{}')` falla con
`TypeError: cannot use a string pattern on a bytes-like object` y faltan funciones del módulo
original. Afecta al `.venv` del proyecto (usa ese Python base) y a cualquier librería que pase
`bytes` a `json.loads` (httpx, requests, `TestClient(...).json()`).

- **Acción:** reparar o reinstalar Python 3.13 (instalador → *Repair*) y volver a ejecutar
  `npm run test:backend`.
- Averiguar qué lo modificó en marzo.
- Mientras tanto, 3 tests de `test_main.py` fallan con `res.json()` por este motivo (no por el
  código). Para verificar se usó un runner que corrige `json.loads` solo en memoria.

---

## Hecho — 2.ª sesión 2026-12-10 (Fase 2)

- **F6 + F25** `GetData.txt`: solo se procesa una línea que termine en `|SimulationTime:<n>.<2
  decimales>` (Lua siempre la cierra así). Una lectura vacía o truncada no consume el `mtime`, se
  reintenta en el siguiente sondeo y no cuenta como telemetría; los heartbeats siguen saliendo.
  Con eso desaparece también el falso `gameLinked: false` por lecturas vacías (no hace falta
  histéresis aparte). No se tocó el Lua.
- **F7** `command_bus`: `RLock` común a escritura y purga + `still_allowed` evaluado dentro del
  lock. Si AUTO se desactiva mientras decide un mando, ya no lo escribe después de la purga
  (antes podía dejar `SendCommand.txt` + flag huérfanos que bloquean los mandos del jugador).
  El mando cancelado no genera ACK ni fallback.
- **F12** `_safe_send` quita de `active_connections` el cliente cuyo envío falla.
- **F13** `session_log`: tope de 2000 eventos por lote y 60 000 por sesión (~5,5 h a 3 ev/s); se
  descartan los más antiguos y se cuentan en `events_dropped`. No se rechaza el lote porque V4 lo
  reencolaría indefinidamente.
- **F23** `BackendAutoLoop.reset_dedup()` al conectar un cliente WS y al cambiar de política.
- **F8** Decidido: Nexus solo se usa en este PC (segunda pantalla). uvicorn escucha en
  `127.0.0.1`. Además, el WebSocket y los POST rechazan cualquier `Origin` que no sea la UI
  (el CORS no protege el WS: una web abierta en el navegador podía mandar `COMMAND` a
  localhost). Sin `Origin` (scripts, tests) se permite.
- `Iniciar_Nexus_V4.bat` ya no mata todos los `python.exe`/`uvicorn.exe`: solo los procesos que
  escuchan en 8000/5175, con sus hijos.
- **F17** Carpeta de RailWorks configurable con `NEXUS_RAILWORKS_DIR` (nuevo
  `core/tsc_paths.py`; afecta a `GetData.txt`, `SendCommand.txt` y `RailDriver64.dll`). Línea
  comentada de ejemplo en `Iniciar_Nexus_V4.bat`. `RAILDRIVER_DLL` sigue teniendo prioridad
  para la DLL. Los `*-poc.py` de la raíz no se tocaron.
- **F15** RailDriver (ctypes) fuera del event loop: `enrich_cab_telemetry` (cada tick) y
  `rd.snapshot()` (sync de perfil) van por `asyncio.to_thread`; `RailDriverClient` serializa las
  llamadas a la DLL con un lock. Probado el bucle con un `GetData.txt` falso: procesa las líneas
  completas y salta la truncada.
- Aclarado: el modo SUGGEST no es código viejo. Es el modo por defecto de V4 y el destino del
  fallback de AUTO (pestaña configuración → "Modo agente").

## Hecho — 1.ª sesión 2026-12-10

- **Tests del backend colgados:** `test_main.py` parcheaba `main.asyncio.create_task` (es el
  `asyncio` global) y bloqueaba el portal de anyio del `TestClient`. Además, el `lifespan`
  arrancaba el sidecar Node real y purgaba el `SendCommand.txt` real de Steam durante los tests.
  Se sustituyó por `_isolated_client()`.
- **F1** `SELECT_PROFILE` resuelve por el mismo pipeline que AUTO (herencia + enriquecimiento +
  completeness); en AUTO sin telemetría ya no difunde `null`.
- **F2** `GET /api/profiles/{id}` devuelve el perfil enriquecido (`ProfileManager.load_enriched`)
  y responde 404 si no existe (antes 200 + `{error}`, que la UI tomaba por un perfil).
- **F3** Brake learning con reloj propio (250 ms mientras haya evento activo).
- **F4** stderr del sidecar drenado en un hilo (ya no puede bloquear el pipe).
- **F5** `AgentSidecar.start()`/`request()` bajo el mismo lock (probado con 6 hilos: 1 proceso).
- **F9** `resetSpeedLimitCoastLatch()` en `reset` y `config` del sidecar.
- **F11** La key de config del sidecar solo se marca si la respuesta es `ok`.
- **F14** `brake_events.json`: lock + escritura atómica (antes, un JSON corrupto se leía como
  `[]` y el siguiente evento borraba todo el historial).
- **F16** `purge_lua_commands` registra un warning si no puede borrar.
- **F18** Fallback AUTO solo ante fallos de `COMMAND` enviados por la UI (el backend añade
  `requestType` a cada ACK). Además, un ACK fallido antiguo ya no tumba AUTO al activarlo.

---

## Pendiente

### Fase 2 — IPC y robustez

Hecha. Queda verificarla en el simulador (AUTO → SUGGEST en plena frenada; recargar la UI con
TSC frenando).

### Fase 3 — Seguridad y operativa

Hecha. Queda verificar en el simulador que la autodetección de tren (RailDriver) sigue igual.

### Fase 4 — Mantenimiento y docs

- [ ] **F10** `INIT.isConnected` siempre `true` → renombrar o derivar de `gameLinked`.
- [ ] **F19** `planBrake*` calculado dos veces por tick en `tick.ts`.
- [ ] **F20** `localhost:8000` repetido → una constante (`VITE_NEXUS_API`).
- [ ] **F21b** Docs que citan `AUTO_APPLY_RETRY_S` en Python (ya vive en
      `nexus-agent/src/command/autoCommandDispatch.ts`).
- [ ] **F22** Límite de tamaño de línea NDJSON en el sidecar.
- [ ] **F24** `MAX_DURATION_SECS` 240 s (agente) vs 300 s (backend).
- [ ] Tests React para `useBrakeLearning`, `useAutoCommand`, `useAgent` (no hay entorno de test en
      Dastsc-V4).
- [ ] Test de integración Python ↔ `backend-sidecar.ts` real.

### Organización (antes de seguir con funcionalidades)

- [ ] El backend sigue en `Dastsc-V3/backend` aunque sirve a V4; el frontend V3 ya está
      retirado. Decidir la estructura final de carpetas.
- [ ] Sacar del repo `dist/` compilado (se versionan bundles con hash).
- [ ] Decidir qué hacer con `.codex/` y `.cursor/` (sin versionar).

## Cómo retomar

```bash
npm run test:agent && npm run test:kernel
npm run test:backend          # requiere el Python reparado
cd Dastsc-V4 && npx tsc --noEmit
```
