# 0004 — Distancia a la parada: por la vía, con la red de `Tracks.bin`

- **Estado:** Aceptada (2026-12-12, por el usuario, tras las pruebas con juego 1 y 2)
- **Fecha:** 2026-12-12
- **Pregunta de origen:** PREGUNTAS § C.2
- **Investigaciones relacionadas:** R-01 (y R-02 para el plugin)

## Contexto

- FACT: la distancia a la parada fue el fallo más grande de V4. El plugin da `StationDistance:-1`
  (J9), V4 vive del OCR del HUD (P1), y el 2026-12-11 se quedó sin distancia todo el trayecto tras
  Baltimore (P2).
- FACT: `GetNextStation` no funciona en el plugin y `getFarPosition` da nil o 0 en la 323 (R-01).
- FACT (J31): `NX/NZ` del plugin, más la tesela que da la red de la ruta, sitúan al tren en la vía
  a 0,02 m de mediana (p99 0,7 m) en 21 834 ciclos. No hace falta el escenario para saber la tesela.
- FACT (J29): la zona que acepta el juego (`IsAtDestination`) es el marcador de andén de
  `Networks/Tracks.bin`, con sus dos extremos y su longitud. El punto de `scenarios.db` es su
  centro, sin extremos.
- FACT (J30): `getNearPosition` es el centro del primer coche (δ ≈ 12 m por detrás de la punta en
  la 323). La parada buena es el tren entero dentro del andén.
- FACT (R-01): la distancia por la vía con la red de `Tracks.bin` (nodos, desvíos sin pasar de rama
  a rama) baja igual que el odómetro, con un error de −0,03 % a −0,21 % en 9 aproximaciones de 750 a
  2000 m. Reproduce todas las paradas de las sesiones (3) y (4), incluidas las pasadas. La línea
  recta, en cambio, se queda un 32 % corta a 2 km.
- FACT (R-01): las paradas del servicio casan por nombre con los marcadores de `Tracks.bin` (11 de
  11 en «Morning Rush Hour»), así que se sabe qué andén toca.
- FACT: cuesta 1,1 s cargar la red de una ruta ya convertida (la conversión con `serz` se hace una
  vez por ruta). Por ciclo, situar el tren cuesta 0,09 ms y la parada siguiente con su distancia,
  0,04 ms de mediana (máximo 6 ms).
- FACT (2026-12-12, sin juego): `NX/NZ` caben sobre la vía en más de una tesela en el 14 % de los
  puntos de Cross City y en el 57 % de los de Washington–Baltimore (hasta 9). Llevando todas a la vez
  y quitando las que se salen de la vía o la cruzan al avanzar, queda una sola en 280 m como mucho
  (casi siempre en 5 m) desde el inicio y desde cada parada de 6 escenarios simulados.
- FACT: en los escenarios, un punto con `MinSpeed` > 0 no es una parada aunque tenga `Waypoint` 0
  (520 en 443 escenarios, ninguno de recoger pasajeros; p. ej. «CP Avenue Track 2» del Acela).
  INFERENCE: se pasa en marcha.
- FACT (2026-12-12, con juego): en el sentido contrario (Redditch → Longbridge) el error frente al
  odómetro es de 0,14 % como mucho entre 1 y 4 km, y δ vuelve a salir 12 m. Si la punta pasa 2,6 m
  del final del andén, la puerta de cabeza ya no abre (J34).
- FACT (2026-12-12, con juego): con el Acela en Washington–Baltimore, el error es de 0,12 % como mucho
  entre 1 y 4 km, δ ≈ 10 m (la mitad de la cabeza tractora) y la tesela se resuelve bien.
- UNKNOWN: qué hacer si el tren no cabe en el andén
  (New Street 08A mide 51 m y el tren 144 m); los desvíos en los que el camino más corto no es el que lleva el tren;
  `CurrentSave` en vivo; la precisión de lat/lon de la DLL.

## Opciones consideradas

1. **OCR del HUD, como V4.** Funciona a veces. Es frágil (P1, P2) y depende de la resolución y del
   HUD.
2. **Línea recta al marcador de `scenarios.db`.** Simple, pero un 32 % corta de lejos, y sin
   extremos del andén no se sabe dónde parar.
3. **Odómetro desde un punto conocido más una tabla de la ruta a mano** (V3, abril). Acumula error y
   hay que mantener una tabla por ruta.
4. **`CurrentSave` o `DestinationDistance` del escenario.** `CurrentSave` no se ha visto en disco y
   `DestinationDistance` solo vale para el destino final. Sin medir.
5. **Por la vía, con la red de `Tracks.bin` y la posición del plugin (propuesta).** Python carga
   la red de la ruta al empezar, sitúa el tren en la vía con `NX/NZ` y mide por la vía hasta el
   andén de la parada siguiente del servicio. Es lo que hacen `nexus5.lab.vias` y
   `nexus5.lab.itinerario`.

## Decisión

**Opción 5.** En V5:

- **Quién calcula:** el núcleo en Python. El plugin solo manda `NX/NZ` y `v`, como ya hace el
  contrato `lab-1`. La red (`Tracks.bin` y `Track Tiles`, convertidos con `serz`) se carga una vez
  por ruta y se guarda en `datos/rutas/<id>/`.
- **Qué parada toca:** la siguiente del servicio del jugador (`Scenario.bin`), unida por nombre al
  marcador de `Tracks.bin`.
- **Qué es `dist_parada_m`:** metros por la vía desde la punta del tren hasta el punto donde debe
  quedar la punta. La punta es el punto de `getNearPosition` más δ (la mitad del primer vehículo,
  12 m en la 323, a confirmar con otro tren). El punto objetivo es el final del andén en el
  sentido de la marcha menos un margen. Ese margen es el menor de 5 m y la mitad de la holgura
  (longitud del andén menos longitud del tren), para que la cola también quede dentro. En Chester
  Road la holgura es de 6 m.
- **Cuándo se fía.** Hacen falta todas estas condiciones:
  - una sola tesela posible (con las candidatas que siguen vivas al moverse el tren, no ciclo a
    ciclo);
  - el tren a menos de 3 m de la vía;
  - el sentido conocido (se ha movido al menos 3 m desde que arrancó o desde que cambió de
    sentido);
  - un camino hasta el andén;
  - que la distancia no se separe del odómetro más de un 2 % (o 20 m) desde la última comprobación.
    Si se separa, es que el tren ha cogido otro camino en un desvío: se vuelve a calcular y la
    distancia se marca como dudosa.
- **Si no se fía:** V5 no frena para parar solo. Avisa y deja la parada al jugador, en vez de
  inventarse una distancia como V4.
- **La comprobación la da el juego:** `IsAtDestination` en el plugin confirma que el tren está en
  la zona, y la apertura de puertas (`DoorInterlock` y la puerta del lado del andén) confirma la
  parada. El OCR no entra en V5.

## Consecuencias

- Desaparece la dependencia del OCR y del HUD. V5 necesita en cambio `serz.exe` del juego y
  convertir cada ruta la primera vez (fuera de `RailWorks`).
- Vale para cualquier ruta con `Tracks.bin` y paradas con marcador; las que no lo tengan quedan
  sin parada automática, a la vista.
- Sigue dependiendo de que el plugin corra (`NX/NZ`). Hoy eso pasa por la app del RailDriver
  (J27), y es una decisión aparte.
- Pruebas en el juego (lo que queda se comprueba ya aceptada la decisión):
  1. ~~el sentido contrario~~: hecho el 2026-12-12 (Redditch → Longbridge);
  2. ~~otro tren y otra ruta~~: hecho el 2026-12-12 (Acela, Washington → BWI). La parada
     buena, también (prueba 4): la punta a 12,3 m del final por la vía y «unos 12» a la vista;
  3. una parada con V5 frenando sola en la Fase 4.
- Al empezar puede haber varias teselas posibles: hay que esperar a que el tren se mueva (hasta
  unos 300 m) o usar la posición inicial del escenario (`nexus5.lab.escenario`).
