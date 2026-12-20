# Deuda técnica

Atajos que se dejan a sabiendas: qué es, por qué está y qué lo desbloquea. Al pagar uno, se borra la
fila y se apunta en [SESIONES](SESIONES.md). Las reglas están en
[docs/mantenimiento.md](../docs/mantenimiento.md).

| Nº | Desde | Qué | Por qué importa | Cuándo se paga |
| --- | --- | --- | --- | --- |
| D4 | 2026-12-12 | Pasan del aviso (2026-12-14): `agente/bucle.py` (579 líneas), `herramientas/medir.py` (509), `herramientas/medir_tren.py` (577), `herramientas/pruebas.py` (425), `herramientas/informe.py` (526), `herramientas/tren.py` (455), `NexusV5.lua` (499) y `NexusLab.lua` (426), de 400; `tests/agente/test_agente.py` (619) y `tests/adaptadores/test_plugin_v5.py` (752), de 400 en tests; `plan/sesiones/2026-12.md` (567), de 400 en `.md` (2026-12-18) | Solo aviso: ninguno llega al máximo | Cuando se toquen; `bucle.py`, antes de 600; el archivo de sesiones, al empezar enero (`2027-01.md`) |
| D10 | 2026-12-20 | El agente pide `avisa` (contrato 5.2) pero no mira que el plugin lo confirme; `medir_tren` sí | Con un plugin anterior, el freno de la Class 143 no entraría | Antes de dejar mandar a V5 en la 143 |
| D6 | 2026-12-12 | La carpeta de la app del RailDriver está fija en `herramientas/fichas_app.py`, con su versión | Al actualizar la app, deja de encontrarse | Cuando cambie la app, o al mover las herramientas fuera de `lab` |
