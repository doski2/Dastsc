# Bitácora de sesiones (planificación V5)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba.

---

## Siguiente — empezar por aquí

Todo desde `V5/` (`cd V5`). Actualizado en la sesión 55 (2026-12-20).

**Cómo está todo:**
- **V5 está puesto en el juego** desde el final de la sesión 34 y lleva el freno de la 323 y de la 377/2. El usuario lo arranca con
  `Iniciar_Nexus_V5.bat` (abre también el panel, en su ventana), conduce y después se pasa el informe:
  `uv run python -m nexus5.herramientas.informe`.
- **Copiado a `Z:`:** capturas de lab hasta `20261212T191943.jsonl`; sesiones de V5 hasta `20261220T104839_class323` (sesión 52).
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
| 7. 10 sesiones de salida | **8 de 10** (sesión 53). Se cuentan con `nexus5.herramientas.salida class323` |
| Freno según el horario ([0008](decisiones/0008-freno-segun-el-horario.md)) | B2 desde 0 s tarde y B3 desde 10 (sesión 42); B3 ya se vio en el juego |

**Lo siguiente:**
1. Copiar a `Z:` las sesiones nuevas de `datos/sesiones/` (posteriores a `20261220T104839_class323`) y pasarles el informe.
2. El freno según el horario: ver en el juego los dos arreglos de la sesión 52 (yendo 10 s tarde o más, que pare en su punto con B3; y el
   retraso sin saltos en tramos largos sin parada), y que `DueTime` es la llegada (HUD).
3. El paso 7, las 10 sesiones de salida. **En el juego van 63 de 64 paradas de V5 a ±2 m de su punto** (A.3 pide el 95 %): el
   76 % de la sesión 43 era un error al contar (sesión 44). El informe ya da el error de cada parada y cuántas cumplen.
4. La ventana del panel le gusta al usuario (sesión 44); sale maximizada en la segunda pantalla.
5. **Segundo tren, la Class 377/2: funciona** (sesión 49), 4 de 4 paradas en el juego a menos de 1 m de su punto. Por ver: un rojo, B2 y
   servicio máximo a más de 60 mph, y el 2M23 entero hasta Milton Keynes.
6. **Class 143: funciona** (sesión 55), 3 de 4 paradas a ±2 m en el primer viaje, todas cortas (1,0–2,1 m). Falta un viaje saliendo en la
   cabina DMSL, para saber si frena distinto según la cabina (J57) antes de tocar `fisica.json`, y comprobar a ojo los 7,5 m de centro a punta.

**Ojo al probar cosas:** si el usuario está jugando, no lanzar otro agente ni `humo`: configuran su mismo plugin.

**Para probar Claude con el juego:** en el menú o cerrado, `herramientas\lab_instalar.ps1 -Modo v5`; después
`uv run python -m nexus5.agente` (lo puede lanzar Claude). Al acabar, Ctrl+C y `-Modo v4`.

**Queda por ver en los logs de V5,** cuando salga jugando: una parada **en andén** desde la
segunda cabina (lo demás de esa cabina ya se vio en la sesión 43), y qué pasa si el jugador pone la emergencia o el tren frena en marcha por su cuenta (con las puertas, ya visto: sesión 49). Con `humo class323 --entre`, si algún día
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

**Decidir (usuario):**
1. Si el arreglo de J37 se lleva al Lua de V4.
2. La tracción: nada, mantener la velocidad o todo ([0010](decisiones/0010-traccion.md), propuesta).
3. Si vale como sesión de salida una que pasa de 1,0 m/s² yendo muy tarde (0008). Con un no, van 5 de 10 y no 8.

---

## 2026-12-20 (55) — Primer viaje de V5 con la Class 143

- **2T19 a Paignton** (`20261220T164912_class143`): 19,6 km, de Exeter St. Davids a Dawlish. Cuatro paradas a 1,4 · 1,0 · 2,1 · 1,7 m antes de su
  punto; 0,6 mph como mucho sobre el límite; hasta 0,78 m/s²; sin soltar y volver a frenar en los últimos 150 m. El freno entró siempre (5.2).
- **Se queda corta porque frena más de lo medido:** 0,39 · 0,71 m/s² y no 0,33 · 0,64, con 0,19 bar más en el cilindro (J57). `fisica.json` no se
  toca: si se suben los números y la DMSL frena menos, ahí se pasaría.
- **Informe arreglado:** con la tracción en otra palanca, contaba la frenada desde la parada anterior («12255 m, a 0 mph»).
- **Comprobado:** 470 tests, ruff y 11 contratos. Pyright da 8 errores de tipos de antes, en `plan_pruebas.py` y `test_medir_tren.py`.

## 2026-12-20 (54) — Un programa que conduce solo para medir un tren nuevo (sin juego)

- **Idea del usuario,** [0011](decisiones/0011-medir-un-tren-conduciendo-solo.md): él carga el escenario y `Medir_Tren.bat` acelera, rueda y frena con cada posición. Es
  lo único de V5 que da tracción; la 0007 sigue igual para conducir.
- **Para otros trenes:** palancas y posiciones salen de la ficha, y las pruebas, de la familia del freno. Hace solo lo que falta por medir.
  Con `suppression` o `por_tiempo` se niega: hace falta otro plan de pruebas.
- **Plugin, contrato 5.1** (`build` `20261220a`): un vigilante opcional quita la tracción y frena si Python calla 4 s.
- **En el simulador** (`--simular`): 323, 377/2 y 143 (con números inventados) enteras, en 12–14 minutos de juego y 7–9 km; el freno sale a menos
  de 0,05 m/s² del simulado. 216 líneas al azar con rojos, límites, cuestas de hasta el 2,5 % y trenes que frenan la mitad: ningún rojo
  pasado, nunca la emergencia, y siempre acaba parado. Sobre el límite, menos de 1,2 m/s.
- **`medir`** da también lo que acelera cada posición de tracción (lo pedía la 0010).
- **Comprobado:** 455 tests (uno, con el plugin Lua de verdad), ruff, pyright y 11 contratos.
- **Estreno con la 323** (`20261220T133631_class323_medir`): no arrancó. La salida tiene límite de 10 mph, e iba 1,5 m/s por debajo y pedía 3
  para salir. Esperó parado 16 s y al mover el usuario la palanca la soltó. Arreglado: con límites bajos, un 10 % por debajo. Esa misma
  salida, en el simulador, hace las 7 pruebas. Plugin nuevo puesto, y la orden y el vigilante funcionan. El motivo del final queda ya en
  `conduccion.jsonl`. Y acaba 200 m antes de los km dados (con medio freno se pasó 18).
- **Segundo intento** (`20261220T134004_class323_medir`): acabó en 0,1 s. Al abrirlo otra vez sin recargar el escenario, el vigilante contaba
  desde las órdenes de la primera vez, saltó y el programa creyó que se había colgado. Arreglado en Python, sin tocar el plugin.
- **Tercer intento** (`20261220T134135_class323_medir`): **condujo.** Aceleró a 9 mph, las mantuvo 268 m sin pasar de 10 y paró frenado. Lo
  cortó el hombre muerto: pide respuesta a los 60 s sin mover la palanca, nadie contestó y el tren frenó a los 5 s. Ahora pita y lo dice
  (hombre muerto o AWS), y al esperar un límite más alto no rueda más de 55 s seguidos.
- **Cuarto intento** (`20261220T134514_class323_medir`): **entera, 6,6 km en 12,5 minutos, sin que el usuario tocara la palanca.** Freno 0,374 ·
  0,752 · 1,127 m/s² (en `fisica.json`, 0,375 · 0,750 · 1,126); respuesta 0,629 y 0,340 (0,626 y 0,335); cuesta 0,097 (0,106); c0 0,0091
  (0,0068). Nunca por encima del límite. Del centro a la punta, otra vez 13,0 m (J55). Una prueba de 7 no contó: perdió velocidad
  rodando cuesta arriba; esa posición quedó medida en otras dos. `fisica.json` no se toca.
- **Arreglado después:** para mantener 27 mph cuesta arriba daba tirones de toda la tracción a nada cada 3 s. Ahora baja de posición.
- **La 143 no se reconocía:** el escenario la llama «Class 143 DMSL», sin «FGW». Nuevo `tren.otros_nombres` en `ajustes.json`.
- **La 143 movía la palanca y no frenaba** (`20261220T140601`, `T140836` y `T141218`): hasta 69 s a ~10 m/s con el servicio máximo puesto, y sin
  avisar; con la tecla del usuario, sí frena. Su script solo aplica el freno si el juego le avisa de que la palanca se ha movido, y con
  el plugin no le avisa (J56). **Contrato 5.2** (`build` `20261220b`, ya puesto): `avisa:<mando>`, y en la ficha `mandos.freno.avisar`.
- **Para que no pase con otro tren:** no sale si, parado y con el freno puesto, el cilindro sigue sin aire (en las tres habría bastado); si en
  marcha el servicio máximo no frena en 8 s, pita y dice «¡FRENA TÚ!». Esas tres sesiones no cuentan como medidas.
- `interno_normal` de la 143 estaba mal; ahora, lo que pone el script. `pruebas.py` partido: `plan_pruebas.py` dice qué probar.
- **Comprobado:** 467 tests, ruff, pyright, 11 contratos y 48 líneas al azar.
- **La 143, medida** (`20261220T141922_class143_medir`, plugin 5.2): 6 de 7 pruebas en 9,4 km. Freno 0,328 · 0,641 · 1,050 m/s², igual a toda velocidad; interno
  0,48 · 0,57 · 0,70; respuesta 0,562 y 0,301; centro a punta 7,5 m (30,8 m de tren); c2 0,000040. **Falta** 0,25 deprisa; c0 sale
  -0,0001 y la cuesta con solo 6 s. `fisica.json` no está puesto: falta el visto bueno del usuario.
- **«Señal en rojo a 2224 m» era falso como motivo:** se acababan los 10 km dados (quedaban 402 m y hacían falta 487). Echaba la culpa a cualquier
  rojo a la vista y esperaba sin fin. Ahora solo al que estorba; si son los km, lo dice y acaba.
- **La que faltaba** (`20261220T143652_class143_medir`): 0,25 da 0,329 m/s² de 2 a 16 m/s, también igual a toda velocidad. Centro a punta, otra vez 7,5 m.
  El rodar (c0 -0,0002, c2 0,000040) y la cuesta (6 s) siguen flojos. El programa aún la pide: frenó desde 18 m/s (40 mph), y «deprisa» es más. No hace falta.
- **Ensayo de la 143, sin ponerla:** carteles, rojos y cuestas, cumple; andenes, **no**: 32 de 35 a ±2 m (hacen falta 34), las otras 2,4–2,5 m *antes*
  del punto; suelta y vuelve a frenar al final en 10. Es la palanca: solo tres escalones, y su script no deja nada en medio. La 323 sin
  `paso_fino` falla igual (30 de 35), y con el freno o el rodar de otro tren la 143 sigue sin cumplir.
- **Puesta, con el visto bueno del usuario:** `fisica.json`, `formaciones.json` y el centro a la punta, en `trenes/class143/`. Sin viaje todavía.
- **El agente no manda** si el tren pide `avisa` y el plugin no lo confirma (era la D10).

## 2026-12-20 (53) — Contar las sesiones de salida, medir trenes con una herramienta y la ficha de la Class 143 (sin juego)

- **Sesiones de salida: 8 de 10.** `herramientas/salida.py` repasa las grabadas con la A.3. La que no cumple es `20261220T104839`, por
  Selly Oak (15 de 16). Tres de las ocho frenaron a 1,01–1,05 m/s², que la 0008 solo acepta yendo muy tarde. Las paradas que acabó el
  jugador (Sutton, Barnt Green y Five Ways, a 18–27 m) no cuentan. La 377/2 lleva 1 de las 5 que pide la Fase 5.
- **D8, pagada:** `herramientas/medir.py` saca de una sesión el freno por muesca y velocidad, el rodar, la cuesta, el centro a la punta, el
  freno interno y la respuesta. No escribe nada. Contrastada con la 323 y la 377/2: el freno, a 0,01 m/s² ([tren-nuevo](../docs/tren-nuevo.md) § 4).
- **Visto al contrastar (J55):** el centro a la punta sale 13,0 m en la 323 y 10,5 en la 377/2; V5 usa 12 y 10. No se cambia sin
  mirar antes una parada a ojo: en un andén justo como Bournville (punto a 0,2 m) la punta se saldría unos decímetros.
- **D9, pagada:** `simulador.bateria` vale para un tren sin episodios de V4, y usa el largo de su formación (o `--largo`). La 377/2 tiene ya
  `formaciones.json`. Las dos cumplen: 35 de 35 andenes y 49 casos de línea cada una.
- **Guía [tren-nuevo](../docs/tren-nuevo.md)** (la pedía la Fase 5).
- **Comprobado:** 419 tests, ruff, pyright y 11 contratos.
- **Class 143:** `trenes/class143/`, dos palancas, familia `curva`, script parcheado. V5 solo mira: le faltan `fisica.json` y el centro a la
  punta. El freno interno va SIN COMPROBAR. Los escenarios 5 y 6 localizan todas sus paradas.
- **[0010](decisiones/0010-traccion.md), propuesta:** cómo sería la tracción. Sin decidir.

## 2026-12-20 (52) — El 5O03 / 2U03 entero: 16 de 17, y dos arreglos en el freno según el horario

- **Sesiones del usuario** `20261220T102711_class323` (hasta Bromsgrove) y `20261220T104839_class323` (hasta Four Oaks): 61 km y 18
  paradas. A ±2 m, 16 de 17; New Street 08A no cuenta (no cabe). Nunca más de 1 mph de más, y ninguna suelta en los últimos 150 m.
- **Selly Oak: paró a 0,1 m del final, con el punto a 5.** Iba muy tarde y V5 esperaba para frenar con B3. Esperar baja el retraso
  calculado (de 18 a 5 s): el nivel pasó a «tarde» a 458 m, cuando hacían falta 0,82 m/s² y B2 da 0,75. V5 acabó en `apurar`, que
  mira el final del andén y no el punto. El mismo cambio al empezar a frenar se vio en otras cuatro, donde B2 aún llegaba.
- **Arreglo 1 (`nucleo/horario.py`):** no se baja de nivel si la parada, un rojo o un cartel ya piden lo del nivel de abajo. En el
  simulador, desde antes de frenar: Selly Oak, a 4,7 m (antes, 0,1); Bournville, Erdington, Chester Road y Sutton, a 0,3 m de su punto
  como mucho. Erdington y Chester Road frenan más: 1,02 y 0,99 m/s² (antes, 0,77 y 0,86).
- **El retraso saltaba de −396 a +443 s** a 15 km de Bromsgrove, y V5 frenó con −0,65 para un cartel yendo adelantado. El plugin da 8
  carteles: al entrar uno de 20 mph, los 10 km de detrás se contaban a 20 mph.
- **Arreglo 2:** con la lista llena (`Medidas.carteles_llenos`), lo que hay tras el último cartel se cuenta al límite más alto a la
  vista. Repetida la sesión: siempre «a tiempo», y el salto mayor es de 63 s.
- **Comprobado:** 408 tests, ruff, pyright y 11 contratos. **Sin ver en el juego.** Las dos sesiones, copiadas a `Z:`.

## 2026-12-20 (51) — El cambio del núcleo por la 377/2, aceptado (ADR 0009)

- **Decidido por el usuario:** `interno_normal` se queda en `nucleo/mundo.py`, como excepción y solo para este cambio
  ([0009](decisiones/0009-freno-interno-por-muesca.md)). Si otro tren pide tocar el núcleo, su propio ADR. Solo documentos, sin código.

## 2026-12-18 (50) — Mantenimiento: copia a `Z:`, documentos al día y archivo de sesiones (sin juego)

- **Copiadas a `Z:`** las seis sesiones de hoy de la 377 y `humo`; comprobado fichero a fichero. Informe pasado a las cuatro de la 377/2.
- **Documentos:** `docs/` y `plan/` cuentan ya con el segundo tren (J52 a J54, cómo se mide un tren nuevo en
  [mantenimiento](../docs/mantenimiento.md) § 4). Las sesiones 36 a 40, archivadas.
- **Visto al repasar:** la regla de no tocar `nucleo/` por un tren nuevo (arriba, «Decidir»), y dos deudas nuevas, D8 y D9.
- El juego (build `22053671`) y los 206 scripts parcheados siguen como en la tabla de mantenimiento. No se ha borrado nada.
- **Comprobado:** 405 tests, ruff, pyright y 11 contratos; la CI, en verde.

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

---

Las sesiones 1 a 41 están en [sesiones/2026-12.md](sesiones/2026-12.md).
