# Pendientes — depuración Nexus V4

**Última sesión:** 2026-12-10
**Referencia:** [docs/ANALISIS_FALLOS_Y_MEJORAS.md](docs/ANALISIS_FALLOS_Y_MEJORAS.md) (IDs F1…F25)
**Regla:** solo depurar, sin funcionalidades nuevas, hasta reorganizar el proyecto. La
reorganización ya está hecha (2026-12-10): falta decidir si se levanta la regla.

## Estado actual

Fases 1–4 del análisis, organización, reparación de Python y auditoría de dependencias: hechas,
confirmadas y subidas a `origin/main` (último cambio de código: `ae81db3`). Solo quedan las pruebas en el
simulador.

| Suite | Resultado |
| --- | --- |
| `backend` (unittest) | 214 OK (`npm run test:backend`; también con `-W error::DeprecationWarning`) |
| `nexus-agent` (vitest 5) | 102 OK |
| `nexus-kernel` (vitest 5) | 48 OK |
| `Dastsc-V4` (vitest 5 + jsdom) | 34 OK (`npm run test:v4`) |
| `tsc` Dastsc-V4, nexus-agent, nexus-kernel | sin errores |
| `npm audit` / `pip-audit` (`.venv`) | 0 vulnerabilidades |

## Pendiente

### Pruebas en el simulador

- [ ] Arrancar con `Iniciar_Nexus_V4.bat` (backend ya en `backend/`, solo mata los procesos de
      los puertos 8000/5175).
- [ ] Al conectar, la UI muestra el perfil activo y el estado de AUTO del backend (arreglo del
      `INIT`).
- [ ] AUTO → SUGGEST en plena frenada: no quedan `SendCommand.txt` ni flag huérfanos (F7).
- [ ] Recargar la UI con TSC frenando: AUTO vuelve a mandar el freno (F23).
- [ ] Autodetección de tren igual que antes: perfil, `LocoName`, velocidad de rueda (F15).

### Decisiones

- [x] ¿Se levanta la regla de "solo depurar"? **No** (2026-12-11, aceptado): V4 queda congelado
      como oráculo y lo nuevo va a **Nexus V5** (Fase L en curso; empezar por
      [V5/plan/SESIONES.md](V5/plan/SESIONES.md)).
- [x] V5 PREGUNTAS § C.3: rotación de logs a 200 (la UI lista 20) y 106 frenadas de prueba
      apartadas de `brake_events.json` (quedan 285; copia en `backend/data/`).
- [x] C.3, resto: los tests no escriben en `brake_events.json` (comprobado: 285 antes y después
      de los 213 tests).

### Hallazgos del log del 2026-12-11 (Washington–Baltimore, AUTO, `f7_expert`) — sin tocar código

- [ ] **Mandos repetidos:** 303 mandos en 11 min; «Mantener freno en andén» cada 0,5 s (120) y
      «Aplicar B3» 131 veces. El reassert de 500 ms no para.
- [ ] **Sin distancia a la parada** (`-1`) todo el trayecto tras Baltimore: solo hubo
      `initial_anchor` de 32 m en el andén.
- [ ] **Log:** el primer `tick_change` trae datos de prueba (Class 323, «Ashford», 67 mph);
      `session_start` y `session_end` duplicados.
- [ ] **`NexusApplyCommands.flag`** seguía en `RailWorks\plugins\` tras cerrar (comprobar F7). Ya
      no está (2026-12-11), pero falta saber por qué se quedó.
- [ ] **`brake_events.json` no guarda nada desde el 2026-08-17.** El aprendizaje solo se activa
      con `isFullTrainProfile` (`useAgent.ts:119`); ver si es eso u otra cosa.

### Freno del Acela (2026-12-12, medido con NexusLab; V5 R-07)

- [x] **Perfil:** fuera las muescas 60 % y 80 %. 0,8 es «Handle Off» (ni frena ni recarga) y pasar de
      0,4 a 0,6 sube la tubería y suelta el freno. AUTO podía elegir 80 %, y 60 % era su muesca moderada.
- [ ] Probar AUTO con el Acela en el simulador: solo debe mandar 20 % y 40 %.
- [ ] Sin tocar: bajar de 40 % a 20 % también suelta el freno del todo hasta recargar en 0. Ver si
      AUTO lo hace.
- [ ] Sin tocar: el plan cuenta el 99 % (emergencia) como muesca de servicio, pero luego no lo
      manda. Y el asistente de captura sigue pidiendo 60 % y 80 % en este tren.

### P42DC (2026-12-12, visto con NexusLab; V5 R-02)

- [ ] V4 no recibirá datos con la P42DC: el script de la locomotora falla en cada fotograma y el juego no
      llega a llamar al plugin (V5 J37). En NexusLab se arregla envolviendo `previous_update` con `pcall`
      (`Lab_proteger`); falta llevarlo al Lua de V4 y probarlo.

### A tener en cuenta

- Las frenadas aprendidas (`backend/data/brake_events.json`) ya no están en git: solo viven en
  este PC. Hacer copia de seguridad si se quieren conservar.
- Dependabot puede tardar en cerrar las alertas antiguas de GitHub (eran de
  `Dastsc-V3/package-lock.json` y de versiones ya sustituidas).
- Origen del stub de `json` de marzo: desconocido (copia en el scratchpad de la sesión, temporal).

## Cómo retomar

```bash
pip install -r backend/requirements-dev.txt   # en el .venv, si hace falta
npm run test:agent && npm run test:kernel && npm run test:v4
npm run test:backend
cd Dastsc-V4 && npx tsc --noEmit
```

---

## Hecho — 2026-12-10

### Commits del día

| Commit | Qué |
| --- | --- |
| `da11898` | Fase 1: tests colgados, perfiles (F1/F2), sidecar (F4/F5), AUTO (F3, F9, F11, F14, F16, F18) |
| `db23306` | Fases 2 y 3: IPC y robustez (F6, F7, F12, F13, F23, F25), seguridad (F8, F15, F17) |
| `7e954e5` | Fase 4: F10, F19, F20, F21b, F22, F24 + test de integración del sidecar |
| `d2a18b8` | Entorno de tests en Dastsc-V4 y tests de `useAutoCommand`, `useBrakeLearning`, `useAgent` |
| `472c940` | Organización: fuera artefactos generados, limpieza de la raíz |
| `434bad5` | Organización: backend a `backend/`, retirada de `Dastsc-V3` |
| `513887a` | Datos locales del backend fuera de git |
| `276774f` | `npm audit fix` (vite 7.3.8, nanoid, source-map-js) |
| `51998e1` | vitest 5 y quitado el tope inseguro `starlette<0.39` |
| `792a8d9` | Python 3.13 del sistema reparado |
| `36931d2` | Dependencias Python sin vulnerabilidades + arreglos de `INIT` y 403 |
| `ae81db3` | Avisos de obsolescencia de `mss` y del TestClient |

### Dependencias y entorno

- **Python 3.13 del sistema reparado.** `Lib\json\__init__.py` había sido sustituido el
  10-mar-2026 00:32 por un stub de 17 líneas (`json.loads(bytes)` fallaba). Era el único archivo
  alterado. Restaurado con el instalador oficial 3.13.5 de la caché de Windows (firma PSF
  válida): hubo que borrar el stub antes del `/repair` porque Windows Installer no sobrescribe
  archivos modificados. Contenido idéntico al de CPython v3.13.5. Origen: desconocido.
- **npm:** `npm audit` 0. vite 7.3.8; vitest 3 → 5.1.2 en los tres paquetes (cerraba dos
  críticas de `tinypool` y `@vitest/mocker`). Tests, tsc y build sin cambios; comprobado que los
  tests de V4 siguen detectando una regla F18 rota a propósito.
- **Python:** `pip-audit` 0 en el `.venv` tras actualizar fastapi 0.167, starlette 1.10,
  uvicorn 0.56, websockets 17.4, python-multipart 0.0.34, Pillow 13 (y anyio, certifi, idna,
  pytest, pygments, python-dotenv). `requirements.txt` con esos mínimos (antes un tope
  `starlette<0.39` forzaba versiones con CVE en instalaciones nuevas). Probado con el backend real
  (WebSocket de la UI, filtro de Origin) y el OCR sobre una captura guardada.
- **Fallos encontrados al probarlo, corregidos:** el `INIT` llegaba con `type`
  `TELEMETRY`/`HEARTBEAT` (heredado de `last_payload`), así que la UI no aplicaba el perfil ni
  `backendAutoActive` al conectar; y el 403 por Origin ajeno llegaba como reset de conexión.
- **Avisos de obsolescencia:** `mss.mss()` → `mss.MSS()`; `httpx2` instalado para el TestClient
  (revisado: autor de httpx, repo de pydantic, sin vulnerabilidades). Nuevo
  `backend/requirements-dev.txt` (httpx2, pytest).

### Organización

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

### Fase 4 — mantenimiento y docs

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

### Fases 2 y 3 — IPC, robustez y seguridad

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

### Fase 1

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
