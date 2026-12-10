# Semana 3 — Backend y comandos

**Objetivo**: mandos llegan al simulador con el perfil correcto.

## Archivos

| Archivo                                       | Rol                                            |
| --------------------------------------------- | ---------------------------------------------- |
| `backend/core/command_bus.py`       | SendCommand, split throttle:0                  |
| `backend/core/profiles.py`          | Carga `profiles/` legacy + `profiles/nexus/**` |
| `backend/core/profile_auto.py`      | AUTO por fingerprint; pool legacy detectables  |
| `backend/tests/test_command_bus.py` | Tests NEU split                                |

## Checklist → [checklist.md](./checklist.md)
