# Deuda técnica

Atajos que se dejan a sabiendas: qué es, por qué está y qué lo desbloquea. Al pagar uno, se borra la
fila y se apunta en [SESIONES](SESIONES.md). Las reglas están en
[docs/mantenimiento.md](../docs/mantenimiento.md).

| Nº | Desde | Qué | Por qué importa | Cuándo se paga |
| --- | --- | --- | --- | --- |
| D4 | 2026-12-12 | Pasan del aviso (2026-12-14): `agente/bucle.py` (574 líneas), `herramientas/informe.py` (521), `herramientas/tren.py` (455), `NexusV5.lua` (427) y `NexusLab.lua` (426), de 400; `tests/agente/test_agente.py` (619) y `tests/adaptadores/test_plugin_v5.py` (590), de 400 en tests; `plan/sesiones/2026-12.md` (567), de 400 en `.md` (2026-12-18) | Solo aviso: ninguno llega al máximo | Cuando se toquen; `bucle.py`, antes de 600; el archivo de sesiones, al empezar enero (`2027-01.md`) |
| D6 | 2026-12-12 | La carpeta de la app del RailDriver está fija en `herramientas/fichas_app.py`, con su versión | Al actualizar la app, deja de encontrarse | Cuando cambie la app, o al mover las herramientas fuera de `lab` |
| D8 | 2026-12-18 | La 377/2 se midió con scripts de usar y tirar: frenada por bandas de velocidad y distancia a la punta (J54) desde una sesión de V5 | El próximo tren habría que medirlo a mano otra vez | Antes de medir la Class 143 |
| D9 | 2026-12-18 | `simulador.bateria` falla con un tren sin `tests/episodios_v4.json`, y supone siempre 144,2 m (la 323 doble) | Con la 377/2 hubo que llamarla por partes | Con D8 |
