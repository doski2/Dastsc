# R-07 — Modelo de frenado por tipo de freno y formación

- **Estado:** la 323, medida (`trenes/class323/fisica.json`); abierta para la formación y para la Fase 5
- **Pregunta:** PREGUNTAS § E.1, E.2
- **Relacionadas:** LO_QUE_SABEMOS V3, V4, V6, P10; TSW6 T5 (`fisica.json` y simulador)

## Qué se sabe

- FACT: V4 planifica con 65 % de la media y 35 % del máximo aprendido por muesca, `reaction_time_s:
  3` y bandas de velocidad; no simula el llenado del cilindro ni la mezcla dinámico/aire.
- FACT: en TSW6 V3 bastó un `fisica.json` con la curva palanca → deceleración, el tiempo de
  respuesta y la deriva, medido en el lab, para que el simulador predijera bien las paradas.
- INFERENCE: el 350 doble (P10) paró 300 m antes porque usó la física de una unidad. Pero en la
  323 la deceleración simple y doble es casi igual (R-05, primer análisis): la causa puede ser otra.
- FACT (R-05): el pico de deceleración de cada frenada es ruidoso (hasta 2,7 m/s² en B3); hay
  datos incoherentes en el Acela (80 % < 40 %) y el ICE T (S6 < S3).

## Qué hay que medir

1. Con la 323: B1, B2, B3 desde 30, 50 y 70 mph en llano; tiempo hasta la deceleración estable
   (llenado) y deceleración estable. Repetir con doble unidad si el escenario lo permite.
2. Con el Acela: lo mismo en 3 bandas (dinámico frente a aire).
3. Comparar con `brake_events.json` limpio (R-05).

## El freno del Acela: se suelta solo y no vuelve (2026-12-12, prueba 2)

Captura `20261212T121413.jsonl`. Presiones en psi; muescas y simulación, de los blueprints
(`PowerCar_nd`, `AcelaPowerCarSimulation`); la mezcla, del script del motor.

**Cómo es el freno (FACT, ficheros):**
- Aire con tubería (72,5 = suelto) y depósito auxiliar, más un dinámico. El script pone siempre
  `DynamicBrake` = 0,3 × palanca por encima de 10 (unos 4,5 m/s; las unidades, deducidas de la captura).
- Muescas: 0 Release · 0,2 MinimalReduction · 0,4 Suppression · 0,6 FullService · **0,8
  NeutralHandleOff** · 0,99 Emergency. El valor **no** ordena las muescas por fuerza.
- `Effort` es solo una aguja: −70 × `TrainBrakeControl`. Marca −56 con el tren parado.

**Qué hace cada muesca (FACT, captura):**

| Palanca | Tubería | Cilindro | Deceleración |
|---|---|---|---|
| 0,2 desde suelto | 66,5 | 18,3 | 0,16–0,29 m/s² |
| 0,4 desde suelto o 0,2 | baja 21,5 desde donde esté (45,0 en marcha) | 58,7–62,8 | 0,71–0,80 m/s² |
| 0,6 **viniendo de 0,4** | **sube** de 45,0 a 51,0 | **cae de 58,7 a 0,4** | 0,12 m/s² |
| 0,8 a continuación | se queda donde está | 0,4 | 0,12 m/s² |
| 1,0 (emergencia) | 0 | 46,0 | 0,60 m/s² |
| 0,8 tras la emergencia | se queda en 15,9 | 46,0 | 0,60 m/s² |

**Lo que notó el usuario** («una vez que freno, el aire se vacía y no puedo volver a frenar si no se
llena»), segundo a segundo antes de BWI:
1. 1367 s: de 0,55 vuelve a 0,2. La tubería sube a 66,5 y el cilindro cae a 0,4. A 0,2 ya no
   frena, aunque otras veces esa misma presión daba 18,3 en el cilindro.
2. 1389 s: 0,4 frena (58,7). 1397 s: pasa a 0,6 para frenar más y **se queda sin freno**.
3. 1408 s: 0,8, nada. 1413 s: emergencia. El tren para con la punta 68 m pasada del andén.

- FACT: el depósito principal no baja de 142 en todo el viaje. No falta aire en el compresor.
- INFERENCE: cualquier **subida** de la tubería suelta el freno del todo, y no vuelve hasta que la
  tubería **baja** otra vez por debajo de donde estaba. Cada frenada sin recargar deja además menos
  presión disponible (62,8 → 58,7 → 46,0).
- FACT: se recarga solo en 0 (Release). De 37,5 a 72,5 tardó unos 5 s, y el cilindro unos 7 s en
  vaciarse. Con 0,8 no se recarga. Después de volver a 72,5, 0,2 vuelve a dar 18,3.
- INFERENCE: el dinámico apenas cuenta. Con 0,4 frena casi lo mismo a 45 m/s que a 19 m/s, y con el
  cilindro vacío y la palanca a 0,6 u 0,8 solo quedan 0,12 m/s². Contradice V3 para el Acela.

**Para V5:**
- El freno de este tren no es «palanca → deceleración»: tiene memoria. Hacen falta como entradas la
  tubería y el cilindro (`AirBrakePipePressurePSI`, `TrainBrakeCylinderPressurePSI`).
- Muescas de servicio: 0,2 y 0,4. Nunca 0,4 → 0,6, y 0,8 no es freno.
- Para aflojar, soltar del todo, esperar a 72,5 y volver a aplicar. Dejar esa recarga prevista antes
  de la parada.
- Vigilancia: palanca pidiendo freno y cilindro vacío durante más de 3 s = sin freno; avisar.

**V4:** el perfil `acelaexpressexpert` trata 0,6 y 0,8 como más fuertes que 0,4. Explica el dato raro
de R-05: en sus 46 frenadas, la mediana es 0,69 m/s² con 40 % y 0,44 con 80 %. Corregido el mismo día:
el perfil se queda con 20 % y 40 % como servicio.

**0,6 directo desde suelto (2026-12-12, prueba 4, captura `20261212T191943.jsonl`):**

| Palanca | Tubería | Cilindro | Deceleración |
|---|---|---|---|
| 0,4 desde 0,2 (3 frenadas) | 45,0 | 62,8 | 0,75–0,80 m/s² |
| 0,6 desde suelto (pasa por 0,4 en 0,4 s) | 51,0 | 62,8 | 0,73–0,80 m/s² |
| 0,4 tras aflojar de 0,4 a 0,2, sin recargar | 45,0 | 58,7 | 0,71–0,74 m/s² |

- FACT: 0,6 directo frena igual que 0,4, con el mismo cilindro. Como 0,4 → 0,6 suelta el freno, no
  compensa: 0,4 sigue siendo el servicio máximo útil.
- FACT: al pasar de 0,4 a 0,2 la tubería sube a 66,5 y el cilindro cae de 62,8 a 0,4. Repite lo de la
  prueba 2 (1367 s).

Falta medir: otros trenes con tubería de aire.

## Qué otros trenes llevan ese freno (2026-12-12, sin juego)

`python -m nexus5.herramientas.frenos --todas` clasifica los 649 vehículos con cabina por los nombres de las
muescas de `TrainBrakeControl`:

| Familia | Vehículos | Qué es |
|---|---|---|
| `proporcional` | 551 | «GraduatedSelfLap…» o «Direct»: la posición dice cuánto frena |
| `suppression` | 59 | Americanos (Acela, P42DC, P32AC, MP36PH, GP38, SD70…) y dos alemanas de terceros (GR-BR143 y GR-BR151) |
| `por_tiempo` | 28 | «Apply» con «Hold» o «Running», por el mando interno |
| `otra` | 6 | F40PH de Caltrain y Class 456 |
| `sin_nombres` | 5 | |

- FACT: solo los dos vehículos del Acela (normal y ND) tienen exactamente sus muescas.
- FACT: otros 21 tienen también un servicio más allá de «Suppression»: «ContinuousService» (P42DC,
  P32AC, GP7, GenSet, SD70MAC Academy). UNKNOWN si ahí se suelta el freno: son los primeros a medir.
- FACT: 40 tienen «Handle Off» (los dos del Acela incluidos). En dos, GR-BR143 y GR-BR151, está
  **entre** soltar y frenar (0,2).
- FACT: la 323 es `proporcional`, y en las capturas `20261212T014335` y `20261212T114527` afloja bien: al
  bajar de 0,5 a 0,25 el cilindro queda siempre en 1,15 bar. Su simulación coincide con la del Acela
  en tipo de freno, `GraduatedRelease`, `ProportionalBrake` y `TripleValve`.
- INFERENCE: el comportamiento lo decide el nombre de la muesca, no esos ajustes. Se apoya en dos
  trenes medidos.
- En `nexus5.herramientas.tren`, una posición más allá de «Suppression» ya no se da como servicio
  máximo: queda en `null` y por medir. Pasan de 377 a 373 los vehículos con el freno completo.
- V4: ningún otro perfil repite el fallo. Los de P42, P32, MP36, SD70 y ES44 no tienen muescas de freno.

## Familias de mando para la Fase 1 (2026-12-12, sin juego)

La tabla de arriba mira solo las muescas del mando interno (`TrainBrakeControl`). Cruzada con la palanca que
mueve el jugador (`nexus5.herramientas.tren`, R-03), 69 vehículos no son lo que parecían:

| Palanca | Mando interno | Vehículos | Familia |
|---|---|---|---|
| por posición | `proporcional` | 516 | `curva` |
| por posición | `suppression` | 42 | `tuberia` |
| por tiempo | cualquiera (34 `proporcional`, 17 `suppression`, 10 `por_tiempo`) | 61 | `por_tiempo` |
| por posición | `por_tiempo` (Class 221 de Avanti, BR52…) | 18 | sin familia: por mirar |
| otras, o sin freno reconocido | | 12 | sin familia |

INFERENCE: manda la palanca, porque es lo que V5 mueve. Que las 516 sean de verdad una curva solo está
medido en la 323.

## El freno de la P42DC: el 0,9 no lo suelta (2026-12-12, prueba 3)

Captura `20261212T135044.jsonl`, leída por la DLL (el plugin no escribió: R-02). 377 s, unas 10
muestras por segundo. Tubería suelta: 110 psi. Deceleraciones sin corregir la pendiente.

| Palanca | Tubería | Cilindro | Deceleración |
|---|---|---|---|
| 0,52 desde suelto | 91,3 | 66,7 | 0,79 m/s² |
| 0 durante 4 s y **0,35** sin recargar (tubería en 100,9) | 88,3 | 77,6 | 0,81 m/s² |
| 0,77 desde suelto («Suppression») | 84,0 | 92,8 | 0,84–0,88 m/s² |
| 0,90 viniendo de 0,77 («ContinuousService») | 84,0 | 92,8 | 0,82–0,85 m/s² |

- FACT: pasar de 0,77 a 0,90 **no cambia nada**: ni suelta ni frena más. El riesgo del Acela no está
  en la P42DC. Para los otros vehículos con «ContinuousService» es INFERENCE.
- FACT: en equilibrio, cilindro = 3,57 × (110 − tubería), en las cuatro filas.
- INFERENCE (dos puntos y el tope): la tubería baja 26 × palanca / 0,72 **desde donde esté** al
  aplicar, y como mucho hasta 84. Por eso 0,35 sin recargar frenó más que 0,52 desde suelto.
- FACT: al aplicar, la tubería baja 5,3 psi/s y el cilindro sube 19 psi/s: servicio máximo en unos 5 s.
- FACT: al soltar, la tubería sube 2,7 psi/s y el cilindro baja 3,85 psi/s. Desde el servicio máximo
  son 10 s para recargar y **24 s para que el freno quede libre**. Los primeros 6 s apenas se nota:
  la deceleración sigue en 0,8 m/s².
- FACT: entre 67 y 93 psi de cilindro la deceleración casi no cambia (0,79–0,88).
- Sin medir: bajar de 0,5 a 0,3 **sin pasar por 0**. En la prueba se pasó por 0.

**Frente a los mercancías (ficheros, sin medir):** GP38-2 y SD70M comparten con la P42DC la válvula
triple y la caída de 26 psi en servicio máximo. Cambian la tubería (90 psi, simple) y el aflojado,
más lento; la SD70M no afloja por grados (`GraduatedRelease` falso).

**Para V5:** en estos trenes hay que soltar mucho antes de lo que parece, y calcular la siguiente
frenada con la presión que haya en la tubería, no solo con la palanca.

## El freno de la 323 (2026-12-12, sin juego, dos capturas)

Con `historia_freno` en `20261212T004803` y `20261212T014335`, frenadas de más de 4 s, sin descontar la pendiente:

| Muesca | Cilindro | Tubería | Deceleración |
| --- | --- | --- | --- |
| B1 (0,25) | 1,2 bar | 4,6 bar | 0,36–0,39 m/s²; 0,28 en alguna a más de 15 m/s |
| B2 (0,5) | 2,3 bar | 4,2 bar | 0,72–0,76 m/s² |
| B3 (0,75) | 3,5 bar | 3,8 bar | 1,03–1,13 m/s² |
| Emergencia (1,0) | 3,8 bar | 3,3 bar | 1,24–1,30 m/s² |

- FACT: afloja por grados. De B2 a B1 el cilindro baja de 2,2 a 1,2 bar y el tren pasa a 0,38 m/s² (dos casos).
- INFERENCE: entre B1 y B2 hay un hueco en el umbral de inicio (0,45). Ver P1 en
  [comparacion-tsw6.md](../../docs/comparacion-tsw6.md).

## La física de la 323 (2026-12-12, sin juego, tres capturas)

De `20261212T004803`, `20261212T014335` y `20261212T114527` (doble, 264 t), con el freno quieto. Las cifras están en
[fisica.json](../../trenes/class323/fisica.json).

```text
deceleración = 0,325 × cilindro (bar) + 0,0068 + 0,000018 × v² + pendiente
```

- FACT: el cilindro va a 1,15, 2,31 y 3,47 bar con B1, B2 y B3, y a 3,79 en emergencia. Sube a 1,93 bar/s y baja a
  1,03 bar/s, **en línea recta y sin retraso**. De suelto a B2, 1,2 s; de B2 a suelto, 2,2 s.
- FACT: solo el freno, B1 da 0,375 m/s², B2 0,750, B3 1,126 y la emergencia 1,23. Es igual de 1 a 33 m/s. Las cifras de
  la tabla de arriba llevan dentro la pendiente.
- FACT (J42): **la pendiente de un coche solo cuenta si llega al 0,75 %.** Con −0,33 % o +0,51 % el tren frena como en
  llano. Se vio porque el error del primer simulador iba siempre al revés que la pendiente.
- Sin medir: la lluvia. *La unidad simple (72 m, 132 t), medida el 2026-12-17: frena como la doble (J51, abajo).*

**El simulador frente al tren de verdad** (`nexus5.lab.simulacion`): 22 frenadas de las tres capturas, de 5 a 37 s y de 36
a 817 m. Error mediano de 0,3 m y máximo de 1,4 m. Las cifras salen de esas mismas capturas; ajustando solo con dos,
la deceleración de la tercera se predice con un error típico de 0,003 a 0,008 m/s².

## La 323 sencilla frena como la doble (2026-12-17, con juego, sesiones de V5)

El usuario jugó el 2N99 / 5G00 con **una sola unidad** (72,1 m, 132 t según el plugin), con V5 llevando el freno y la física
de la doble. El informe de cada sesión mide lo que frena cada posición con la palanca quieta, descontando el rodar y la
cuesta:

| Palanca | −0,25 | −0,30 | −0,40 | −0,50 | −0,55 |
| --- | --- | --- | --- | --- | --- |
| Sencilla (`20261217T004105`) | 0,38 | 0,45 | 0,60 | 0,75 | 0,83 m/s² |
| `fisica.json` (doble) | 0,38 | 0,45 | 0,60 | 0,75 | 0,83 m/s² |

- FACT: lo mismo al centésimo, también en `002531` y desde la otra cabina en `005808` (−0,25 y −0,30). V5 paró en 6 andenes
  a 4,6–5,5 m del final.
- INFERENCE: el juego da a cada coche una fuerza de freno proporcional a su masa, así que la deceleración no depende de la
  formación. Con un mercancías cargado no tiene por qué cumplirse: ahí `factor_freno` por formación sigue haciendo falta.
- Consecuencia: `formaciones.json` tiene la `simple`, sin `factor_freno`, y ya no sale el aviso de «formación sin medir».

## La física de la 377/2 (sesiones 47 a 49)

Aire y eléctrico con la misma palanca (J52). Una frenada de 60 mph a 0 con cada muesca (`20261218T220638`), sin resistencia:

| Velocidad | −0,25 | −0,50 | −0,75 |
| --- | --- | --- | --- |
| 27 m/s | 0,358 | 0,579 | 0,912 m/s² |
| 18 m/s | 0,421 | 0,673 | 1,055 m/s² |
| 4,4–13,3 m/s | 0,456 | 0,726 | 1,13 m/s² |
| menos de 3,2 m/s | 0,333 | 0,555 | 0,887 m/s² |

- FACT: el cilindro explica lo de abajo (0,332 m/s² por bar); lo que sobra es el eléctrico, que sigue a `Ammeter`. Ojo: de 3,2 a 2,2 m/s
  aún marca corriente, pero ya no frena.
- FACT: con esa curva, el tren simulado de 60 mph a 0 queda a un 1 % del real. En frenadas de 720 a 1850 m se queda 7–18 m corto.
- INFERENCE: lo corto viene en parte de que el eléctrico entra 0,3–1 s después del aire, y el modelo no lo tiene.
- V5 paró con ella en 4 andenes desde 56–90 mph, a menos de 1 m de su punto (`20261218T222410`).

## Salida

Esquema `fisica.json` (curva por banda de velocidad, tiempo de respuesta, factor por formación) y
el simulador de la Fase 3 que lo usa.
