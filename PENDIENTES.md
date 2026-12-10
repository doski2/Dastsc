# Pendientes — depuración Nexus V4

**Última sesión:** 2026-12-10
**Referencia:** [docs/ANALISIS_FALLOS_Y_MEJORAS.md](docs/ANALISIS_FALLOS_Y_MEJORAS.md) (IDs F1…F25)
**Regla actual:** solo depurar, sin funcionalidades nuevas, hasta reorganizar el proyecto.

## Estado de tests (2026-12-10)

| Suite | Resultado |
| --- | --- |
| `backend` (unittest) | 212 OK (`npm run test:backend`) |
| `nexus-agent` (vitest) | 102 OK |
| `nexus-kernel` (vitest) | 48 OK |
| `Dastsc-V4` (vitest + jsdom) | 34 OK (`npm run test:v4`) |
| `tsc` Dastsc-V4 y nexus-agent | sin errores |

---

## Python 3.13 del sistema — reparado (2026-12-10)

`Lib\json\__init__.py` había sido sustituido el 10-mar-2026 00:32 por un stub de 17 líneas
(`json.loads(bytes)` fallaba). Era el único archivo alterado. Restaurado con el instalador
oficial 3.13.5 de la caché de Windows (firma PSF válida): hubo que borrar el stub antes del
`/repair` porque Windows Installer no sobrescribe archivos modificados. Contenido idéntico al de
CPython v3.13.5. Origen del stub: desconocido. `npm run test:backend` vuelve a pasar sin parches.

## Dependencias — auditadas (2026-12-10)

- npm: `npm audit` 0 (vite 7.3.8, vitest 5.1.2).
- Python: `pip-audit` 0 en el `.venv` tras actualizar fastapi 0.167, starlette 1.10, uvicorn 0.56,
  websockets 17.4, python-multipart 0.0.34, Pillow 13 y otros. Probado con el backend real
  (WebSocket de la UI, filtro de Origin) y el OCR sobre una captura guardada.
- Encontrados al probarlo: el `INIT` llegaba con `type` `TELEMETRY`/`HEARTBEAT` (heredado de
  `last_payload`), así que la UI no aplicaba el perfil ni `backendAutoActive` al conectar; y el
  403 por Origin ajeno llegaba como reset de conexión. Ambos corregidos.
- Pendiente menor: `mss.mss` está obsoleto en mss 10.2 (aviso, no error); el test client pide
  `httpx2` (solo tests).

---

## Hecho — 4.ª sesión 2026-12-10 (Organización)

- Backend movido de `Dastsc-V3/backend` a **`backend/`** (rutas relativas internas, `.bat`,
  `package.json`, `pyrightconfig.json`, scripts, reglas `.cursor`/`.codex` y docs actualizados).
  Probado arrancándolo: 112 perfiles, sidecar activo, escucha en 127.0.0.1.
- `Dastsc-V3/` eliminado: sus README/plan/roadmap en `docs/historico/`; fuera el workspace y los
  scripts `dev:v3`/`build:v3`.
- Fuera de git (siguen en disco, en `.gitignore`): `Dastsc-V4/dist/`, `.vs/`,
  `.project_explorer/`.
- `.codex/` y `.cursor/` versionados.
- Borrados `Iniciar_Nexus_V3.bat` y `check-addrs-out.txt`; POC en `scripts/poc/`.
- Quitado el enlace "Pilot (V3)" de la UI y los orígenes 5173/5174 del backend (solo 5175).
- `scripts/debug/pre-vuelo-tests.bat` arrancaba en `scripts/` en vez de la raíz: corregido.
- README de la raíz rehecho (tenía los bloques de estructura y desarrollo vacíos).

## Hecho — 3.ª sesión 2026-12-10 (Fase 4)

- **F10** Quitado `isConnected: true` fijo del `INIT` (y su lectura en `useAgent`): la UI ya se
  marca conectada en `ws.onopen`/`onclose`.
- **F19** `tick.ts`: los `planBrakeFor*` se calculan como mucho una vez por tick (caché perezosa
  compartida entre `resolveActiveBrakePlan` y `pickHeadline`). Las funciones son puras y nadie
  muta el plan; golden tests iguales.
- **F20** `Dastsc-V4/src/lib/backendUrl.ts`: una sola URL del backend (`VITE_NEXUS_API`, por
  defecto `http://localhost:8000`), también para el WebSocket. `TELEMETRY_WS_URL` del kernel
  sigue exportado pero V4 ya no lo usa.
- **F21b** Docs `FLUJO_DIRECTO_V4.md` y `FLUJO_FRENOS_V4.md` apuntan a `AUTO_APPLY_RETRY_MS`
  (TS) en vez de la constante Python que ya no existe.
- **F22** Tope de 1 MiB por línea NDJSON en el sidecar (responde `line_too_long`, sin
  desincronizarse) y en `agent_sidecar.py` (no envía).
- **F24** No era un fallo: el agente **cierra y envía** la frenada a los 240 s (no la descarta),
  así que llegan eventos de 240 s y pico (hay uno de 241,9 s). Los 300 s del backend son margen;
  bajar a 240 los perdería. Documentado en ambos sitios.
- Test de integración Python ↔ `backend-sidecar.ts` real (`tests/test_agent_sidecar.py`:
  reset/config/tick/should_dispatch y línea gigante).
- Entorno de tests en Dastsc-V4 (vitest + jsdom + @testing-library/react; `npm run test:v4`) y
  tests de `useAutoCommand` (17), `useBrakeLearning` (7) y `useAgent` (10, con WebSocket falso).
  Comprobado que detectan una regla F18 rota a propósito.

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

Hecha.

### Organización

Hecha. `backend/data/` (frenadas aprendidas, `scenarios.db` sin uso) y `backend/ocr_debug*.png`
ya no se versionan: siguen en disco y en `.gitignore`. Ojo: las frenadas aprendidas solo viven en
este PC; si quieres copia, haz backup de `backend/data/brake_events.json`.

### Pruebas en el simulador

- [ ] AUTO → SUGGEST en plena frenada (F7).
- [ ] Recargar la UI con TSC frenando (F23).
- [ ] Autodetección de tren igual que antes (F15).
- [ ] Arrancar con `Iniciar_Nexus_V4.bat` (backend ya en `backend/`).

## Cómo retomar

```bash
npm run test:agent && npm run test:kernel && npm run test:v4
npm run test:backend
cd Dastsc-V4 && npx tsc --noEmit
```
