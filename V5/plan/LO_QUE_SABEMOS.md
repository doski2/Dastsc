# Lo que ya sabemos

Inventario de partida para V5 (2026-12-11). Cada punto lleva su evidencia:

- **FACT**: comprobado (código, fichero, medida o prueba).
- **INFERENCE**: razonamiento, falta comprobarlo.
- **UNKNOWN**: no se sabe; abre o apunta a una investigación (R-xx).

---

## 1. El juego: Train Simulator Classic (TSC)

### 1.1 El plugin Lua

| # | Qué | Evidencia |
| --- | --- | --- |
| J1 | El Lua de TSC es **Lua 5.0.2**. No hay `%` (módulo), ni `#` (longitud), ni `string.gmatch` (se usa `string.gfind`). | FACT: `RailWorks\luac.exe -v` y `luac -p` (2026-12-11): `x % 2` → «`end' expected near `%'»; `#t` → «unexpected symbol near `#'». |
| J2 | Por J1, la regresión de junio (sin telemetría tras un refactor) se explica mejor por sintaxis de 5.1 que por `local function`, que en 5.0 es válido. | INFERENCE (la guía IPC culpa a `local function`; no se probó con `luac`). |
| J3 | `RailWorks\luac.exe -p` comprueba la sintaxis **sin abrir el juego**. El script actual de V4 pasa. | FACT (2026-12-11). |
| J4 | ~~El plugin corre en `Update()`~~ **El juego llama a la función global `getdata()` del plugin, más o menos una vez por frame (≈ 50 por segundo de juego en Cross City), y nunca a `Update`**. El `Update` del Lua de V4 es código muerto; V4 funciona porque define `getdata`. | FACT (sonda NexusSonda, 2026-12-12: 211 llamadas a `getdata`, 0 a `Update`; NexusLab cada 5 llamadas = 10,1 ciclos por segundo de juego). |
| J5 | Solo trabaja con el jugador en una cabina con llave (`GetIsEngineWithKey() == 1`). En menú o pausa no escribe. | FACT (código, guía IPC). |
| J6 | `SetControlTargetValue` bloquea la palanca del jugador hasta reiniciar el escenario; `SetControlValue` no. | FACT (guía IPC § 3.2, probado en el juego). |
| J7 | `GetNextSpeedLimit(dir, minDist)` se puede llamar en bucle para ver varios carteles (V4 saca 2). Con una señal en rojo devuelve velocidades imposibles (200006 o inf). | FACT (código y comentarios del Lua v12). |
| J8 | `GetNextRestrictiveSignal(0, 0, 10000)` da estado básico, distancia y estado «pro» (UK: doble amarillo, destellos). | FACT (código). Lista de varias señales: UNKNOWN (R-06). |
| J9 | `GetNextStation` **no funciona en el plugin global** (ni Quick Drive ni Carrera); solo en scripts de escenario. `StationDistance` llega a `-1`. | FACT (probado el 13-abr-2026, doc borrado recuperado de git: ver R-01; `GetData.txt` del 2026-12-11; NexusLab 2026-12-12: no da error pero devuelve `nil`). |
| J10 | `getFarPosition` da 0 o `nil` (323 en Cross City, abril; el tren del 2026-12-11; `nil` en NexusLab, 2026-12-12). `NX/NZ` son posición **local al tile**: se reinician cada 1 024 m. | FACT (R-01). Reconstruir la posición absoluta: R-01. |
| J11 | `GetData.txt` se escribe con `io.open("w")`: no es atómico. V4 lo resolvió en Python validando que la línea acabe en `SimulationTime:<n>.<2 decimales>`. | FACT (F6). Si `os.rename` existe en el Lua del juego: UNKNOWN (R-02). |
| J12 | `Gradient` llega en % (el Lua de V4 lo pasa a ‰) con un signo que parecía depender del tren y de la cabina (depende del tramo de vía: J33); V4 acabó con un **botón manual** + / −. | FACT (arquitectura V4 § 4.5). Calibrarlo solo: la altura `ny` da el signo (J33, R-04). |
| J13 | Hay `Mass`, `TrainLength`, `ConsistType`, presiones (BC/BP/MR/ER) y esfuerzo (`TractiveEffort` / `Effort`); los nombres de los mandos cambian por tren. | FACT (Lua v12, METRICAS § 3). |

### 1.2 RailDriver64.dll

| # | Qué | Evidencia |
| --- | --- | --- |
| J14 | `GetLocoName()` identifica el tren mejor que el `LocoName` de Lua; V4 lo usa para elegir el perfil. | FACT (comparativa, `profile_auto.py`). |
| J15 | `GetControllerList()` da los mandos de la cabina activa y `GetControllerValue(id, 1/2)` su mínimo y máximo. Los índices cambian por tren. | FACT (comparativa § 4, POC). |
| J16 | Los índices virtuales 400–408 dan latitud, longitud, combustible, gradiente, rumbo, hora y túnel. V4 no los usa. | FACT (comparativa § 4). Precisión de lat/lon: UNKNOWN (R-01). |
| J17 | Las llamadas a la DLL son síncronas (ctypes): en V4 bloqueaban el bucle async (F15). | FACT. |

### 1.3 Los ficheros del juego

| # | Qué | Evidencia |
| --- | --- | --- |
| J18 | `RailWorks\serz.exe` convierte los `.bin` (escenarios, blueprints, vías) a XML y vuelta. | FACT (está instalado). Qué se saca de cada `.bin`: R-01, R-03. |
| J19 | `ScenarioProperties.xml` trae `TemplateStartDestMapping` con `DestinationDistance` (metros por vía desde el origen) y lat/lon. | FACT (`scripts/poc/route-distance-poc.py`). |
| J20 | `backend/data/scenarios.db` indexa **512 escenarios, 1 457 paradas** (113 con posición `entity_x/z`) y 234 entidades de ruta. La generaba `scenario_index.py` de V3 (878 líneas, borrado en junio, recuperable de git en `5ff489c^`). | FACT (2026-12-11). Fiabilidad de las posiciones: R-01. |
| J21 | Hay 45 rutas en `Content\Routes` y contenido de DTG, Kuju, RSC, Thomson, EisenbahnwerkRW y GermanRailRoadsRW. | FACT. |
| J22 | En marzo se describió `CurrentSave.xml` como autoguardado del motor cada ~1,5 s (odómetro exacto, parada activa, llegadas reales). Hoy no hay ningún `CurrentSave` en disco con el juego cerrado. | FACT (doc de marzo y búsqueda del 2026-12-11). Si existe durante la partida: UNKNOWN (R-01). |
| J23 | **Un estado de Lua por vehículo:** el juego ejecuta el script del plugin una vez por cada vehículo del escenario (41 en «Morning Rush Hour»), todos con los mismos ficheros. Solo el que tiene `GetIsEngineWithKey() == 1` es el tren del jugador; los demás tienen que callarse o pisan los datos. | FACT (NexusLab, 2026-12-12: 41 sesiones en 50 s, 13 de 982 ciclos con llave). |
| J24 | **Los números del Lua del juego son float de 32 bits:** una orden con `seq` 1031966337 volvió como 1031966336. Los enteros solo son exactos por debajo de 2²⁴ (16 777 216), y `os.clock` tiene poca resolución (`ms` del ciclo en 0 o 1). | FACT (NexusLab, 2026-12-12). Probable causa: Direct3D baja la precisión de la FPU. |
| J25 | Los límites de señal «sin límite» llegan como el float máximo (≈ 3,4·10³⁸). `GetNextRestrictiveSignal` y `GetNextSpeedLimit` dan 4 señales y 5 carteles por ciclo sin problema. | FACT (NexusLab, 2026-12-12). |
| J26 | **El juego no se pausa al perder el foco** (en pantalla completa se minimiza, pero el plugin sigue escribiendo). | FACT (2026-12-12: `GetData.txt` y NexusLab se actualizan con el usuario en otra ventana). |
| J27 | **No hay «plugin global» del juego.** `Railworks_GetData_Script.lua` lo ejecuta la app *TSClassic Raildriver and Joystick Interface* (`Documents\TSClassic Raildriver and Joystick Interface V3.3.0.9`): sustituye el script principal de cada locomotora por un envoltorio que carga el original (`.out.rdbak`), hace `require("plugins/Railworks_GetData_Script")` dentro del script de la locomotora y llama a `getdata()` tras cada `Update`; con `GetIsPlayer` pone `Active` a 1. Eso explica J4 (getdata y no Update) y J23 (una copia por vehículo con el script parcheado). **Solo corre en trenes parcheados**: hoy 206 scripts en unos 40 productos (Cross City, Washington–Baltimore con el Acela, ICE T…). El plugin comparte las variables globales del script de la locomotora (de ahí el prefijo `Lab_`). | FACT (desensamblado de `Class323_Main_DMS.out` con `luac -l`, 2026-12-12). |
| J28 | La misma app guarda en `FullEngineData\<proveedor>\<producto>\<loco>.txt` todos los mandos de **861 locomotoras** instaladas: nombre, mínimo, máximo, valor por defecto y muescas, más el script de motor. Es el catálogo de R-03 ya hecho. | FACT (2026-12-12). Comprobado el mismo día (R-03): las 861 fichas coinciden con su blueprint; la app solo ordena las muescas por valor y, con un mando repetido, toma la última definición. |
| J29 | **La zona de parada es el andén de `Tracks.bin`:** la zona de `IsAtDestination` mide lo mismo que el marcador «Marker - platform» de `Networks/Tracks.bin` (5 andenes, ±4 m), y el marcador de `scenarios.db` está en su centro (≤ 5 cm). `nexus5.lab.vias` saca los andenes y la geometría de la vía de cualquier ruta. | FACT (2026-12-12, R-01). |
| J30 | **`getNearPosition` es el centro del primer coche**, no la punta: δ ≈ 12 m por detrás en la 323 (9,9–14,0 m). Parar bien es tener el tren entero dentro del andén. | FACT (2026-12-12, R-01). En la 377/2, unos 10 m (J54). |
| J31 | **El origen de `NX/NZ` flota:** cuando el tren se aleja unos 500 m, uno o los dos ejes saltan exactamente ±1024 m, a veces los dos a la vez. El seguidor de tesela lo sigue bien, pero necesita la tesela inicial. La red de `Tracks.bin` la da sin el escenario (`Red.teselas_posibles`: la única tesela que deja el punto sobre la vía). Con eso, la distancia por la vía hasta el andén coincide con el odómetro (error ≤ 0,2 %). | FACT (2026-12-12, R-01, 2 capturas de Cross City). |
| J32 | **El mapa de teclas dice qué hace cada mando:** el blueprint del motor nombra su mapa (`ExpertRemapper`) y el `InputMappers\*.bin` da el mando de cada tecla (`A`/`D` tracción, `'`/`;` freno de tren…). Con eso y las palancas del blueprint, `nexus5.herramientas.funciones` reconoce la tracción, el freno de servicio y su sentido en 583 de 649 vehículos con cabina. | FACT (2026-12-12, R-03, sin juego). |
| J33 | **El signo de `Gradient` depende del sentido en que está dibujado cada tramo de vía**, no del tren ni de la cabina, y cambia a mitad de ruta. Pendiente del tren (+ = subida) = `grad × sentido` (`PosicionEnVia.sentido`). La altura `ny` lo comprueba: `100·Δny/Δs` da la misma pendiente, en %. | FACT (2026-12-12, R-04, 323 y Acela, dos rutas; 99 % de los ciclos). |
| J34 | **La puerta del coche de cabeza solo abre si la punta no pasa del final del andén:** abre en 5 paradas con la punta 3 m o más por dentro, y no abre en 4 con la punta de 2,6 a 25 m por fuera. Con 2,6–6,6 m de más, el resto del tren abre igual (`DoorInterlock` 1→0). | FACT lo medido; INFERENCE la regla (2026-12-12, R-01, 323). |
| J35 | **El freno del Acela tiene memoria:** si la tubería de aire sube (al aflojar un poco, o al pasar de 0,4 a 0,6), el freno se suelta del todo y no vuelve hasta recargar en 0 o vaciar más. La muesca 0,8 es «Handle Off»: no frena ni recarga. La más fuerte de servicio es 0,4 (0,71–0,80 m/s²); 0,6 directo desde suelto frena igual, no más. Otros 21 vehículos americanos tienen un servicio más allá de «Suppression» (`nexus5.herramientas.frenos`); en la P42DC no se suelta (J36). | FACT lo medido; INFERENCE el mecanismo (2026-12-12, R-07, 2 capturas). |
| J36 | **El freno de la P42DC no se suelta más allá de «Suppression»:** de 0,77 a 0,90 no cambia nada (84 psi en la tubería, 92,8 en el cilindro). Al soltar del todo, el cilindro tarda 24 s en vaciarse y los primeros 6 s el tren frena igual. Si se vuelve a frenar sin recargar, la misma palanca frena más. | FACT lo medido; INFERENCE la regla de la recarga (2026-12-12, R-07, 1 captura). |
| J37 | **Si el script de la locomotora falla, el plugin no corre:** el envoltorio de la app llama al `Update` original y después a `getdata()`. En la P42DC el original falla en cada fotograma desde que una señal le manda un límite que no es un número. Se evita envolviendo `previous_update` con `pcall` desde el propio plugin. | FACT (2026-12-12, R-02, error recogido en el juego; que el dato venga de la señal es INFERENCE). |
| J38 | **El límite vigente ya cuenta la cola:** `GetCurrentSpeedLimit(1)` baja en cuanto la punta pasa el cartel y solo sube cuando ha pasado el tren entero (144–145 m en la 323, 205–208 m en el Acela). V5 no necesita la protección de cola de V4. | FACT (2026-12-12, R-06, 39 cambios en 5 capturas). |
| J39 | `os.time()` en el Lua del juego avanza de 128 en 128 segundos, por J24. Solo no sirve para distinguir dos cargas seguidas. | FACT (2026-12-12: las 52 sesiones del laboratorio son múltiplos de 128). |
| J40 | **En la 323 se ve cuándo frena el propio tren** (AWS sin atender, hombre muerto, puertas abiertas): el mando interno `TrainBrakeControl` pide más que la palanca durante 3 ciclos o más. El AWS sin atender frena a los 3,7 s. En el Acela está sin ver: sus sistemas van desconectados. | FACT (2026-12-12, R-08, 33 310 ciclos; lo de los 3,7 s, un solo caso). |
| J41 | **`SetControlValue` desde el plugin mueve la palanca de la 323 y el freno la sigue,** desde las dos cabinas. La palanca del HUD del juego no se mueve con ella. Cada cabina es un vehículo: al cambiar, el plugin empieza otra sesión. | FACT (2026-12-12, humo del plugin de V5; lo del HUD lo vio el usuario). |
| J42 | **El juego no aplica las pendientes suaves.** Un coche en una pendiente de menos de un 0,75 % rueda y frena como en llano; a partir de ahí cuenta entera (0,106 m/s² por cada 1 %). Se mira coche a coche. Con esto el error al predecir la deceleración baja de 0,024 a 0,002 m/s². | FACT en la 323 (3 capturas, 8 042 puntos; ajustando con dos se predice la tercera). El umbral está entre 0,70 y 0,80. Para otros trenes y rutas, INFERENCE (R-07). |
| J43 | **`Gradient` se lee en la punta del tren,** no en el centro del primer coche: su signo cambia 11–12 m antes de que `getNearPosition` llegue al empalme de los dos tramos. Explica casos sueltos con el signo contrario de J33: contándolo, 474 de 474 bien. | FACT en la 323 (2026-12-12, dos empalmes medidos y dos capturas comprobadas con la altura). |
| J44 | **Las clotoides de `Track Tiles` se pueden dibujar exactas:** la curvatura es `Sharpness` por la distancia al punto recto (`L0` al empezar; crece o mengua según `TraversalSign`), hacia el lado `−CurveSign · TraversalSign`. Antes la última de cada tramo se dibujaba recta y acababa hasta 6,8 m fuera de su sitio, y V5 perdía el andén en plena frenada. Ahora el peor empalme de la red queda a 0,64 m. | FACT (2026-12-12, 534 clotoides y 1280 empalmes de Cross City). |
| J45 | **En Cross City, tres andenes de parada son más cortos que la 323 doble** (144,2 m): Bournville Platform 2 (141 m), New Street 12A (131 m) y 08A (51 m). Ahí V5 avisa y para el jugador (0006). | FACT (2026-12-12, `lab.conducir`). |
| J46 | **`GetAcceleration` cambia de signo con la cabina; la velocidad no.** En la primera cabina de la 323, aceleración y cambio de velocidad van igual (7364 ciclos a 1); en la otra, al revés (9604 a 0). V5 saca la deceleración de la velocidad: filtradas, se separan 0,02 m/s² (p99). | FACT (2026-12-13, sesión 30). |
| J47 | **En una bajada del 2,63 % la pendiente empuja menos de lo que sale de J42:** unos 0,096–0,100 m/s² por cada 1 %, y no 0,106. La teoría (g) da 0,098. El error va del lado seguro y no se cambia `fisica.json` por una sola cuesta. | INFERENCE (2026-12-13, bajada a Bromsgrove). |
| J48 | **La palanca de la 323 se queda entre dos muescas si el plugin se lo pide,** y el freno la sigue en proporción: el cilindro va a 1,2 · 1,7 · 2,3 · 2,9 · 3,5 bar con −0,25 · −0,375 · −0,5 · −0,625 · −0,75. Cuánto decelera en las intermedias no se ha medido. | FACT (2026-12-13, sesión 33, parado). |
| J49 | **En este PC el juego se ejecuta como administrador** (`RUNASADMIN` en `RailWorks64.exe`), y Steam y V5 no. Con el juego delante, ni `GetAsyncKeyState` ni `RegisterHotKey` recibieron ninguna tecla. Saldrían quitando esa marca o arrancando V5 como administrador: sin probar. | FACT lo primero; INFERENCE la causa (2026-12-13, sesión 33). |
| J51 | **La 323 sencilla (72 m, 132 t) frena como la doble (264 t)** con cada posición de la palanca: −0,25 · −0,30 · −0,40 · −0,50 · −0,55 dan 0,38 · 0,45 · 0,60 · 0,75 · 0,83 m/s², lo de `fisica.json` (medido con la doble) al centésimo. Es lo esperable: el freno de cada coche va con su propio peso, así que la deceleración no depende de cuántos coches haya. V5 paró con esa física en 6 andenes a 4,6–5,5 m. | FACT (2026-12-17, sesiones `20261217T004105`, `002531` y `005808`, 2N99, informe con la palanca quieta, descontando el rodar y la cuesta). Para un mercancías, con la carga cambiando la masa, no vale sin medir. |
| J52 | **La 377/2 (4 coches, 168 t) frena según la velocidad:** suma aire y eléctrico con la misma palanca. B1 · B2 · servicio máximo dan 0,456 · 0,726 · 1,13 m/s² de 4,4 a 13 m/s; 0,358 · 0,579 · 0,912 a 27 m/s; y solo el aire, 0,333 · 0,555 · 0,887, por debajo de 3,2 m/s. B1, también a 39 m/s: 0,331. | FACT (2026-12-18, sesiones 47 a 49). B2 y servicio máximo a más de 27 m/s, sin medir. |
| J53 | **En la 377/2 el freno interno no marca lo mismo que la palanca:** 0,4 · 0,6 · 0,9 · 1,0 con 0,25 · 0,5 · 0,75 · 1. Entre dos muescas, al aflojar, no cambia hasta llegar a la siguiente. Con las puertas abiertas marca 0,9 aunque la palanca esté a 0,25. | FACT (2026-12-18, sesiones 47 y 49). Con el AWS o el hombre muerto, sin ver. |
| J54 | **La distancia del centro a la punta sale sin andenes:** `Gradient` se lee en la punta (J43) y la altura en el centro, así que el desfase en un cambio de pendiente es esa distancia. En la 377/2, 9,8–10,5 m en cinco cambios; medio coche son 10,06. En la 323 da 12,4 (12 medidos). Su pendiente: 0,098 m/s² por cada 1 %, la de la teoría; una del 0,3 % no cuenta. | FACT lo medido (2026-12-18, sesión 48); INFERENCE que valga para otros trenes. |
| J55 | **Del centro a la punta, quizá 0,5–1 m más de lo que usa V5:** buscando el desfase con el que mejor encajan la altura y la pendiente de todo el viaje salen 13,0 m en cinco sesiones de la 323 (V5 usa 12) y 10,5 en dos de la 377/2 (usa 10). Si es así, la punta queda ese tanto más cerca del final del andén de lo que dice V5: en un andén normal no se sale; en uno justo (Bournville, punto a 0,2 m), unos decímetros. | FACT el encaje (2026-12-20, sesión 53); INFERENCE que sea la distancia. No se cambia nada: falta mirar una parada a ojo. |
| J56 | **Mover una palanca con el plugin no avisa al script de la locomotora.** Con la tecla, el juego llama a `OnControlValueChange`; con `SetControlValue`, no. En la Class 143 el freno se aplica solo ahí (0,25 → 0,48 · 0,5 → 0,575 · 0,75 → 0,70; con 1 en marcha, emergencia): con el plugin, la palanca a 0,75 y el cilindro a 0 bar; con la tecla, 3,61 bar. La 323 y la 377/2 no lo necesitan. | FACT el fallo (tres sesiones del 2026-12-20) y el script (desensamblado); FACT que avisar lo arregla (contrato 5.2, `20261220T141922`: 1,05 m/s² con 0,75). |
| J57 | **La Class 143 no frena igual en todas las sesiones.** Con la misma palanca y el mismo `TrainBrakeControl`: 1,13 y 2,20 bar (0,329 · 0,641 m/s²) en las dos de medir, en la cabina DMSL; 1,32 y 2,39 bar (0,39 · 0,71) en el primer viaje, en la DMS. Dentro de cada sesión no cambia nunca. `fisica.json` lleva los de la DMSL, los flojos. | FACT lo medido (2026-12-20); INFERENCE que sea la cabina: cada una tiene su script (`class143EngineScriptDMS` la DMSL, `class143EngineScript` la DMS), pero también cambió el escenario. |
| J50 | **En la 323, si frena el propio tren, no suelta hasta que la palanca está a 0.** `DVDAlarm` avisa 5 s antes de que frene el hombre muerto. | FACT (captura `20261212T004803`, tres frenadas; R-08). |

---

## 2. Lo que enseñó V4

### 2.1 Lo que funciona y hay que conservar

| # | Qué | Evidencia |
| --- | --- | --- |
| V1 | ARM y AUTO de frenado mandan muescas reales por `SendCommand.txt` (323, 350, 390, Acela, ICE T). | FACT (validado en el juego, arquitectura V4 § 8). |
| V2 | Soltar el freno necesita a veces **varias líneas** (ICE T: `SimpleThrottle:0`, `VirtualBrake:0`, `TrainBrakeControl:0`). | FACT (guía IPC § 3.2). |
| V3 | La deceleración por muesca depende de la **velocidad** (Acela: dinámico arriba, aire abajo); por eso V4 aprende por bandas alta/media/baja. | FACT (P3.7, `TIPOS_DE_FRENOS.md`). |
| V4 | Hay **391 frenadas reales** en `backend/data/brake_events.json`: 323 (227), Acela (46), 350 (40), 377 (38), 390 (19), ICE T (17). Unas 105 están contaminadas por tests (`loco` vacío, `DETECTING...`, `test_post_fix`). | FACT (2026-12-11). |
| V5 | Golden tests de `planBrake` contra V3 y 213 + 184 tests en verde. | FACT (PENDIENTES.md). |
| V6 | Tipos de freno vistos: combinado (323, 375, 450), aire separado (BR189, Class 66), EP (390), PZB/LZB (BR442), separado tracción/freno (Acela, ICE T). | FACT (`TIPOS_DE_FRENOS.md`). |

### 2.2 Lo que falló y por qué (para no repetirlo)

| # | Problema | Causa | Qué hace V5 |
| --- | --- | --- | --- |
| P1 | **Distancia a la parada**: depende del OCR del HUD (anclas, correcciones, rechazos, deriva del odómetro, botón «Anclar OCR»). Es el subsistema más grande (`station_distance.py` 576 líneas + `ocr_hud.py` 358) y el más frágil. | J9: el juego no la da en Lua. | Investigarla de raíz antes de escribir nada (R-01). El OCR queda como respaldo. |
| P2 | En la sesión del 2026-12-11 (Washington–Baltimore, AUTO) `distanceM` fue `-1` **todo el trayecto** tras salir de Baltimore: sin plan de parada. | El ancla OCR solo se toma con las puertas o parado ≥ 5 s. | Ídem P1. |
| P3 | **Lógica duplicada**: AUTO decide en el navegador (`useAutoCommand`) o en el backend (`auto_loop` + sidecar Node + `autoCommandDispatch.ts`). Muchos fallos F1–F25 viven en las costuras (sidecar, WS, reconexión). | Tres lenguajes y dos procesos en el bucle de control. | Un proceso Python decide; el panel solo lee (principio 6). |
| P4 | **Mandos repetidos**: el 2026-12-11 salieron **303 mandos en 11 min**; «Mantener freno en andén» se reenviaba cada 0,5 s (120 veces), y «Aplicar B3» 131 veces. | El reenvío (reassert 500 ms) se repite mientras el juego no refleja el mando como espera el agente. | Orden con número y eco del plugin: se reenvía solo si el plugin no la ha aplicado (R-02). |
| P5 | **Mandos huérfanos**: `SendCommand.txt` o `NexusApplyCommands.flag` que quedan de una sesión bloquean al jugador. El 2026-12-11 el `.flag` seguía en `plugins\` después de cerrar. | El permiso para mandar es un fichero que alguien tiene que borrar. | Las órdenes caducan por tiempo del juego (principio 7). |
| P6 | **Cadenas de carteles y estación cerca de un cartel** (90→75→25; estación a < 350 m) necesitaron reglas especiales (`cluster`, prioridad Señal → Límite → Estación). | Se elige **un** objetivo por prioridad. | Árbitro por **deceleración necesaria** (TSW6 V3, A1): cada objetivo pide la suya y manda la mayor. Las cadenas salen solas. |
| P7 | **Signo del gradiente** por botón manual. | J12. | Calibración automática (R-04). |
| P8 | **Perfiles**: 107 JSON en `profiles/` + 2 en `profiles/nexus/trains/`, con herencia (`extends`), géneros y variantes duplicadas (`br442_mapper_expertt`, `_stopgoo`). F1/F2 eran perfiles mal resueltos. | Escritos a mano, sin esquema. | Carpeta por tren generada por herramientas + esquema JSON (R-03). |
| P9 | **Logs**: solo se guardan los 5 últimos; el JSON lleva `indent=2` (8,3 MB, 334 000 líneas en 13 min); el log de hoy empieza con un tick de **datos de prueba** (Class 323, «Ashford», 67 mph) y con `session_start` y `session_end` duplicados. | Log pensado para depurar, no como activo. | Dos logs JSONL enlazados por número de ciclo (TSW6), sin rotación destructiva (principio 8). |
| P10 | **Tren acoplado** (350 doble): paró 300 m antes. | INFERENCE: masa/longitud no entran en el plan; stats de unidad simple. | El modelo de frenado usa la formación (R-07). |
| P11 | `brake_events.json` mezcla frenadas de tests con las del juego. | Los tests escriben en el fichero real. | Los tests no tocan datos reales (directorio temporal siempre). |

### 2.3 Tamaño de V4 (para comparar)

FACT (2026-12-11): backend Python 7 778 líneas con tests; TypeScript (kernel, agente, UI) 10 847 con
tests; Lua 518. Tres `package.json`, un `requirements.txt`, sidecar Node lanzado desde Python.

---

## 3. Lo que enseñó TSW6 V3 (aplicable aquí)

FACT salvo indicado (`C:\Users\doski\TSW6\V3\plan\`, 2026-12-05 a 2026-12-09).

| # | Lección | Dónde |
| --- | --- | --- |
| T1 | **Laboratorio primero**: un mod que lee todo + un panel para ver los datos antes de cerrar la arquitectura. Cambió decisiones (0005, 0006). | PLAN Fase L |
| T2 | **Oráculo por resultados y episodios**, no por paridad tick a tick: el replay del sistema viejo no era lo que hizo en el juego. | ADR 0008 |
| T3 | **Núcleo puro** `paso(memoria, lectura, piezas) → (memoria', orden, traza)`: permite replay y simulador. | arquitectura.md § 1 |
| T4 | **Árbitro por deceleración necesaria** con histéresis, techo y modos. | arquitectura.md A1 |
| T5 | **Simulador de bucle cerrado** con `fisica.json` medida: 144/144 paradas a ±2 m en 46 episodios, 0,78 m/s² de máximo (V2: 1,62) y 0 emergencias (V2: 5) antes de tocar el juego. | Fase 3 |
| T6 | **El plugin cruza las muescas** reaplicando la orden; Python usa `muescas.json` leídas del juego. | ADR 0009 |
| T7 | **Contrato versionado** con el mod (saludo, catálogo, config, ciclo, orden, confirmación). | contrato-mod.md |
| T8 | En vivo, por pasos: **solo mirando** → informe y replay → **mandar** (F8 para parar) → **el jugador toma la palanca** (cede y vuelve) → medir → panel. | Fase 5, ADR 0011 |
| T9 | **Dos logs** (conducción 1/s; técnico por ciclo) enlazados por `seq`, y un **panel HTML solo de lectura** en la segunda pantalla. | ADR 0007 enmienda |
| T10 | **Pausa** detectada por física congelada y hora del juego quieta: el núcleo no decide en pausa. | arquitectura.md § 3.2 |
| T11 | Configuración por capas (servicio → formación → tren → ruta → usuario) con esquemas JSON. | estructura.md § 5 |
| T12 | Herramientas de mantenimiento: ruff, pyright, pytest, `import-linter` (capas), límites de lo que crece, `uv.lock`, CI en Linux y Windows. | mantenimiento.md |
| T13 | Lo que no funcionó a la primera: adelantar el segundo tren antes de ver el primero en el juego (se cambió el orden); datos del HUD que llegan vacíos (R-16). | PLAN Fase 4/5, R-16 |
| T14 | Lo que en TSW6 V3 no depende del juego ocupa unas 3 900 de sus 8 800 líneas: `nucleo` 1 307, `politicas` 270, `mando` 241, `simulador` 651, `panel` 721, `config` 668. Los adaptadores del mod (1 020) y casi todas las herramientas (3 257) son de TSW6. Tests: 4 527 líneas. | FACT (cuenta del 2026-12-11). Cuánto de `nucleo` es independiente de verdad: revisar en D.2. |

---

## 4. Lo que no sabemos (resumen)

Cada punto tiene su investigación en [investigaciones/](investigaciones/README.md):

1. ~~Cómo saber la distancia a la parada sin OCR~~: por la vía ([0004](decisiones/0004-distancia-a-la-parada.md)). Falta el andén
   más corto que el tren (R-01).
2. ~~Qué permite el Lua 5.0 del juego para un contrato fiable~~: contrato 5.0. Faltan `rename` y la captura sin RailDriver (R-02).
3. ~~Cómo sacar mandos, muescas y rangos de cada tren sin escribirlos a mano~~: la 323 sale entera. Faltan la Class 350 y el
   ICE T (R-03).
4. ~~Cómo saber el signo del gradiente sin botón~~: por el sentido del tramo de vía (J33) (R-04).
5. ~~Cuánto vale V4 como oráculo con tan pocos logs~~: solo para la suavidad, no para dónde para (R-05, cerrada).
6. Cuántos carteles y señales se pueden ver por delante: para la 323, resuelto; faltan Alemania y la WCML (R-06).
7. Qué modelo de frenado basta para cada tipo de freno, y cómo entra la formación: la 323, medida, y la sencilla frena como
   la doble (J51); la 377/2, por bandas de velocidad (J52); faltan los otros frenos (R-07).
8. ~~Qué sistemas de seguridad hay que respetar en la v1~~: [0007](decisiones/0007-seguridad-y-cesion.md) (R-08).
