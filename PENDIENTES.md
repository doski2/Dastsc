# Pendientes — depuración Nexus V4

**Última sesión:** 2026-12-10
**Referencia:** [docs/ANALISIS_FALLOS_Y_MEJORAS.md](docs/ANALISIS_FALLOS_Y_MEJORAS.md) (IDs F1…F25)
**Regla actual:** solo depurar, sin funcionalidades nuevas, hasta reorganizar el proyecto.

## Estado de tests (2026-12-10)

| Suite | Resultado |
| --- | --- |
| `Dastsc-V3/backend` (unittest) | 186 OK (antes se colgaba; ver abajo) |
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

## Hecho en esta sesión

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

- [ ] **F6** Lectura parcial de `GetData.txt`: escritura tmp + rename en Lua, o validar la línea
      en el backend.
- [ ] **F7** Lock en `command_bus.dispatch_command` + purga (AUTO vs manual).
- [ ] **F12** `_safe_send`: quitar clientes WS muertos de `active_connections`.
- [ ] **F13** Tope de `SESSION_EVENTS` por sesión y por lote.
- [ ] **F23** Resetear la dedup AUTO al conectar un cliente nuevo.
- [ ] **F25** Histéresis en `gameLinked` (2 lecturas vacías antes de marcar desconexión).

### Fase 3 — Seguridad y operativa (necesita decisión)

- [ ] **F8** uvicorn escucha en `0.0.0.0` sin autenticación: cualquiera en la LAN puede mandar
      `COMMAND`. **Decidir:** ¿se usa desde otro dispositivo (tablet/móvil)? Si no, pasar a
      `127.0.0.1`; si sí, añadir un token.
- [ ] **F17** Ruta de RailWorks configurable (`NEXUS_RAILWORKS_DIR`).
- [ ] **F15** Llamadas RailDriver (ctypes) fuera del event loop (`asyncio.to_thread`).
- [ ] `Iniciar_Nexus_V4.bat` hace `taskkill /F /IM python.exe /T`: mata **todos** los Python del
      equipo, no solo el backend. Ya libera los puertos 8000/5175 por PID; sobra esa línea.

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
