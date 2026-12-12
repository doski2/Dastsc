# R-03 — Mandos, muescas y rangos de cada tren sin escribirlos a mano

- **Estado:** abierta (2026-12-11)
- **Pregunta:** PREGUNTAS § B.2, B.3
- **Relacionadas:** LO_QUE_SABEMOS J13–J15, J18, P8

## Qué se sabe

- FACT: V4 tiene 107 perfiles + 2 en `profiles/nexus/trains/`, escritos a mano con
  `nexus-debug.py`, `nexus-profile-wizard.py` y captura manual de muescas (`notch_capture.py`).
- FACT: la DLL lista los mandos de la cabina y sus mínimos/máximos (J15).
- FACT: `serz.exe` convierte los blueprints `.bin` a XML. Los blueprints de motor de TSC suelen
  describir los mandos (contenedor de controles, `InputMapper`, muescas). INFERENCE: ahí están los
  nombres, rangos y posiciones de muesca.
- FACT: soltar el freno puede necesitar varias líneas (ICE T, V2 de LO_QUE_SABEMOS).

## Qué hay que medir

1. Con la 323, el Acela y el ICE T: volcado de la DLL (`catalogo_dll`) y del blueprint (`blueprint`).
   ¿Salen los mismos nombres? ¿Salen las muescas (valor y nombre: B1, B2, «Initial», «Lap»)?
2. Comparar con `profiles/class323.json`, `acelaexpressexpert.json` e `icet.json`: qué saca la
   herramienta y qué no.
3. Qué mando es «el freno de servicio» y cuál «la tracción» en cada uno, y cómo se reconoce sin
   `if` (tipo de freno de `TIPOS_DE_FRENOS.md`: combinado, separado, EP, aire).

## Resultados sin juego (2026-12-11)

- `nexus5.lab.blueprint <Engine\*.bin> --muescas` saca de la 323 cada mando con su rango y sus
  muescas con nombre y valor: `ThrottleAndBrake` −1..1 (Emergency −1, Brake 3 −0,75, Brake 2 −0,5,
  Brake 1 −0,25, Off 0, Power 1–4 de 0,25 a 1), `Reverser`, `UserVirtualReverser` y
  `TrainBrakeControl` (Release 0, GraduatedSelfLap 0,001). El perfil de V4 `class323.json` no tiene
  esos valores.
- Con `--seguir` sigue el `EngineSimFile`. El juego usa `Simulation\t\Class 323 Engine
  Simulation.bin` (2021): `MaxPower` 750, tracción `MaxForce` 40, `MaxSpeed` 100,
  `MaxContinuousForce` 3510, freno dinámico 1100, `MaxForcePercentOfVehicleWeight` 150 y masa del
  motor 46. **Ojo:** el `.xml` suelto de `Simulation\` (fecha de junio de 2026, no lo puso el juego)
  dice otra cosa (35 / 91 / 4,5). Hay que fiarse solo del `.bin` al que apunta el blueprint.
- Falta: el Acela y el ICE T (¿sueltos o dentro de un `.ap`?) y comparar con `dll`.

## Fichas de la app frente a los blueprints (2026-12-12, sin juego)

`python -m nexus5.lab.fichas_app --todas` lee las 861 fichas de `FullEngineData` de la app del
RailDriver (J28) y las compara mando a mando con `blueprint.mandos` del `.bin` que cita cada ficha
(todos sueltos en disco, ninguno dentro de un `.ap`):

- **La app copia el blueprint.** Coinciden las 861 en nombre, mínimo, máximo, valor por defecto,
  muescas (con nombre y sin nombre), número de muescas y si el mando se queda en muesca. Hay dos
  diferencias de forma:
  - la app **ordena las muescas por valor** (99 mandos, todos de la Class 350 de Cross City);
  - si un mando está **repetido en el blueprint** con valores distintos, la app se queda con la
    **última definición**. Pasa en 80 locomotoras: `AWS` en las 350 y la 444, `TVM_Display` en
    los TGV, `SpeedometerKPH` en el ICE TD y la BR648.
- Hay nombres con **espacios al final** («Sander » en la EMD F7 B): son parte del nombre y así hay
  que pedirlos al juego. `blueprint.mandos` ya no los recorta.
- **Con el juego (323):** los rangos de la DLL en la captura de la sesión (4) coinciden con la
  ficha en los 95 mandos que dio la DLL (la ficha tiene 96).
- `blueprint.mandos` saca además `DefaultValue`, `NumberOfNotches` y `RestInNotchedPosition`.

Conclusión: para un tren nuevo no hace falta la app. El blueprint del motor ya da el catálogo de
mandos y muescas, y la app solo sirve para saber qué `.bin` es el motor de cada locomotora.

Falta:
- saber qué definición usa el juego cuando un mando está repetido. La prueba más fácil es la Class
  350 en Cross City, con `AWS`, comparando con la lista de la DLL.

## Tracción y freno de servicio de cada tren (2026-12-12, sin juego)

`python -m nexus5.lab.funciones <loco>` (o `--todas`) responde al punto 3 de «Qué hay que medir»
sin mirar los nombres de los mandos de cabina. Usa lo que el juego dice en sus ficheros:

1. **El mapa de teclas.** FACT: el blueprint del motor nombra su mapa (`ExpertRemapper`) y el mapa
   (`InputMappers\*.bin`, 159 en `Assets`; `nexus5.lab.mapa_teclas`) dice qué mando mueve cada
   tecla. Las teclas de conducción son las mismas en todos: `A`/`D` tracción, `'`/`;` freno de
   tren, `.`/`,` dinámico, `]`/`[` freno de la locomotora. También da el **sentido**.
2. **Modo simple.** Los mandos con `DifficultyType` = `StopGoOnly` se descartan (`SimpleThrottle`
   casi siempre).
3. **Palanca o mando interno.** Si `PickTransformName` y `AnimationName` están vacíos, no hay
   palanca en la cabina: lo mueve el juego o el script (`Regulator` y `TrainBrakeControl` en
   casi todas las unidades).
4. **Palanca múltiple.** `cInteriorMultiRefLever` declara qué mandos mueve y en qué tramo, y da el
   neutro: en la 170, 0–0,5 es `TrainBrakeControl` y 0,5–1 `Regulator`; en la ACS-64 la parte de
   freno es solo `DynamicBrake`.
5. Si el freno de tren no tiene palanca, frena la combinada (sentido contrario a la tracción).

Resultado: de 861 vehículos, 212 no tienen cabina. De los **649 con cabina, 583 salen sin dudas**:

| Tipo | Vehículos con cabina |
| --- | --- |
| Combinada (`ThrottleAndBrake`) | 326 |
| Separada (`VirtualThrottle`/`Regulator` y `VirtualBrake`/`TrainBrakeControl`) | 255 |
| Combinada (tracción y dinámico) más freno de tren aparte | 64 |
| Sin reconocer (BR407: tracción con botones; Class 166 MOS y BR 433b: sin mandos) | 4 |

Comprobaciones:
- **Sentido del freno:** en los 414 reconocidos sin dudas que tienen muesca de emergencia, esa
  muesca cae siempre en el extremo que más frena. Ningún fallo.
- **Frente a V4:** la 323 (`ThrottleAndBrake`) y el Acela (`VirtualThrottle` + `VirtualBrake`)
  coinciden con los perfiles probados en el juego. En el **ICE T**, V4 usa `SimpleThrottle` para la
  tracción, pero es un mando del modo simple: el bueno es `VirtualThrottle`.
- La **323 no tiene `EmergencyBrake`**, aunque su mapa de teclas y el perfil de V4 lo nombren: su
  emergencia es la muesca −1 de la combinada.

Dudas que la herramienta avisa (66 vehículos):
- 36 coches con cabina copiada pero sin ninguna palanca (intermedios de las Class 395, 375 y 390…): no se
  conducen desde ellos.
- **16 combinadas 0..1 sin neutro** (Class 166, y 375 y 377 antiguas): las muescas se llaman
  «Dummy». El neutro hay que medirlo en el juego o leerlo del script.
- 7 motores cuyo mapa está repetido con contenidos distintos (BR101, SD40): cómo elige el juego es
  UNKNOWN.
- Sueltos: BR407, ES 64 F4 de MRCE, dos vehículos sin mandos y uno con un
  mapa que no existe.

INFERENCE: un motor sin mapa usa `Default_Expert`, y `StopGoOnly` significa «solo en modo simple».
Ninguna de las dos se ha probado en el juego. UNKNOWN: si el juego acepta órdenes en un mando
virtual igual que en el interno (R-02, muescas).

## Salida

Herramienta `herramientas.tren <loco>` que genera `trenes/<id>/campos.json` y `muescas.json`
(borrador revisable), y la lista de lo que sigue haciendo falta medir a mano.
