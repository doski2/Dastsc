# R-01 — Distancia a la parada sin depender del OCR

- **Estado:** resuelta para la 323 ([0004](../decisiones/0004-distancia-a-la-parada.md), [0006](../decisiones/0006-cierre-de-la-fase-l.md)); abierta por sus flecos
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
- `nexus5.via.posicion.SeguidorTile`: un salto de más de 512 m en `NX/NZ` cuenta como cambio de
  tile. Falta comprobarlo en el juego (el `resumen` cuenta los saltos).
- Con el juego cerrado no hay ningún `CurrentSave` en disco; vía A pendiente con el juego abierto.

## Primer tramo con juego (2026-12-12, Four Oaks → Sutton Coldfield)

Captura `V5/datos/lab/20261212T004803.jsonl` (323, «Morning Rush Hour»):

- **`NX/NZ` no van de 0 a 1 024.** Se salen del tile sin cambiar de origen (`nz` llegó a −502) y
  luego **saltan exactamente ±1 024** de golpe: `nx` 1 019,7 → −4,1 (tile X +1) y `nz` −502,3 →
  520,5 (tile Z −1). El origen cambia con histéresis, no justo en el borde. El seguidor (salto de
  más de 512 m = cambio de tile) sirve igual.
- **Tile más `NX/NZ` funciona.** Empezando en el tile del escenario (−128, 135) y con los dos
  saltos, la posición final del tren parado cae **a 61 m del marcador de Sutton Coldfield Platform
  2** de `scenarios.db`; la inicial, a 59 m del de Four Oaks Platform 3. Unos 60 m en los dos casos:
  el marcador no está donde para la cabina (¿centro del andén?, tren de 144 m). Hay que medirlo en
  más paradas.
- Segunda parada, Wylde Green Platform 2: cabina **126 m** pasado el marcador, pero el usuario
  confirma que **se pasó del andén y frenó de emergencia**. Con paradas buenas, la cabina queda unos
  50–60 m más allá del marcador en el sentido de la marcha (Sutton Coldfield: 49 m en esa
  dirección). Hipótesis: el marcador está hacia la mitad del andén; la cabina del jugador debe
  parar ≈ media longitud del tren (72 m) o lo que diga el final del andén más allá. A confirmar en
  más paradas bien hechas.
- **Tabla de paradas** (distancia a lo largo de la vía, en el sentido de la marcha, y de lado):

  | Parada | Odómetro | Por delante del marcador | De lado | Parada |
  |---|---|---|---|---|
  | Four Oaks P3 (salida) | 0 m | 59 m (en recta) | — | buena |
  | Sutton Coldfield P2 | 2 168 m | +61,3 m | −1,0 m | buena |
  | Wylde Green P2 | 4 353 m | +125,9 m | 0,0 m | se pasó (emergencia) |
  | Chester Road P2 | 5 417 m | +54,6 m | +0,1 m | buena (confirmado) |
  | Erdington P2 | 6 323 m | +31,4 m | 0,0 m | buena (confirmado) |

  Los marcadores de `scenarios.db` están **sobre la vía** (0–1 m de lado): la posición
  reconstruida es precisa al metro. Pero con paradas buenas la cabina queda entre **31 y 61 m**
  por delante del marcador: **no hay un desplazamiento fijo**. El juego acepta una zona, no un
  punto. `scenarios.db` solo guarda un punto por andén (`route_entities`: nombre, x, z), sin
  longitud ni extremos.

  **Siguiente paso (sin juego):** sacar de `Networks/Tracks.bin` de la ruta (serz) los marcadores
  de andén con su longitud o sus dos extremos (V3 ya leía `Tracks.bin` en `scenario_index.py`). Con
  el final del andén, el objetivo de parada sería «cabina antes del final menos un margen».
- La posición inicial de `Scenario.bin` está a 120 m de la cabina con llave: es el primer vehículo
  de la formación (la otra unidad), no el del jugador.
- **La línea recta engaña de lejos:** del inicio al marcador hay 1 648 m en recta, pero el
  odómetro (integrando `v`) marca 2 168 m (+32 %); la vía hace curva. De cerca (< 200 m) la recta
  vale; de lejos hace falta la distancia por la vía.

## `IsAtDestination` da la zona de la parada (2026-12-12, build `20261212c`)

`SysCall("ScenarioManager:IsAtDestination", servicio, parada)` **funciona desde el plugin** (que
corre dentro del script de la locomotora, J27) y responde **con el tren en marcha**: dice si el
tren está dentro de la zona de la parada, no si está parado. Servicio y paradas salen de
`Scenario.bin` (`escenario --lab` los deja en `plugins/NexusLab_paradas.txt`).

Sutton Coldfield Platform 2, medida de punta a punta en el mismo sentido (captura
`20261212T014335.jsonl`, 323 de 144,2 m):

| Cambio | Cabina respecto al marcador | Velocidad |
|---|---|---|
| 0 → 1 (la cabeza entra) | −91,8 m | 28 mph |
| 1 → 0 (la cola sale) | +212,1 m → cola a +67,9 m | 23 mph |

Zona ≈ **[−92, +68] m** alrededor del marcador (160 m). Comprobación: entre los dos cambios el
odómetro avanza 308 m ≈ 160 m de zona + 144 m de tren. La salida de Four Oaks dio un final de zona
parecido (+64 m).

**Regla de parada buena:** el tren entero dentro de la zona, es decir, cabina ≤ final de la zona y
cabina − longitud ≥ principio. En Sutton Coldfield, con 144 m de tren, la cabina tiene que quedar
entre +52 y +68 m (ventana de 16 m): las dos paradas buenas (+61,3 y +66,9 m) caen dentro. Cada
andén tiene su zona (Erdington aceptó +31 m).

**Para V5:**
- el objetivo de frenado es el final de la zona (con margen), y `IsAtDestination` lo confirma en
  directo;
- las zonas se aprenden solas: la entrada da el principio y la salida, menos la longitud del tren,
  da el final. Se guardan por ruta y andén (un `rutas/<id>/andenes.json`, Fase 1).
- Falta: comprobar el sentido contrario, un andén donde el tren no quepa entero y si
  `IsAtDestination` vale para paradas de paso (`Waypoint`).

Segunda zona, Wylde Green Platform 2: entra con la cabina a −86,3 m y sale con la cabina a
+207,2 m (cola a +63,0 m) → zona ≈ **[−86, +63] m** (149 m). Pero la parada buena se hizo con la
cabina a **+66 m** y `dest3` seguía a 1: 3 m más allá del final medido. O el juego cuenta «parte del
tren dentro» (encaja con todo: entra con la cabeza, sale con la cola), o el punto de
`getNearPosition` no es la punta de la cabina (¿centro del primer coche, ~12 m atrás?). **Pendiente:**
medir qué punto del vehículo da `getNearPosition` (parado junto a un objeto conocido, o comparando
`GetConsistLength` con la distancia entre las dos cabinas) antes de fijar la regla al metro.

Tercera zona, Chester Road Platform 2: entra con la cabina a −87,3 m y sale con la cabina a
+206,6 m (cola a +62,4 m) → zona ≈ **[−87, +62] m** (150 m). La parada se hizo con la cabina a
+71,5 m, 9 m más allá del final medido, y el usuario confirma que **no se pasó**. Las puertas solo
cambiaron en Sutton Coldfield, pero porque en Wylde Green y Chester Road **no las abrió**: no
indican nada sobre la validez de la parada.

Resumen de las tres zonas (todas en el mismo sentido, 323 de 144,2 m):

| Andén | Zona | Parada buena (cabina) |
|---|---|---|
| Sutton Coldfield P2 | [−92, +68] m | +66,9 m |
| Wylde Green P2 | [−86, +63] m | +66,0 m |
| Chester Road P2 | [−87, +62] m | +71,5 m |

Las paradas buenas quedan 0–9 m más allá del «final» medido: el final real de la zona, o el punto
de referencia de `getNearPosition`, está desplazado unos metros respecto a lo que se supone aquí.
**Pruebas pendientes:** abrir puertas en una parada normal y en otra 10–15 m más allá de lo normal
(¿dónde deja de dejar?), y fijar qué punto del vehículo da `getNearPosition`.

**Cuarta zona y regla (Erdington Platform 2):** entra con la cabina a −111,4 m y sale con la
cabina a +230,6 m (cola a +86,4 m) → zona **[−111, +86] m** (198 m). Ventana de cabina para
dejar el tren entero dentro = [principio + longitud, final]:

| Andén | Zona | Ventana de cabina (144 m) | Paradas con puertas abiertas |
|---|---|---|---|
| Sutton Coldfield P2 | [−92, +68] | +52 … +68 | +61,3 ✔ · +66,9 ✔ |
| Chester Road P2 | [−87, +62] | +57 … +62 | +54,6 ✔ (2 m corta) |
| Erdington P2 | [−111, +86] | +33 … +86 | +31,4 ✔ (2 m corta) · +74,7 ✔ |
| Wylde Green P2 | [−86, +63] | +58 … +63 | (+66,0, sin probar puertas) |

Las cinco paradas con puertas abiertas caen dentro de su ventana con **±3 m**. Regla que mejor
encaja: **el tren entero dentro de la zona de `IsAtDestination`**, con un error de medida de unos 3 m
(punto de `getNearPosition` o longitud). Objetivo de V5: cabina 5–10 m antes del final de la zona.
Las ventanas pueden ser muy justas (5–16 m con 144 m de tren). Para confirmarlo: parar adrede
10–15 m más allá de la ventana y comprobar que las puertas no abren.

**Prueba de pasarse (Duddeston Platform 1):** zona **[−86, +62] m** (148 m). Parada adrede con la
cabina a **+87,5 m, 25 m más allá del final** (≈ un coche de 24 m). El usuario abrió puertas: los
pasajeros cargaron y las puertas se cerraron solas, pero las del **coche de cabeza no se abrieron**
(`DoorsOpenCloseLeft/Right` a 0 y `DoorInterlock` a 1 todo el rato; en las paradas buenas el juego
hace `DoorInterlock` 1→0, `GuardBuzz` 0→1 y la puerta del lado del andén a 1).

Conclusión:
- `IsAtDestination` = 1 ⇔ alguna parte del tren en la zona;
- el juego **acepta la parada y carga pasajeros aunque un coche quede fuera**: solo abren los
  coches que están junto al andén;
- la parada correcta (todas las puertas en el andén) es el tren entero dentro de la zona, que es
  lo que cumplen las cinco paradas buenas (±3 m). Objetivo de V5: cabina 5–10 m antes del final.
- Que no abran las puertas del coche de cabeza al abrir puertas avisa de que el tren se pasó.

## Andenes de `Tracks.bin` (2026-12-12, sin juego)

`python -m nexus5.lab.vias <ruta> --guardar` convierte con serz `Networks/Tracks.bin` y las
`Track Tiles` (291 en Cross City) y escribe `datos/rutas/<id>/andenes.json` (196 marcadores: 79
«platform», 93 «destination», 24 «siding»).

- **Andén:** `Network-cTrackMarkerProperty` dentro de cada `Network-cTrackRibbon`, con `_start` y
  `_end` en metros del tramo. Si el andén sigue en otro tramo, el trozo de continuación no lleva
  nombre: su `cOwnedEntity` remite al `d:id` del primero.
- **Geometría:** cada tesela lleva los tramos como recta, arco o clotoide (`StartPos`,
  `StartTangent`, `Length`, `Curvature`, `CurveSign`). Con `a0 = atan2(tz, tx)` y giro
  `c = -Curvature·CurveSign`: `x += (sen a − sen a0)/c`, `z −= (cos a − cos a0)/c`. Los 651 arcos
  cierran con su tramo siguiente a ≤ 5 mm. Las clotoides se aproximan por la cuerda (≈ 1,3 m de
  error a mitad, exactas en los extremos).

| Andén | Longitud `Tracks.bin` | Zona `IsAtDestination` | Centro − marcador `scenarios.db` |
|---|---|---|---|
| Sutton Coldfield P2 | 164,2 m | 160 m | 0,03 m |
| Wylde Green P2 | 149,0 m | 149 m | 0,00 m |
| Chester Road P2 | 150,7 m | 150 m | 0,04 m |
| Erdington P2 | 198,1 m | 198 m | 0,03 m |
| Duddeston P1 (2 trozos) | 149,1 m | 148 m | 0,05 m |

Conclusiones:
- **la zona de `IsAtDestination` es el andén de `Tracks.bin`**, y el marcador de `scenarios.db` está
  en su centro medido por la vía;
- con los extremos del andén y la posición del tren, `getNearPosition` resulta ser el **centro del
  primer coche**: δ ≈ 12 m por detrás de la punta en la 323 (9,9–14,0 m en los 5 andenes). Las zonas
  de la tabla de arriba se midieron tomando ese punto como «cabina»;
- ventanas de parada (centro del primer coche, tren entero dentro del andén ± 2 m): Sutton 50…70,
  Erdington 33…87, Chester 57…63, Duddeston 51…63. Las paradas buenas caen dentro; la de Duddeston
  (+87,5) deja la punta 25 m fuera, que es lo que se vio con las puertas.

Falta: la **distancia por la vía** desde el tren hasta el andén. Hace falta la topología de la red
(qué tramo sigue a cuál, `Network-cTrackNode`) y situar el tren en un tramo.

## Distancia por la vía (2026-12-12, sin juego)

`Red` (en `nexus5.lab.vias`) une los tramos con los nodos de `Tracks.bin` (`Network-cTrackNode`:
684 de 2 conexiones, 227 desvíos, 56 escapes y 11 cruces en Cross City). En cada nodo solo se sigue
por los tramos que no tuercen más de 60° respecto a la marcha, así que no se pasa de una rama de un
desvío a la otra. Sin saber cómo están las agujas, `hasta_anden` elige el camino más corto y da
dos distancias: hasta la entrada del andén y hasta su final. Si el tren ya ha pasado el andén (a
menos de 200 m), las dos salen negativas.

- **Situar el tren:** muestras de la vía cada metro, en celdas de 64 m, y proyección sobre la
  tangente. En las dos capturas (21 834 ciclos), el tren queda a una mediana de 0,02 m de la vía,
  p99 0,7 m y máximo 1,75 m (lo que da la cuerda en las clotoides). El sentido sale de dos
  posiciones separadas 3 m.
- **La tesela, sin el escenario:** la red dice qué tesela deja `NX/NZ` sobre la vía. En Cross City
  sale una sola, (−128, 135), la misma del escenario. Con ella, el seguidor de tesela no se sale de
  la vía en todo un viaje (0 de 12 337 ciclos). La primera muestra de una captura puede ser de una
  sesión anterior (11 s antes) y hay que descartarla.
- **Frente al odómetro** (velocidad integrada), en 9 aproximaciones de 750 a 2000 m la distancia por
  la vía baja lo mismo, con un error de −0,03 % a −0,21 %. Las dos diferencias grandes que se vieron
  eran fallos del odómetro (huecos en las marcas de tiempo de la captura) o de mi elección de andén,
  no de la vía.
- **Paradas** (`python -m nexus5.lab.vias <ruta> --captura <jsonl>`; posición del centro del primer
  coche respecto al centro del andén, en el sentido de la marcha). Coinciden con lo medido a mano
  arriba: Sutton +61,6 y +67,2; Wylde Green +125,9 (la de pasarse y frenar de emergencia) y +66,0;
  Chester +54,8 y +71,7; Erdington +31,4 y +74,7; Duddeston +61,5 y luego +87,5 (se arrimó 26 m más).

Queda por hacer:
- elegir el andén de la parada siguiente (servicio y orden del escenario, no el más cercano);
- probar en el juego en sentido contrario y con otro tren;
- pasarlo a V5. Situar el tren cuesta ~1 s al cargar la red y es barato en cada ciclo.

## Andén de la parada siguiente (2026-12-12, sin juego)

`python -m nexus5.lab.itinerario <escenario> [--captura <jsonl>]` une las paradas del servicio del
jugador con los marcadores de `Tracks.bin` por su nombre. En «Morning Rush Hour» casan las 11: 8
andenes y 2 puntos de paso de tipo «Marker - destination» (Proof House Jn). `SeguidorDeItinerario`
lleva la cuenta de la parada siguiente:
- **parada hecha:** el tren se para al menos 20 s con el centro del primer coche dentro del andén
  (o hasta 60 m pasado) y luego arranca, o deja el andén atrás más de 100 m. Las paradas de verdad
  de las capturas duraron 48–93 s; la arrimada de Duddeston (4,9 s) y la frenada de emergencia en
  Wylde Green (9,5 s), menos de 12 s;
- **punto de paso:** hecho al pasarlo;
- **captura empezada a mitad de servicio:** empieza por la parada más cercana por delante.

Con las dos capturas sale la secuencia del servicio con la distancia por la vía al arrancar de
cada parada: Sutton 1903 m, Wylde Green ~1980 m, Chester ~930–990 m, Erdington ~760 m, Duddeston
~5730 m, Proof House 1377 m. Las paradas hechas quedan en la misma posición que las medidas a mano
(Duddeston +87,5, no la arrimada de +61,5).

Límites:
- la primera parada (Four Oaks) sale como «pasada», porque sin moverse 3 m no se sabe el sentido;
- es una regla del laboratorio: en V5 la confirmación de la parada debería venir del juego
  (`IsAtDestination`, puertas).

## Sentido contrario (2026-12-12, con juego: prueba 1)

Captura `20261212T114527.jsonl` (323, 2P11, Redditch → Longbridge, 12,2 km, 11 474 ciclos sin huecos).
Conduce el usuario. La captura termina en marcha nada más salir de Longbridge.

- **Distancia por la vía frente al odómetro**, en tres aproximaciones (Alvechurch, Barnt Green y
  Longbridge) desde 4000 m: error de +0,01 % a +0,14 % entre 1 y 4 km, y de 1,6 m como mucho por debajo.
- **δ sale igual en este sentido.** `IsAtDestination` pasa a 1 con el punto de `getNearPosition` a
  11,1–12,7 m de la entrada del andén (entra la punta) y a 0 cuando la cola (144,2 m) llega al
  final, con menos de 1 m de diferencia en Redditch, Alvechurch y Barnt Green.
- **Las puertas dicen si la punta está dentro** (tres capturas; punta = `getNearPosition` + 12 m):

  | Parada | Punta respecto al final del andén | `DoorInterlock` 1→0 | Puerta de cabeza (`DoorsOpenClose…`) |
  |---|---|---|---|
  | Sutton Coldfield P2 (dos veces), Chester Road P2, Erdington P2 (dos veces) | de −56 a −3 m | sí | abre |
  | Longbridge P1 | +2,6 m | sí | no |
  | Alvechurch P1 | +4,6 m | sí | no |
  | Barnt Green P3 | +6,6 m | sí | no |
  | Duddeston P1 (pasada adrede) | +25 m | no | no |

  INFERENCE: la puerta de cabeza solo abre si la punta no pasa del final. El margen de 5 m del ADR
  0004 hace falta. `DoorInterlock` solo no basta para dar la parada por perfecta.
- **Andén más corto que el tren:** Redditch mide 141,8 m y el tren 144,2. De salida, la punta está
  unos 8 m antes del final y la cola fuera; el juego abre puertas y deja salir.

Falta: New Street 08A (51 m), que no se ha llegado a probar.

## Otro tren y otra ruta (2026-12-12, con juego: prueba 2)

Captura `20261212T121413.jsonl` (Acela de 204,7 m, Washington → BWI, 14 082 ciclos sin huecos). Termina
parado en BWI; falta el tramo hasta Baltimore Penn.

- **Distancia por la vía hasta BWI:** error de +0,04 % a 4 km y +0,12 % a 1 km (0,8 m a 300 m).
- **Tesela:** la ruta donde es ambigua en el 57 % de los puntos se resuelve bien, con 58 cambios de
  tesela seguidos.
- **δ ≈ 10 m** (9,0 al entrar en BWI; 10,4 cuando la cola sale de Washington): la mitad de la
  cabeza tractora. A 48 m/s no se puede medir mejor, por los 0,1 s entre ciclos.
- `IsAtDestination` funciona también en un punto de paso con marcador («CP Avenue»).
- **BWI:** la punta quedó unos 68 m pasada del final por un fallo del freno (R-07), así que no vale
  para medir el margen de parada.
- «'H' Signal Bridge» y «South Limits Landover» no tienen marcador de andén en `Tracks.bin`: son
  puntos de paso y el itinerario los salta.

## Parada buena del Acela en BWI (2026-12-12, con juego: prueba 4)

Captura `20261212T191943.jsonl` (Baltimore Penn → BWI Airport Track 3, andén de 324,3 m, tren de 204,7 m).

- **Dónde quedó la punta:** a 12,3 m del final del andén, por la vía y con δ = 10 m. El usuario, mirando
  desde fuera, vio «unos 12 metros». Detrás de la cola sobran unos 107 m.
- **Distancia por la vía frente al odómetro:** −0,03 % a 4 km, −0,07 % a 1 km, −0,04 % a 300 m y 10 cm
  en los últimos 100 m.
- `IsAtDestination` pasa a 1 al entrar y sigue a 1 parado. Las puertas (`Doors`) abren 1 s después de
  parar y están abiertas 31 s. El mando no distingue coches: no dice nada de la puerta de cabeza (J34).

## Salida

Una tabla por vía con error medio y máximo a cada distancia y la decisión en un ADR: de dónde sale
`dist_parada_m` en V5 y cuándo se fía.Una tabla por vía con error medio y máximo a cada distancia y la decisión en un ADR: de dónde sale
`dist_parada_m` en V5 y cuándo se fía.

**2026-12-12:** propuesta en [0004](../decisiones/0004-distancia-a-la-parada.md): por la vía, con la
red de `Tracks.bin`. Antes de aceptarla falta probar en el juego el sentido contrario y otro tren.
El mismo día se hicieron las dos pruebas y el usuario la aceptó.
