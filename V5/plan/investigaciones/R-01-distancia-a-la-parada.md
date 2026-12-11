# R-01 — Distancia a la parada sin depender del OCR

- **Estado:** abierta (2026-12-11)
- **Pregunta:** PREGUNTAS § C.2
- **Prioridad:** la más alta. Es el fallo más grande de V4 (LO_QUE_SABEMOS P1, P2).

## Ya se intentó (marzo–junio de 2026, Dastsc V3)

Recuperado del historial de git el 2026-12-11. Los documentos y el código se borraron en junio como
«obsoletos», pero sirven:

- `docs/OPCIONES_DISTANCIA_ESTACION.md` (12-abr-2026, borrado en `ce24f13`): ver con
  `git show ce24f13^:docs/OPCIONES_DISTANCIA_ESTACION.md`.
- `docs/ANALISIS_DATOS_ESCENARIO_TSC.md` (29-mar-2026, borrado en `ce24f13`):
  `git show 37bb455:docs/ANALISIS_DATOS_ESCENARIO_TSC.md`.
- `scenario_index.py` (878 líneas, indexaba escenarios y la posición de los andenes desde la ruta:
  de ahí sale `scenarios.db`), `scenarios.py` (717), `station_tracker.py` (317) y
  `birmingham_xc_profile.json` (23 estaciones con punto kilométrico): borrados en `5ff489c`
  (10-jun-2026); se leen con `git show 5ff489c^:Dastsc-V3/backend/core/scenario_index.py`.

Lo que se concluyó entonces (FACT, probado en el juego):

| Opción | Resultado |
| --- | --- |
| `GetNextStation` en el plugin | **No funciona** en el plugin global, ni en Quick Drive ni en Carrera (probado el 13-abr-2026). Solo en scripts de escenario. |
| `getFarPosition` (posición en el mundo) | Devuelve **0,0,0,0** con la 323 en Cross City. No se probó en otros trenes ni rutas. |
| `NX/NZ` (`getNearPosition`) | Posición **local al tile**: se reinicia cada 1 024 m en X y Z. Reconstruir la absoluta detectando el cambio de tile se descartó por complejo. |
| Lua de escenario | Tendría los datos, pero habría que modificar cada escenario: descartado. |
| Odómetro + perfil de ruta a mano | Funcionó (abril) para Cross City; acumula error y hay que mantener la tabla. |
| OCR del HUD como ancla | Lo que usa V4 desde mayo. |

Y del análisis de escenarios (marzo, a revisar):

- `CurrentSave.xml` se describía como **autoguardado del motor cada ~1,5 s** durante la partida, con
  `DistanceTraveled` (odómetro exacto del escenario), el estado de cada parada (`ProgressCode`:
  activa / cumplida) y la hora real de llegada. Con el juego cerrado, hoy **no hay ningún
  `CurrentSave` en `Content\Routes`** (2026-12-11): o solo existe durante la partida, o el juego
  dejó de escribirlo. UNKNOWN.
- La posición de los andenes viene de la ruta (no del escenario); `scenarios.db` tiene 113 paradas
  con posición (`entity_x/z`) y 234 entidades.
- Hay dos formatos de `DueTime` en el mismo escenario (segundos desde medianoche y desde el inicio).

## Qué se sabe hoy

- FACT: el plugin da `StationDistance:-1` (J9). V4 vive del OCR (P1) y el 2026-12-11 se quedó sin
  distancia todo el trayecto tras Baltimore (P2).
- FACT: `FarXT/FarZT` siguen a 0 en `GetData.txt` (2026-12-11), con otro tren (Washington–Baltimore).
- FACT: `ScenarioProperties.xml` trae `DestinationDistance` y lat/lon (`route-distance-poc.py`).
- FACT: la DLL da latitud y longitud (J16); no se ha probado su precisión.
- FACT: `serz.exe` está instalado.

## Vías para V5

| Vía | Cómo | Riesgo |
| --- | --- | --- |
| A. Posición absoluta + andén | Posición del tren: **tile inicial** (del escenario o de `CurrentSave`) + `NX/NZ` siguiendo los cambios de tile, o lat/lon de la DLL. Andén: `scenarios.db` / ruta. Distancia en línea recta, corregida con el recorrido. | Línea recta ≠ vía en curvas; saber qué andén toca |
| B. `CurrentSave` en vivo | Odómetro exacto y parada activa cada ~1,5 s, si el juego lo sigue escribiendo | Puede no existir ya |
| C. Distancia por vía del escenario | `DestinationDistance` + odómetro desde un punto conocido | Solo en algunos escenarios |
| D. OCR (V4) | Como hoy, como comprobación | Frágil |

Recomendación de partida: **A + B si B existe; D como comprobación**.

## Qué hay que medir (Fase L)

1. **Con el juego abierto**, buscar `CurrentSave.*` en la carpeta del escenario y ver si cambia cada
   ~1,5 s (fecha de modificación). Si existe: convertirlo con `serz` y sacar posición del tren
   (`cFarMatrix`, tile + desplazamiento), `DistanceTraveled` y `ProgressCode`.
2. **Tile + `NX/NZ`**: con la posición inicial del escenario, seguir los saltos de 1 024 m y
   comparar con una entidad conocida (parado junto a «University (Birmingham) Platform 2»:
   −138 376,9; 125 411,0).
3. **Lat/lon de la DLL**: precisión parado junto a un andén conocido.
4. **`getFarPosition` en otros trenes** (Acela, ICE T, 350).
5. **Error de la línea recta**: en 5 paradas de Cross City, a 2 000, 1 000, 500, 200 y 50 m,
   comparar A con el HUD (OCR o foto) y con el odómetro integrado.
6. **`scenarios.db`**: recuperar `scenario_index.py` del historial, ver cómo saca la posición de los
   andenes de la ruta y decidir si se reescribe como herramienta de V5.

## Resultados sin juego (2026-12-11)

- `nexus5.lab.escenario` lee `Scenario.bin` con serz. En «2. [323] Morning Rush Hour» el tren
  empieza en (−130 099,7; 139 218,4), tile (−128, 135), **a 60 m** del marcador «Four Oaks
  Platform 3» de `scenarios.db`. Escenario y ruta comparten coordenadas, así que la vía 2 (tile
  más `NX/NZ`) puede empezar desde la posición inicial del escenario en vez de adivinar el tile
  (V3 lo adivinaba por la entidad más cercana).
- `nexus5.lab.posicion.SeguidorTile`: un salto de más de 512 m en `NX/NZ` cuenta como cambio de
  tile. Falta comprobarlo en el juego (el `resumen` cuenta los saltos).
- Con el juego cerrado no hay ningún `CurrentSave` en disco; vía A pendiente con el juego abierto.

## Salida

Una tabla por vía con error medio y máximo a cada distancia y la decisión en un ADR: de dónde sale
`dist_parada_m` en V5 y cuándo se fía.
