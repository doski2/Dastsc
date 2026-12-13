# Deuda técnica

Atajos que se dejan a sabiendas: qué es, por qué está y qué lo desbloquea. Al pagar uno, se borra la
fila y se apunta en [SESIONES](SESIONES.md). Las reglas están en
[docs/mantenimiento.md](../docs/mantenimiento.md).

| Nº | Desde | Qué | Por qué importa | Cuándo se paga |
| --- | --- | --- | --- | --- |
| D4 | 2026-12-12 | `herramientas/tren.py` (448 líneas) y `NexusLab.lua` (426) pasan del aviso de 400 | Solo aviso | Cuando se toquen |
| D6 | 2026-12-12 | La carpeta de la app del RailDriver está fija en `herramientas/fichas_app.py`, con su versión | Al actualizar la app, deja de encontrarse | Cuando cambie la app, o al mover las herramientas fuera de `lab` |
