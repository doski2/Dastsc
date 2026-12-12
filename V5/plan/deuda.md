# Deuda técnica

Atajos que se dejan a sabiendas: qué es, por qué está y qué lo desbloquea. Al pagar uno, se borra la
fila y se apunta en [SESIONES](SESIONES.md). Las reglas están en
[docs/mantenimiento.md](../docs/mantenimiento.md).

| Nº | Desde | Qué | Por qué importa | Cuándo se paga |
| --- | --- | --- | --- | --- |
| D1 | 2026-12-12 | V5 no tiene CI: ruff, pyright y pytest se pasan a mano | Un olvido deja pasar un fallo | Fase 2 (ADR 0003, F.2), o antes: no depende del juego |
| D2 | 2026-12-12 | `lab/vias.py` tiene 682 líneas (máximo 600) | Mezcla geometría, red, tesela, capturas y CLI | Antes de pasarlo al núcleo; partir en geometría, red y capturas |
| D3 | 2026-12-12 | Las capturas no tienen copia conocida | Perderlas obliga a volver a jugar | En cuanto se elija la carpeta de copia |
| D4 | 2026-12-12 | `herramientas/tren.py` (412 líneas) y `NexusLab.lua` (402) pasan del aviso de 400 | Solo aviso | Cuando se toquen |
| D5 | 2026-12-12 | Los JSON de `trenes/` son `/0`, sin esquema que los valide | Un error en un fichero no se detecta | Fase 1 fija el formato; esquemas en la Fase 2 |
| D6 | 2026-12-12 | La carpeta de la app del RailDriver está fija en `lab/fichas_app.py`, con su versión | Al actualizar la app, deja de encontrarse | Cuando cambie la app, o al mover las herramientas fuera de `lab` |
