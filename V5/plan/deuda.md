# Deuda técnica

Atajos que se dejan a sabiendas: qué es, por qué está y qué lo desbloquea. Al pagar uno, se borra la
fila y se apunta en [SESIONES](SESIONES.md). Las reglas están en
[docs/mantenimiento.md](../docs/mantenimiento.md).

| Nº | Desde | Qué | Por qué importa | Cuándo se paga |
| --- | --- | --- | --- | --- |
| D4 | 2026-12-12 | `herramientas/tren.py` (423 líneas) y `NexusLab.lua` (449) pasan del aviso de 400 | Solo aviso | El plugin, al resolver D7; `tren.py`, cuando se toque |
| D7 | 2026-12-12 | NexusLab lleva dos cosas hechas para una causa que no era (la llave): `Lab_diag` y `Lab_sigueSinLlave` | Código de más, y escribe un fichero por cada conducción | En cuanto se toque el plugin (la prueba 5 ya no tiene fecha) |
| D5 | 2026-12-12 | Los JSON de `trenes/` son `/0`, sin esquema que los valide | Un error en un fichero no se detecta | Fase 1 fija el formato; esquemas en la Fase 2 |
| D6 | 2026-12-12 | La carpeta de la app del RailDriver está fija en `herramientas/fichas_app.py`, con su versión | Al actualizar la app, deja de encontrarse | Cuando cambie la app, o al mover las herramientas fuera de `lab` |
