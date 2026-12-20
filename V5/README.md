# Nexus V5 — base nueva desde cero (Train Simulator Classic)

Versión nueva del proyecto, empezada desde cero con lo aprendido en Nexus V4 y en TSW6 V3.
Estado: **Fase 4: V5 lleva el freno en el juego con dos trenes, la Class 323 y la Class 377/2; 46 de 46 paradas a ±2 m** (2026-12-18). La Fase 1 se cerró el 2026-12-12 ([decisión 0007](plan/decisiones/0007-seguridad-y-cesion.md)) con
tres documentos aprobados: [estructura](docs/estructura.md), [contrato con el plugin](docs/contrato-plugin.md) y
[arquitectura](docs/arquitectura.md).

- [plan/](plan/README.md): planificación. Para retomar, empezar por [plan/SESIONES.md](plan/SESIONES.md).
- [docs/comparacion-tsw6.md](docs/comparacion-tsw6.md): cómo frenan V5 y TSW6 V3, sus avances y qué puede aprender
  cada uno del otro.
- [docs/tren-nuevo.md](docs/tren-nuevo.md): cómo añadir un tren, de la ficha al primer viaje.
- [docs/mantenimiento.md](docs/mantenimiento.md): qué se revisa y cuándo, y qué hacer si se actualiza
  el juego o la app del RailDriver. La deuda está en [plan/deuda.md](plan/deuda.md).
- V4 (`Dastsc-V4/`, `backend/`, `nexus-agent/`, `nexus-kernel/`, `lua/`) es el **oráculo**: V5 tiene
  que igualar o mejorar sus resultados en las mismas situaciones antes de sustituirlo
  ([decisión 0001](plan/decisiones/0001-desde-cero-con-v4-como-oraculo.md)).
- V4 sigue en la regla de «solo depurar»: queda congelado mientras V5 no lo alcance.

El código de V5 no importa nada de V4. Tampoco de TSW6 en tiempo de ejecución: lo que se reutilice
se copia y se adapta (ver [PREGUNTAS § D.2](plan/PREGUNTAS.md#d2-qué-se-reutiliza-de-tsw6-v3)).

## Puesta en marcha

Hace falta [uv](https://docs.astral.sh/uv/). Todo se ejecuta desde `V5/`:

```powershell
uv sync --extra dev
uv run pytest -q
uv run ruff check . ; uv run ruff format --check . ; uv run pyright -p pyproject.toml ; uv run lint-imports
```

## Plugin de producción (Fase 2)

| Pieza | Qué hace |
|---|---|
| [plugin/NexusV5.lua](plugin/NexusV5.lua) | Lee el tren y aplica las órdenes de Python ([contrato 5.1](docs/contrato-plugin.md)). Se instala con `lab_instalar.ps1 -Modo v5`. |
| `python -m nexus5.herramientas.humo <tren> [--mover] [--cabina]` | Prueba corta en el juego: ciclos, configuración, mover el freno con el tren parado y cambio de cabina. |

## Configuración (Fase 2)

| Fichero | Qué es |
|---|---|
| [config/usuario.toml](config/usuario.toml) | Las preferencias. Se leen al empezar una sesión. |
| [trenes/](trenes/) | Una carpeta por tren (`class323`, `class377_2`, `class143`): tres ficheros generados y `ajustes.json`, el único que se escribe a mano ([estructura § 3](docs/estructura.md#3-carpeta-de-un-tren-trenesid)). |
| [esquemas/](esquemas/) | Qué vale en cada fichero, y `claves.json`: qué capa puede definir cada valor. |
| [src/nexus5/config/](src/nexus5/config/) | Lo lee, lo comprueba y junta las capas. Si algo no vale, dice fichero, clave y motivo. |

## Datos de V4 (Fase 2)

| Pieza | Qué hace |
|---|---|
| `python -m nexus5.herramientas.linea_base <tren> [--ver]` | Cómo frenaba V4 con ese tren: escribe `linea_base_v4.json` y los episodios (R-05). |
| `python -m nexus5.herramientas.linea_base --sesion <registro>` | Resumen de un registro de sesión de V4: órdenes, cambios y excesos. |

## Núcleo y simulador (Fase 3)

| Pieza | Qué hace |
|---|---|
| [src/nexus5/nucleo/](src/nexus5/nucleo/) | Una vuelta del bucle, `paso()`: mundo, árbitro, cesión y envío ([arquitectura](docs/arquitectura.md)). |
| [src/nexus5/politicas/](src/nexus5/politicas/) | Carteles, límite vigente, señales en rojo, andén y avisos. |
| [src/nexus5/mando/curva/](src/nexus5/mando/curva/) | De deceleración a muesca, para trenes como la 323 y la 377/2. |
| `python -m nexus5.simulador.bateria <tren> [--completa] [--fallos]` | El núcleo conduce el tren simulado: andenes, carteles, rojos, cuestas y las frenadas de V4. Dice si cumple la A.3. |
| `python -m nexus5.lab.repeticion <tren> <captura>…` | Pasa una captura real por el núcleo: cuándo habría frenado V5 y por qué. Con `--escenario`, también en los andenes. |
| [src/nexus5/situador.py](src/nexus5/situador.py) | Dónde está el tren en la vía, a qué distancia está la parada y si V5 se puede fiar ([0004](plan/decisiones/0004-distancia-a-la-parada.md)). |
| `python -m nexus5.lab.conducir <tren> <escenario> [--mph 60] [--llano]` | V5 hace un servicio entero por la vía real, con el tren simulado, y dice dónde para en cada andén. |

## En vivo (Fase 4)

| Pieza | Qué hace |
|---|---|
| `python -m nexus5.agente [--escenario <carpeta>]` | V5 en vivo, **mirando**: conduces tú. Reconoce el tren y el escenario, dice cuándo frenaría y lo guarda en `datos/sesiones/`. No puede mover nada. Antes, `lab_instalar.ps1 -Modo v5` y cargar el escenario. |
| `python -m nexus5.agente --mandar` | V5 **lleva el freno**; la tracción, las puertas y el AWS son tuyos. Para quitárselo, mueve tú el freno; `datos/PARAR` y Ctrl+C lo paran del todo. |
| `python -m nexus5.herramientas.humo <tren> [--mover] [--entre] [--cabina]` | Prueba corta del plugin, con el tren parado: si llegan ciclos, si mueve el freno y dónde se queda entre dos muescas. |
| `python -m nexus5.lab.en_vivo <tren> <captura o sesión>` | Lo mismo con una captura o una sesión ya grabada, sin el juego. |
| `python -m nexus5.herramientas.medir_tren` (`Medir_Tren.bat`) | **Da tracción:** conduce solo un tren nuevo para medirlo. `--ver <id>`, qué le falta; `--simular <id>`, sin juego ([0011](plan/decisiones/0011-medir-un-tren-conduciendo-solo.md)). |
| `python -m nexus5.herramientas.informe [<sesión>]` | Informe de una sesión: cómo paraste tú y cómo habría parado V5. Sin sesión, la última. Se guarda en su carpeta, en `informe.md`. |

## Laboratorio (Fase L)

| Pieza | Qué hace |
|---|---|
| [plugin/lab/NexusLab.lua](plugin/lab/NexusLab.lua) | Plugin de lab (Lua 5.0, contrato `lab-1`). Escribe `plugins\NexusLab_ciclo.txt` cada N frames y aplica órdenes con `seq`, sesión y caducidad, con eco. |
| [herramientas/lab_instalar.ps1](herramientas/lab_instalar.ps1) | Instala o quita el plugin. Modos: `estado`, `lab` y `v5` (sustituyen al de V4 y guardan copia), `v4` (vuelve a V4), `aparte` (prueba si el juego carga otro `.lua`) y `quitar`. |
| `python -m nexus5.lab.captura` | Guarda cada ciclo (y saludo, errores, config) en `datos/lab/<fecha>.jsonl`. Si el plugin calla, avisa y graba los mandos por la DLL. |
| `python -m nexus5.lab.panel` | Panel de solo lectura en <http://127.0.0.1:8766>, con tablas y series de 120 s. |
| `python -m nexus5.lab.resumen <captura>` | Métricas para R-01, R-02, R-04 y R-06. |
| `python -m nexus5.lab.historia_freno <captura>` | Qué hicieron la tubería, el cilindro y la deceleración en cada posición del freno. Vale para capturas del plugin y de la DLL (R-07). |
| `python -m nexus5.lab.simulacion <tren> <captura>…` | Repite las frenadas de una captura con el tren simulado y compara dónde acaba cada uno (R-07). |
| `python -m nexus5.lab.orden <mando>=<valor>` | Manda una orden y espera el eco (solo con el tren **parado**). |
| `python -m nexus5.lab.dll [--posicion]` | Catálogo de la `RailDriver64.dll`: loco, mandos, mínimos y máximos (R-03). |
| `python -m nexus5.lab.escenario <escenario>` | Servicio del jugador, paradas y posición inicial con `serz.exe`. Con `--db`, añade las distancias a los andenes (R-01). |
| `python -m nexus5.herramientas.blueprint <bin> [--muescas] [--seguir]` | Valores de un blueprint, y mandos con sus muescas (R-03). |
| `python -m nexus5.herramientas.funciones <loco>` | Qué mando es la tracción y cuál el freno de servicio, y sus dudas. Con `--todas`, el resumen (R-03). |
| `python -m nexus5.herramientas.frenos --todas` | Familia de freno de cada tren por los nombres de sus muescas (R-07). |
| `python -m nexus5.herramientas.tren <loco> --id <id>` | Genera `trenes/<id>/` (`tren.json`, `campos.json`, `muescas.json`) y lo que falta por medir. `--ver` no escribe (R-03). |
| `python -m nexus5.lab.ensayo <escenario>` | Recorre el servicio en seco por la vía antes de jugar: caminos, andenes y tesela (R-01). |
| `python -m nexus5.lab.frenadas_v4` | Resumen de `backend/data/brake_events.json` sin las frenadas de prueba (R-05, R-07). |

Las salidas van a `V5/datos/`, que no entra en git. Ninguna herramienta escribe dentro de
`RailWorks`, salvo el instalador y los ficheros `NexusLab_*` de `plugins\`.

```powershell
powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo estado
```
