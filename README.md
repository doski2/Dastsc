# Dastsc Monorepo

Nexus V4: agente de conducción para Train Simulator Classic (frontend React + kernel/agente TS +
backend Python). El frontend V3 (HUD PILOT) está retirado.

## Estructura

```text
backend/        Backend Python (FastAPI): WebSocket de telemetría, IPC con Lua, AUTO, logs
Dastsc-V4/      Frontend React (Vite, puerto 5175)
nexus-kernel/   Normalización de telemetría (TS)
nexus-agent/    Agente: planes de frenado, mandos AUTO, sidecar Node del backend (TS)
lua/            Script del plugin de RailWorks (GetData.txt / SendCommand.txt)
profiles/       Perfiles JSON de trenes
scripts/        Scripts de depuración y POC (scripts/poc/)
docs/           Documentación (docs/historico/: material de V3)
```

## Desarrollo

Arranque completo (backend + frontend + navegador): `Iniciar_Nexus_V4.bat`.

```bash
npm install
npm run dev:v4                      # frontend en http://localhost:5175
```

Backend (otra terminal):

```bash
cd backend
../.venv/Scripts/python.exe main.py # http://127.0.0.1:8000 (solo este PC)
```

Tests (dependencias de test del backend: `pip install -r backend/requirements-dev.txt`):

```bash
npm run test:kernel && npm run test:agent && npm run test:v4
npm run test:backend
```

Si RailWorks no está en la biblioteca de Steam por defecto, definir `NEXUS_RAILWORKS_DIR`.

## Documentación

- [DOCUMENTACION_PROYECTO.md](docs/DOCUMENTACION_PROYECTO.md) — **índice** y enlaces canónicos
- [PENDIENTES_V4.md](docs/PENDIENTES_V4.md) — backlog priorizado (P0–P3)
- [NEXUS_V4_ARQUITECTURA.md](docs/NEXUS_V4_ARQUITECTURA.md) — agente, UI, perfiles, AUTO
- [METRICAS_TELEMETRIA_V3.md](docs/METRICAS_TELEMETRIA_V3.md) — campos Lua/backend/HUD
- [GUIA_PERFILES_V3.md](docs/GUIA_PERFILES_V3.md) — perfiles JSON y captura de muescas
- [GUIA_TECNICA_IPC.md](docs/GUIA_TECNICA_IPC.md) — Lua ↔ backend ↔ mandos
- [debug/README.md](docs/debug/README.md) — depuración semanal y logs de sesión V4
