# Dastsc-V3 — backend activo (nombre histórico)

El frontend PILOT (`src/`, puerto 5173) fue retirado el **2026-09-08**.

## Uso activo

- **Backend compartido V4:** `backend/` → FastAPI + WebSocket + AUTO sidecar
- **UI activa:** `Dastsc-V4/`
- **Agente / kernel:** `nexus-agent/`, `nexus-kernel/`

Ver [docs/DOCUMENTACION_PROYECTO.md](../docs/DOCUMENTACION_PROYECTO.md).

## Arrancar backend

```bash
cd Dastsc-V3/backend
pip install -r requirements.txt
python main.py
```

No ejecutar `npm run dev` en esta carpeta: no hay frontend PILOT.
