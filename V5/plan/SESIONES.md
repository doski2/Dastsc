# Bitácora de sesiones (planificación V5)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba.

---

## Siguiente — empezar por aquí

Todo desde `V5/` (`cd V5`). Actualizado en la sesión 49 (2026-12-18).

**Cómo está todo:**
- **V5 está puesto en el juego** desde el final de la sesión 34 y lleva el freno de la 323. El usuario lo arranca con
  `Iniciar_Nexus_V5.bat` (abre también el panel, en su ventana), conduce y después se pasa el informe:
  `uv run python -m nexus5.herramientas.informe`.
- **Copiado a `Z:`:** capturas de lab hasta `20261212T191943.jsonl`; sesiones de V5 hasta `20261218T180305_class323` (sesión 45).
- El usuario deja aquí las sesiones con guion: lo que falta se mide mientras juega, si no bloquea el plan (decisión suya, 2026-12-13).

**Fase 4** ([PLAN_DE_TRABAJO](PLAN_DE_TRABAJO.md)):

| Paso | Estado |
| --- | --- |
| 1. Solo mirando | Probado en el juego (sesión 30) |
| 2. Informe de sesión | Hecho (sesión 31) |
| 3. Mandar el freno | Probado en el juego (sesión 33): tres andenes a 3,4 · 4,7 · 5,8 m (objetivo, 5) |
| Últimos metros | Palanca entre muescas (sesión 38) y sin soltar y volver a frenar (arreglo de la 40): 2P11 entero, 19 paradas a 0,6–5,5 m (sesión 41) |
| 4. Ceder la palanca | Hecho (sesión 35); cedió bien en el juego (sesiones 38 y 41) |
| 5. Medir y ajustar | En marcha |
| 6. Panel en vivo | Hecho (sesión 36) |
| 7. 10 sesiones de salida | La primera buena, `20261213T161609_class323` |
| Freno según el horario ([0008](decisiones/0008-freno-segun-el-horario.md)) | B2 desde 0 s tarde y B3 desde 10 (sesión 42); B3 ya se vio en el juego |

**Lo siguiente:**
1. Copiar a `Z:` las sesiones nuevas de `datos/sesiones/` (posteriores a `20261218T180305_class323`) y pasarles el informe.
2. El freno según el horario: ver que el retraso de la sesión 41 ya no salta al arrancar, y que `DueTime` es la llegada (HUD).
3. El paso 7, las 10 sesiones de salida. **En el juego van 42 de 42 paradas de V5 a ±2 m de su punto** (A.3 pide el 95 %): el
   76 % de la sesión 43 era un error al contar (sesión 44). El informe ya da el error de cada parada y cuántas cumplen.
4. La ventana del panel le gusta al usuario (sesión 44); sale maximizada en la segunda pantalla.
5. **Segundo tren, la Class 377/2: funciona** (sesión 49), 4 de 4 paradas en el juego a menos de 1 m de su punto. Por ver: un rojo, B2 y
   servicio máximo a más de 60 mph, y el 2M23 entero hasta Milton Keynes. El siguiente tren, uno de freno separado (Class 143).

**Ojo al probar cosas:** si el usuario está jugando, no lanzar otro agente ni `humo`: configuran su mismo plugin.

**Para probar Claude con el juego:** en el menú o cerrado, `herramientas\lab_instalar.ps1 -Modo v5`; después
`uv run python -m nexus5.agente` (lo puede lanzar Claude). Al acabar, Ctrl+C y `-Modo v4`.

**Queda por ver en los logs de V5,** cuando salga jugando: una parada **en andén** desde la
segunda cabina (lo demás de esa cabina ya se vio en la sesión 43), y qué pasa si el tren frena por su cuenta o el jugador pone la emergencia. Con `humo class323 --entre`, si algún día
apetece, −0,20 a −0,10.

**Flecos del laboratorio (sin fecha).** Los logs de V4 y de V5 no sirven para esto: hace falta NexusLab (`-Modo lab` antes de
cargar el escenario, sin V4) y la grabadora, que puede lanzar Claude:
1. Andén más corto que el tren (New Street 08A) y la otra cabina: prueba 5 del
   [guion](GUION_SESION_JUEGO.md) (R-01, R-07). Antes de que V5 pare sola en un andén así (0006).
2. R-07: aflojar a medias sin pasar por 0 (P42DC), y el aflojado de un mercancías (GP38-2 o SD70M).
3. La Class 350 en Cross City: qué definición de `AWS` (repetido en el blueprint) usa el juego,
   comparando con la lista de la DLL (R-03).
4. El ICE T: qué muesca de `VirtualBrake` es la emergencia (R-03).
5. R-02: modo de escritura `rename` y captura con `--sin-raildriver`.

**Decidir (usuario):** si el arreglo de J37 se lleva al Lua de V4.

---

## 2026-12-18 (49) — La 377/2 en el juego con V5 al freno: 4 de 4 paradas

- **Sesión del usuario** `20261218T222410_class377_2` (2M23 hasta Hemel Hempstead, 31 km, 27 min): Wembley a 5,5 m del final, Harrow a 5,6,
  Watford a 5,4 y Hemel a 4,7, con el punto a 5. Frenó desde 56, 87, 80 y 90 mph, a 0,62 m/s² como mucho, sin soltar y volver a frenar en
  los últimos 150 m. Nunca más de 1 mph por encima del límite. Son metros calculados por V5: falta contrastarlos a ojo.
- **B1 medido hasta 39 m/s (88 mph):** 0,331 m/s², y `fisica.json` dice 0,338 (como mucho, un 3 % de más). Lo supuesto vale para B1; B2 y servicio
  máximo siguen sin medir a más de 60 mph.
- **El tren frenando solo, visto:** con las puertas abiertas, el freno interno marca 0,9 con la palanca a 0,25. V5 lo detectó (Watford y Hemel)
  y no mandó nada. Falta verlo con el AWS o el hombre muerto.
- **Menor:** al llegar al cartel de 20 mph a 20,5, V5 dio un toque de B2 de 2 s.
- El log acaba cortado (V5 se cerró de golpe), con el tren ya parado en Hemel.

## 2026-12-18 (48) — La 377/2, medida de 60 mph a 0 con cada muesca

- **Sesión del usuario** `20261218T220638_class377_2` (2M23, 11 min): una frenada entera de 60 mph a 0 con B1, B2 y servicio máximo. Sin
  puertas ni paradas en andén.
- **La física provisional frenaba de más por encima de 40 mph** (B2 a 58 mph: 0,636 supuesto, 0,590 medido), y V5 habría empezado tarde.
  Corregida: 0,36 · 0,58 · 0,91 m/s² a 27 m/s. El eléctrico se apaga de 4,4 a 3,2 m/s, no hasta 2,2: la corriente sigue, pero ya no frena.
- **Cuesta:** 0,098 m/s² por cada 1 % (bajada del 1,5 y subida del 2,5); la del 0,3 % no cuenta. Resistencia, confirmada hasta 60 mph.
- **En el simulador, de 60 mph a 0:** B1, 805 m (real, 813); B2, 522 (527); servicio máximo, 356 (353). Las dos frenadas de la sesión 47, que
  no se usaron para estos números, salen 3 m cortas en 233 y 224 m.
- **Regla del freno interno:** ningún ciclo de falsa alarma en 9829.
- **`centro_a_punta_m` = 10 m, sin andenes:** el juego lee la pendiente en la punta y la altura en el centro del coche (J43); el desfase
  entre las dos, en cinco cambios de pendiente, es de 9,8–10,5 m. El mismo método da 12,4 en la 323 (12 medidos). Puesto con el visto
  bueno del usuario: con esto V5 ya manda en la 377/2.
- **V5 con la 377/2 simulada:** 35 de 35 paradas a ±2 m (de −1,7 a +0,3) y 49 casos de carteles, rojos y cuestas sin fallos. Suelta y
  vuelve a frenar al final en 3 de 35, y en algún caso mueve la palanca 53–59 veces (media, 13): mirar si se nota en el juego.
- **Comprobado:** 405 tests, ruff y 11 contratos.
- **Sin medir:** a más de 60 mph (la línea llega a 100), otras formaciones y qué marca el interno si el tren frena solo.

## 2026-12-18 (47) — La 377/2, medida hasta 40 mph: `fisica.json` provisional y regla del freno interno

- **Sesiones del usuario:** `20261218T212833_class377_2` y `20261218T215425_class377_2` (2M23, 80,5 m, 168 t, en llano; sin llegar a
  ningún andén). V5 la reconoce. Las dos `_desconocido` de las 21:21 y 21:22 son la 377 de Brighton, que es otro tren.
- **Freno de aire y eléctrico con la misma palanca:** −0,25, −0,50 y −0,75 frenan 0,455, 0,73 y 1,135 m/s² entre 4,4 y 13 m/s. El
  eléctrico se apaga de 4,4 a 2,2 m/s y baja al ir más deprisa; por eso la curva va por bandas de velocidad.
- **Supuesto, sin medir:** todo lo de más de 18 m/s, −0,75 a más de 12,5, B1 y B2 a menos de 4,4, y la cuesta (la de la 323).
- **Repetidas las dos frenadas largas en el simulador:** se para 4 m antes que el de verdad en 233 y 224 m (1,8 %). Se midió con ellas
  mismas, así que no es una prueba aparte. Una causa probable: el eléctrico entra con retraso y el modelo no lo tiene.
- **Regla del freno interno:** en la 377/2 marca 0,4 · 0,6 · 0,9 con la palanca a 0,25 · 0,5 · 0,75, y la regla de la 323 la daba
  por frenando sola. `tren.seguridad` admite ahora `interno_normal`, lo que marca en cada muesca. Repetidas las dos sesiones: ni un ciclo
  de falsa alarma (antes, más de 1000 seguidos). Falta ver qué marca cuando el tren frena solo de verdad.
- **Comprobado:** 405 tests, ruff, pyright y 11 contratos.

## 2026-12-18 (46) — Segundo tren: la Class 377/2, ficha hecha; falta medirla (sin juego)

- **El usuario quiere probar otro tren** y eligió empezar por la Class 377 (combinada, familia `curva`, como la 323). Después, una de
  freno separado (Class 143) y más adelante el Acela, que pide la familia `tuberia`. El plan (Fase 5, B.1) empezaba por estos.
- **`trenes/class377_2/`**, generada: la 377/2 de WCML South, de la que hay 38 frenadas de V4. Las de Brighton (21 escenarios) son otro
  tren: los ficheros no dicen su neutro, ni su servicio máximo, ni su emergencia.
- **V5 no la habría reconocido.** Las fichas de la app no llevan la barra («377 2» por «377/2»; pasa en otros trenes: 345 de 861
  nombres no son iguales al del blueprint). `herramientas/tren.py` usa ahora el nombre del blueprint, y `reconocer` acepta el nombre sin
  el prefijo entre corchetes si no hay duda, porque el juego dijo «Class 377/2 DMOC Southern» sin «[WCML-S]».
- **Nivel «mira»:** le faltan `centro_a_punta_m` y `fisica.json`, así que V5 graba y no toca el freno, aunque se arranque para mandar.
  En `ajustes.json`, el hombre muerto (`DSDAlarm`) y el freno interno van SIN COMPROBAR: mirarlos antes de que mande.
- **Escenario para medir:** «5. [377/2] 2M23 East Croydon - Milton Keynes Central»; V5 localiza sus 9 paradas.
- **Comprobado:** 402 tests, ruff, pyright y 11 contratos.
- **Siguiente:** sesión del usuario con cada muesca mantenida; de ella, `fisica.json`, el simulador y un viaje con V5 mandando.

## 2026-12-18 (45) — Salía de un rojo que se abría y no frenaba para el siguiente

- **Sesión del usuario** `20261218T180305_class323` (vuelta de Longbridge, desde la otra cabina): **V5 no frenó para un rojo** que
  veía desde 1030 m, y el tren llegó a él a 38 mph con tracción.
- **Causa:** V5 había parado a 5 m del rojo anterior. Se abrió con el tren parado, el primer rojo pasó a ser el de 1030 m, y la palanca
  se movió para salir, como mucho 1,6 s después: `cesion.py` creyó que le quitaban la frenada de ese otro, y la cedió hasta pasarlo. La cabina no
  tenía que ver.
- **Arreglo (`nucleo/cesion.py`):** tomada la palanca con el tren parado, solo se cede una parada a 30 m como mucho
  (`AL_SALIR_M`). Repetida la sesión: antes, nada; ahora pide −0,35 a 274 m del rojo, a 34 mph. Falta verlo en el juego.
- **La ida,** `20261218T172824_class323`: 8 de 8 a ±2 m (la peor, a 0,6), nunca más de 1 mph de más, y −0,35 y −0,45 frenan lo de
  `fisica.json` (0,53 y 0,68 m/s²). Con estas, **42 de 42**.
- **Un rojo ya no se cede del todo** (decidido por el usuario; enmienda de A1 en la 0007): tomada la palanca en marcha, si no se
  frena lo que hace falta y se acaba el sitio para parar con B2, V5 pita y vuelve a frenar. Una vez por rojo: si se la quitan otra
  vez, no insiste. Los andenes y carteles, como antes. En el simulador para a unos 20 m del rojo. Falta verlo en el juego.
- Copiadas a `Z:` las cuatro sesiones del 18. **Comprobado:** 400 tests, ruff, pyright y 11 contratos.

## 2026-12-18 (44) — V5 no se pasaba del punto: estaba mal contado (sin juego)

- **Las 8 paradas «pasadas 2,2–4,4 m» estaban bien.** En la sesión 43 se midieron contra 5 m del final del andén, pero el punto es
  el menor de 5 m y la mitad de lo que sobra (0004). Con la 323 doble (144,2 m), Bournville (144,6 m) lo tiene a 0,2 m del final;
  Aston, a 1,1; Sutton Coldfield, a 1,5; Blake Street, a 2,0; Alvechurch, a 2,4; Four Oaks, a 2,6. **Son 34 de 34 a ±2 m:** la peor, a
  1,5 m (Chester Road, sesión 33); en el 2P11 de la 41, 18 de 18 a 0,5 m como mucho. El freno no se toca.
- **El informe** pone junto a cada parada su punto y el error («2,8 m (punto a 2,4: 0,4 antes)») y cuántas están a ±2 m; cuenta
  también las que paró el jugador. Los `informe.md` ya copiados a `Z:` son los de antes.
- **Respuestas del usuario:** el panel, bien por ahora; B3 le parece bien para recuperar tiempo; partir `bucle.py` puede esperar.
- **El aviso del editor** «requiere Python 3.12» en `bucle.py`: el `pyrightconfig.json` de la raíz (V4) dice 3.11 para todo. Ahora
  V5 tiene ahí su entorno, con 3.12.
- **El panel, en ventana propia** (pedido por el usuario): `panel/ventana.py`, con pywebview. Es la misma página, maximizada en la
  segunda pantalla (con una sola, siempre encima) y en otro proceso; se cierra al cerrar V5 y, si no se puede abrir, sale el navegador (`--abrir navegador` lo fuerza). Probada
  oculta, porque el juego estaba abierto: carga con WebView2 en unos 4 s. Al usuario le gusta: más limpia y grande, sin el navegador.
- **Rust, descartado por ahora:** V5 piensa cada ciclo en 0,25 ms y el plugin manda uno cada 60.
- **Limpieza del repo, aplazada por el usuario.** Nada de V4 borrado. Sobra `ETCS-master/` (nadie lo usa), y `backend/data/` y
  `logs/nexus-v4/` no están ni en git ni en `Z:`: copiarlos antes de tocar V4.
- **Comprobado:** 396 tests, ruff, pyright y 11 contratos.

## 2026-12-18 (43) — Repaso de `plan/` y `docs/`; la otra cabina y la 323 sencilla, en los logs (sin juego)

- **Repaso de la documentación:** `plan/README` (empezar por aquí: SESIONES), el plan de trabajo (Fases 1 y 3 cerradas, paso 4
  visto en el juego), este «Siguiente» reordenado, el estado real de cada investigación (resueltas para la 323, con sus
  flecos), `documentacion/`, ideas, guion y una nota en 0008. En [mantenimiento](../docs/mantenimiento.md) § 2 la copia a
  `Z:` no llevaba `datos/sesiones` ni `datos/humo`: ya los lleva.
- **La otra cabina** (`20261217T005808_class323`, vehículo `…_64015`, 3,7 km hasta un rojo): `acel` al revés que el cambio de
  la velocidad en 2258 de 2258 ventanas (J46, otra vez), y V5 no se confunde; tren en 0 s y servicio en 1,4 s; distancia
  `buena` siempre, 3647,7 m frente a 3660,6 recorridos; 10 órdenes confirmadas, y la última de la cabina anterior, rechazada
  por ser de otra sesión. `grad` llega al revés que la altura en todo el tramo (J33); V5 lo corrige con el sentido y, con la
  cuesta descontada, el freno medido cuadra. Falta una parada en andén desde esa cabina.
- **La 323 sencilla frena como la doble** (J51): las sesiones del 17 eran de una unidad (72 m, 132 t) y frenan lo de
  `fisica.json`, medido con la doble, al centésimo de −0,25 a −0,55. Nueva formación `simple` en `formaciones.json`: se va el
  aviso de «formación sin medir». La masa la manda el plugin y V5 solo la usa para reconocer la formación; la física va en
  m/s², que no cambia con el peso mientras cada coche frene con el suyo (no vale para mercancías).
- **[comparacion-tsw6](../docs/comparacion-tsw6.md), al día:** TSW6 V3 sigue en `33d5bd9` (sin cambios desde el 2026-12-09);
  la parte de V5, con lo del juego. Al contar las paradas de los informes: **26 de 34 a ±2 m** (sin New St 08A ni las del
  jugador); las 8 que no, pasadas 2,2–4,4 m (6 en el 2P11, Bournville en la 38 y Alvechurch en la 40). Ninguna se sale del andén.
  **Mal contado:** son 34 de 34 (sesión 44).
- El técnico de `005808` está cortado al final (gzip sin cerrar): se lee, pero no con `gzip` a secas.
- **Copiadas a `Z:`** las cinco sesiones del 17, con el informe pasado. En `002531` el jugador tomó la palanca dos veces
  (Five Ways a 27,2 m, University a 4,8 m). El informe se cortaba al imprimir en una consola de Windows (el «−» no cabe en
  cp1252): ahora pone su salida en UTF-8 (`informe.salida_utf8`), con su test. 392 tests, ruff, pyright y 11 contratos.

## 2026-12-17 (42) — Llegar siempre a la hora

- **Panel:** la caja de la palanca enseña la aceleración con signo (+ acelera, − desacelera).
- **El usuario no quiere margen de retraso:** los 30 s se acumulan. Ahora «tarde» (B2) desde 0 s y «muy tarde» (B3) desde 10 s,
  con histéresis de 5 ([0008](decisiones/0008-freno-segun-el-horario.md)). En el simulador, hasta 42 s menos de retraso en Five
  Ways y las mismas paradas.
- **En el juego** (`20261217T004105_class323`, 2N99 / 5G00, 72 m, ya con esos umbrales): 6 paradas a 4,6–5,5 m, ninguna suelta en los
  últimos 150 m. **Primeras frenadas con B3:** Selly Oak, Bournville y Northfield (55–70 mph, 0,98–1,01 m/s²); −0,55 da 0,83 m/s²,
  lo de `fisica.json`. Se llegó 34–55 s tarde en cuatro y 26 y 20 s antes en las dos de Longbridge.
- **Rojo a 5 m en vez de 20** (`20261217T005808_class323`): `politicas/senal.py` recorta el margen a 5 m con cualquier andén más allá
  de la señal, aunque esté a 9,7 km (la idea era solo el rojo al final del andén). **El usuario lo da por bueno en este caso y se
  deja igual;** observar en otras sesiones si los 20 m (0007, A3) hacen falta. Arreglo, si se quiere: recortar solo si la señal
  está en el andén o justo tras su final.
- El usuario repetirá el escenario; queda mirar estas sesiones con más detalle.

## 2026-12-14 (41) — El 2P11 entero con V5; el retraso ya no salta al arrancar

- **Sesión del usuario** `20261214T014526_class323` (2P11, 42,4 km, 70 min, 19 paradas), con el código de la sesión 40.
  Paradas a 0,6–5,5 m del final (New Street 08A aparte: 10,9 m, el andén corto), **ninguna suelta y vuelta a frenar** en los
  últimos 150 m. Nunca más de 1 mph sobre el límite. Se le tomó la palanca 6 veces. La palanca frena lo de `fisica.json` (±0,02).
- **Freno según el horario:** University y Blake Street empezaron «tarde» (0,58–0,60 m/s²); «muy tarde» no llegó a frenar nunca.
- **El retraso saltaba al arrancar:** «3225 s tarde» en Bournville, 600 en Aston, 394 en Longbridge, 136 en Kings Norton. Dos
  causas en `nucleo/horario.py`:
  1. Con el límite de ahora alto y la parada cerca, `falta_s` dividía entre la velocidad de arrancar (2·1713 m / 1,2 m/s). Ahora
     en cada punto se va como mucho a la velocidad desde la que aún se para.
  2. Se contaba el límite de ahora hasta la parada (salir a 10 mph = 4 km a 10 mph). Ahora cuenta los carteles de vía del plugin
     (tipos 1 y 2, ~5 km) tramo a tramo. Y como el plugin quita el cartel al pasarlo la punta pero `lim_via` cambia al pasar la
     cola, se recuerda el del último que pasó la punta (`MemoriaHorario.limite_punta_ms`).
  Repetido sobre la sesión: el retraso de cada parada queda entre −89 y +50 s, sin saltos; a 900 m de cada andén, casi igual que
  antes. El informe repetido da las mismas paradas (Five Ways empieza más tarde y para a 4,7 m).
- Copiadas a `Z:` las sesiones `20261214T003220` y `20261214T014526`.
- **Mantenimiento** ([mantenimiento](../docs/mantenimiento.md)): § 1 en verde (ruff, pyright, 11 contratos, 390 tests).
  `herramientas/informe.py` pasaba del máximo (810 > 600): lo que repasa la sesión con el núcleo y el simulador va a
  `herramientas/repaso.py` (351) y el informe queda en 492; sale idéntico. Las sesiones 12 a 28 pasan a
  [sesiones/2026-12.md](sesiones/2026-12.md). D4, al día.

## 2026-12-14 (40) — Solo frenaba con B1; el soltar y volver a frenar, otra vez; freno según el horario (sin juego)

- **Sesión del usuario** `20261214T003220_class323` (2P11, 5,1 km, 7 min, una parada): Alvechurch a 2,8 m del final.
- **Solo −0,25 y algo de −0,30:** V5 empieza cuando hacen falta 0,45 m/s² (`decel_inicio_ms2`), y B1 ya da 0,38 más el rodar.
  En el simulador, 0,60 usa de −0,25 a −0,50 y para igual de bien; 0,65 se pasa 4 m en Kings Norton (cuesta abajo, apura). **El
  usuario lo deja en 0,45:** cuánto freno usar dependerá de cómo se vaya de horario.
- **Soltaba y volvía a frenar en Alvechurch a 99–73 m,** y el informe no lo vio (miraba solo los últimos 60 m). En el simulador
  pasaba en casi todas las paradas del 2P11. Tres causas, tres arreglos (`nucleo/arbitro.py`, `_final`):
  1. **El retardo:** antes de frenar se contaba el de llegar a B2 (0,75 s); al entrar B1 bajaba a 0,25 s, la cuenta salía 2–3 m
     corta y soltaba. `Capacidad.retardo_minima_s`, hasta el freno más suave, para la frenada final.
  2. **La cuesta:** con B1, 0,04 m/s² más movían la parada 9 m. El situador da la pendiente que pisará cada coche al avanzar
     (`Situacion.adelante_pct`, cada 10 m hasta 160): la vía que ya leyó la punta y, más allá, la de la punta ahora.
     `para_con_el_minimo` la cuenta tramo a tramo.
  3. **El relevo:** la regla de siempre empezaba a frenar a menos de 150 m y la frenada final lo soltaba al ciclo siguiente. Ahora,
     cerca de la parada y sin frenar, manda la frenada final. Y al volver a frenar pide el freno más suave si deja el tren a
     0,3 m del punto (antes pedía la deceleración del plan, −0,30, y soltaba enseguida).
- **2P11 simulado** (`lab.conducir`): de 24 sueltas en los últimos 150 m a 11 (una por parada, la prevista); paradas de
  −1,9/+0,1 a −1,7/+0,3 m; queda Sutton Coldfield, en el borde (frena con B1 por la regla normal y suelta 1 s).
  **Batería:** andenes, soltar y volver 5 → 3 de 35; episodios de V4, 1 → 0 de 91 y paradas de −1,9/+0,1 a −0,7/+0,3 m.
- **El informe** cuenta ahora «soltó y volvió a frenar» en los últimos 150 m: un freno que V5 puso ahí y soltó. En la sesión
  del usuario, Alvechurch.
- **Comprobado:** 377 tests, ruff, pyright y 11 contratos. Falta verlo en el juego.
- **Freno según el horario ([ADR 0008](decisiones/0008-freno-segun-el-horario.md)), pedido por el usuario.** El escenario trae
  `DueTime` por parada y el plugin la hora del juego; retraso = hora + lo que falta − horario. A tiempo, 0,45 (B1); desde 30 s
  tarde, 0,60 (hasta B2); desde 120 s, 0,85 y B3. Nuevo `nucleo/horario.py`; la parada lleva su hora desde el situador
  (`Etapa.hora_s`, `Parada.hora_s`); el log apunta `horario`/`retraso_s` y el informe el retraso de cada parada (Alvechurch,
  5 s tarde: cuadra con que `DueTime` es la llegada). En el 2P11 simulado, forzando cada nivel: −1,7/+0,3 · −1,4/+0,3 ·
  −0,05/+0,35 m, sin apurar ni soltar y volver; 69,4 · 67,0 · 64,3 min.
- **Comprobado:** 386 tests, ruff, pyright y 11 contratos; la batería, igual (sus escenarios no tienen horario).
- **El nivel en el panel:** una etiqueta en la cabecera («a tiempo · 34 s antes», ámbar tarde, rojo muy tarde, «· B3»), y
  «empezará a frenar en…» con el umbral del nivel. 387 tests. Falta verlo pintado.

## 2026-12-13 (39) — Sesiones copiadas a `Z:`; fuera la tecla F11 (sin juego)

- Copiadas a `Z:` `20261213T145259_class323` y `20261213T161609_class323`, con el informe pasado. Con el arreglo de la
  sesión 38, el tren simulado para en Alvechurch a 3,3 m (antes, 3,7).
- **Fuera F11, por decisión del usuario:** no llegaba con el juego delante (J49) y sí con el navegador del panel, donde es
  la pantalla completa (sesión 38). Se van con ella `--tecla`, la pausa del agente («V5 suelta la palanca» / «vuelve a
  mandar») y su estado en el panel. Para quitarle una frenada, mover el freno; para pararlo del todo, `datos/PARAR` o Ctrl+C.
- **Comprobado:** 373 tests (uno menos: el de la tecla), ruff, pyright y 11 contratos.

## 2026-12-13 (38) — Primer viaje entero de V5 en el juego; la frenada final, sin soltar y volver a frenar (sin juego)

- **Sesión del usuario** `20261213T161609_class323` (2P11, 19,6 km, 29 min, V5 con el freno): paradas de V5 a 3,0 · 5,2 · 5,2 · 4,2 ·
  1,6 · 5,3 m del final (objetivo, 5); en Barnt Green el jugador tomó la palanca a 56 m y paró a 23. Nunca más de 1 mph por encima
  del límite. Lo medido cuadra con `fisica.json`: −0,25 → 0,38, −0,30 → 0,46, −0,50 → 0,76 m/s². Cedió bien las 5 veces que se le
  tomó la palanca. La sesión `20261213T145259_class323` es de 1 minuto, sin paradas.
- **F11 llega con el navegador delante:** el usuario la pulsó para poner el panel a pantalla completa y V5 la tomó como «suelta» y
  «vuelve» (a los 58 s, antes de empezar a moverse).
- **Fallo: en Alvechurch y Bournville soltaba y volvía a frenar en los últimos metros.** Causa: −0,25 es lo más suave y frena más de
  lo que hace falta al final (cuesta arriba, o si el freno es algo más fuerte), así que soltaba por la deceleración necesaria y
  volvía a frenar. **Arreglo (`nucleo/arbitro.py`, `_final`):** a menos de 150 m de la parada, si el freno más suave ya se queda
  corto, se suelta; se vuelve a frenar una sola vez, cuando ese freno deja el tren en el punto, y sin la reserva de
  `EMPEZAR_FINO` (`Decision.justo`); y ya no se suelta salvo que se quede más de 2 m corto. Nunca mientras el freno entra ni por
  debajo de 2 m/s. Un rojo detrás del andén no le cambia la parada.
- **La batería mide ahora cuántas paradas sueltan y vuelven a frenar en los últimos 60 m** (`Resultado.refrenadas`, se lista
  con `--fallos`; no es un fallo de la A.3). Batería completa: de 189 de 460 a 83 de 460, casi todas con el freno un 10–20 %
  distinto de lo medido. Paradas a ±2 m: de 460 a 454 de 460; las 6 que no, cortas (hasta −3,5 m, llegando a 8 mph cuesta
  abajo con el freno ×0,8). Cambios de palanca, como antes.
- **La sesión de hoy repetida con el tren simulado:** ya no suelta en los últimos metros en ninguna parada; Alvechurch, a 4,9 m.
- **Comprobado:** 374 tests, ruff, pyright y 11 contratos. Falta verlo en el juego.

## 2026-12-13 (37) — D7: NexusLab ya no se queda escribiendo sin llave (sin juego)

- No había sesiones nuevas que pasar por el informe: los pasos 5 y 7 siguen esperando a que el usuario juegue.
- **Pagada la D7.** Fuera `Lab_diag` (el fichero `NexusLab_diag.txt`, y su lectura en la captura) y `Lab_sigueSinLlave`: se
  hicieron cuando se creía que la P42DC se callaba por la llave, y era su script (J37). Ahora, sin llave, NexusLab no escribe
  ni manda, igual que NexusV5 (J23). Build `20261213a`; vale la próxima vez que se instale con `-Modo lab`.
- **Comprobado:** 370 tests (dos menos: los del diagnóstico), ruff, pyright y 11 contratos entre capas.

## 2026-12-13 (36) — Fase 4, paso 6: el panel en vivo

- **`panel/`**, adaptado del de TSW6 V3: una pantalla, solo de lectura. Dice en grande qué hace V5 y qué te toca a ti; además,
  velocidad y límite, palanca, los próximos 2 km, la frenada frente a lo previsto, las paradas y los eventos.
- Visto con el tren simulado y, un momento, con datos del juego. Falta usarlo en un viaje entero.
- **Fallo encontrado en el juego: dos V5 a la vez.** Dos veces lancé otro V5, solo mirando, mientras el usuario jugaba con el
  suyo. Configuró el plugin sin permiso para escribir, el plugin rechazó las órdenes del primero y este dejó de mandar (sesión
  `20261213T025716_class323` y la siguiente). Ahora no deja arrancar un segundo y, si otro programa cambia la configuración, V5
  la recupera en un momento, también a media frenada.
- **Viaje de prueba del usuario** (`20261213T030537_class323`, 5O03, 7,5 km, sin paradas): primeras frenadas de V5 **para carteles**
  en el juego, 45 mph pasado a 43,5 y 30 pasado a 29,8 (simulador: 43,5 y 30,0), con la palanca en −0,30. Nunca se pasó del
  límite en más de 1 mph. −0,25 frenó 0,38 m/s², lo mismo que en `fisica.json`. El aviso del hombre muerto funciona.
- **Comprobado:** 372 tests y 11 contratos entre capas.

---

Las sesiones 1 a 35 están en [sesiones/2026-12.md](sesiones/2026-12.md).
