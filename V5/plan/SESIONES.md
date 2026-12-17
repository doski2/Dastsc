# Bitácora de sesiones (planificación V5)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba.

---

## Siguiente — empezar por aquí

Hechas las pruebas 1 a 4 (2026-12-12). Todo desde `V5/` (`cd V5`).

**Cómo está todo:**
- **V5 está puesto en el juego** desde el final de la sesión 34. Las capturas están copiadas en `Z:` hasta `20261212T191943.jsonl`, y las
  sesiones de V5 hasta `20261214T014526_class323` (sesión 41).
- El usuario deja aquí las sesiones con guion: lo que falta se mide mientras juega, si no bloquea el plan.

**Fase 4** ([PLAN_DE_TRABAJO](PLAN_DE_TRABAJO.md)): paso 1, «solo mirando», **probado en el juego** (sesión 30).

Paso 2, el **informe de sesión**, hecho (sesión 31): `python -m nexus5.herramientas.informe`.

**Paso 3, mandar el freno: probado en el juego (sesión 33).** V5 paró solo en tres andenes, a 3,4 · 4,7 · 5,8 m (objetivo, 5).

**Últimos metros:** la palanca entre muescas, **probada en el juego** (sesión 38, 2P11): 6 paradas de V5 a 1,6–5,3 m del final.
El soltar y volver a frenar seguía en el juego (sesión 40, Alvechurch); arreglado en la sesión 40 y **probado en el juego** (sesión 41,
2P11 entero: 19 paradas a 0,6–5,5 m, ninguna suelta en los últimos 150 m).

**Paso 4, ceder la palanca: hecho sin juego (sesión 35).**

**Paso 6, el panel en vivo: hecho (sesión 36).** Se abre solo con `Iniciar_Nexus_V5.bat`.

**Lo siguiente:**
1. Copiar a `Z:` las sesiones nuevas de `datos/sesiones/` (posteriores a `20261214T014526_class323`) y pasarles el informe.
2. El freno según el horario (0008), con los umbrales de la sesión 42 (B2 desde 0 s tarde, B3 desde 10): falta verlos en el juego,
   sobre todo una frenada con B3 (cómo para y si es cómoda), ver que el
   retraso de la sesión 41 ya no salta al arrancar, y que `DueTime` es la llegada (HUD).
3. El paso 5 (medir y ajustar) y el 7 (las 10 sesiones de salida): `20261213T161609_class323` es la primera buena.
4. Preguntar al usuario qué le parece el panel.

**Ojo al probar cosas:** si el usuario está jugando, no lanzar otro agente ni `humo`: configuran su mismo plugin.

**Mientras el usuario juega, con los logs** (decisión suya, 2026-12-13): arranca `Iniciar_Nexus_V5.bat`, conduce y después se pasa el
informe. Queda por ver ahí: la frenada final (sesión 38), cuánto frenan −0,35 a −0,45, una parada desde la segunda
cabina (J46), y qué pasa si toma la palanca o frena el tren. Con `humo class323 --entre`, si algún día apetece, −0,20 a −0,10.

**Para volver a probar con el juego:** en el menú o cerrado, `herramientas\lab_instalar.ps1 -Modo v5`; después
`uv run python -m nexus5.agente` (lo puede lanzar Claude). Al acabar, Ctrl+C y `-Modo v4`.

**Mientras el usuario juega:** los logs de V4 no sirven para esto (no guardan posición ni tubería). Hace
falta NexusLab (`-Modo lab` antes de cargar el escenario, sin V4) y la grabadora, que puede lanzar Claude:
1. Andén más corto que el tren (New Street 08A), la otra cabina y una unidad frente a dos: prueba 5 del
   [guion](GUION_SESION_JUEGO.md) (R-01, R-07). Antes de que V5 pare sola en un andén así.
2. R-07: aflojar a medias sin pasar por 0 (P42DC), y el aflojado de un mercancías (GP38-2 o SD70M).
3. La Class 350 en Cross City: qué definición de `AWS` (repetido en el blueprint) usa el juego,
   comparando con la lista de la DLL (R-03).
4. El ICE T: qué muesca de `VirtualBrake` es la emergencia (R-03).
5. R-02: modo de escritura `rename`, valores entre muescas, captura con `--sin-raildriver`. Las muescas,
   antes de que V5 mande el freno (Fase 4).

**Decidir (usuario):** si el arreglo de J37 se lleva al Lua de V4.

---

## 2026-12-17 (42) — Llegar siempre a la hora (sin juego)

- **Panel:** la caja de la palanca enseña la aceleración con signo (+ acelera, − desacelera).
- **El usuario no quiere margen de retraso:** los 30 s se acumulan. Ahora «tarde» (B2) desde 0 s y «muy tarde» (B3) desde 10 s,
  con histéresis de 5 ([0008](decisiones/0008-freno-segun-el-horario.md)). En el simulador, hasta 42 s menos de retraso en Five
  Ways y las mismas paradas. Sin probar en el juego.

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

## 2026-12-13 (35) — Fase 4, paso 4: V5 cede la palanca y vuelve (sin juego)

- **Fallo encontrado y arreglado:** si el jugador ya frenaba más de lo que quería V5, V5 le aflojaba el freno, y con la emergencia
  puesta se la quitaba. Ahora nunca afloja un freno del jugador. No se había visto en el juego.
- **Probado de principio a fin con el tren simulado:** emergencia del jugador (no se toca, y la siguiente frenada es de V5) y frenada
  del propio tren (V5 espera y después para a 5,5 m del final).
- **La 323 no suelta su freno hasta que la palanca está a 0** (J50, R-08). V5 no lo hace por el jugador: es A4.
- **Avisos:** «hombre muerto: contesta» (`DVDAlarm`), y pita si frena el propio tren en marcha.
- **El informe dice más:** cuánto frenó cada posición de la palanca y, si mandaba V5, cuántas veces la movió, cuándo se la tomaste y
  si soltó en los últimos 60 m. En las sesiones guardadas, lo medido cuadra con `fisica.json` a 0,03 m/s² como mucho.
- **`Iniciar_Nexus_V5.bat`,** para que el usuario lo arranque solo.
- **Comprobado:** 358 tests y la batería, igual que en la sesión 34.

## 2026-12-13 (34) — Los últimos metros, sin soltar y volver a frenar (sin juego)

- **V5 usa la palanca entre muescas** en la 323, de 0,05 en 0,05 (`paso_fino` en `ajustes.json`; sin él, solo muescas). Frena
  con una posición suave desde el principio y la va bajando. Planifica igual que antes, con B2 (0007, A5).
- **Solo de −0,25 en adelante,** que es lo medido (J48). Más abajo solo suavizaría los últimos 2 mph y, si ahí el juego no frenase
  en proporción, la parada se iría hasta 6,5 m. Con lo elegido, en el peor caso, 3,1 m, y ningún rojo pasado.
- **Pide algo más de lo justo** (`SUBIR_FINO`, `EMPEZAR_FINO`): sin esa reserva, un freno flojo cuesta abajo se pasaba un rojo.
- **Las 8 paradas de las dos sesiones, recalculadas:** ninguna suelta en el tramo final; antes, las 8. Cuesta abajo sigue
  frenando y soltando para mantener el límite.
- **Wylde Green mide casi lo que el tren** (la 323 doble): ahí V5 lo centra y el objetivo es 2,4 m, no 5.
- **`humo --entre`** prueba además posiciones por debajo de la primera muesca. Si el tren se mueve, vuelve al freno de servicio.
- **Comprobado:** 347 tests y la batería (632 casos): 460 de 460 paradas a ±2 m y 0,76 m/s² como mucho. Falta en el juego.

## 2026-12-13 (33) — V5 lleva el freno en el juego por primera vez

Servicio 2G10 / 5U26 con la 323 doble, de antes de Sutton Coldfield a Erdington. Plugin, 15,7 ciclos por segundo.

- **Parado, `humo --mover --entre`:** todo bien. La palanca se queda en −0,375 y −0,625, y el freno la sigue (J48).
- **Tres paradas de V5:** Wylde Green a 3,4 m del final, Chester Road a 4,7 y Erdington a 5,8. Las tres a ±2 m del objetivo, con
  0,78 m/s² como mucho. El simulador, desde el mismo sitio, daba 3,4 · 3,8 · 5,7.
- **En Sutton Coldfield** el jugador movió la palanca a 24 mph y V5 le dejó la frenada, como debe.
- **Arreglado: una frenada por el límite se alargaba.** Al pasarse 0,5 mph a 870 m del andén, V5 siguió frenando, muy suave, para
  la parada. Ahora otro objetivo solo toma el relevo si ya pide el 75 % de lo que hace falta para empezar.
- **Por pulir:** en los últimos metros suelta y vuelve a frenar (en Wylde Green a 18 y a 10 m; en Erdington, dos veces).
- **Sin cambiar:** cuesta abajo baja hasta 3 mph por debajo del límite antes de soltar. Es lo acordado (arquitectura § 4).
- **F11 no funciona:** el juego se ejecuta como administrador (J49). El pitido tampoco sonaba, porque el usuario tiene apagados los
  sonidos de Windows; ahora usa otro que no depende de ellos, sin oír todavía.
- **Comprobado:** la batería (632 casos) cumple y 343 tests. El arreglo no se ha visto en el juego.

## 2026-12-13 (32) — Fase 4, paso 3: V5 puede llevar el freno (sin juego)

- **`agente --mandar`:** las órdenes del núcleo llegan al plugin. Este solo acepta la palanca de suelto a servicio máximo: ni
  emergencia ni tracción. Sin `--mandar` todo sigue igual y el plugin no deja mover nada.
- **Para quitárselo (`agente/parar.py`):** F11, que alterna; mover el freno, que le quita esa frenada; `datos/PARAR` y Ctrl+C. F8 no
  vale: en la 323 cambia el cartel de destino. Si V5 falla, deja de mandar y no vuelve. Siempre se queda la palanca donde está.
- **Pita** cuando deja de mandar, cuando no llega a parar y cuando la palanca no le responde: la consola no se ve jugando.
- **El log** apunta cada orden y si V5 mandaba. El informe distingue las sesiones en las que el freno lo llevaba V5.
- **`humo --entre`**, para saber dónde se queda la palanca entre dos muescas. V5 solo pide muescas enteras.
- **Comprobado:** con un tren simulado para a 5 ± 2 m, también tras quitarle y devolverle la palanca, y con el plugin Lua de verdad
  mueve el freno una sola vez. 342 tests. Falta todo en el juego.

## 2026-12-13 (31) — Fase 4, paso 2: el informe de una sesión (sin juego)

- **`herramientas/informe.py`:** tu parada y la que habría hecho V5, lado a lado, y los carteles. V5 conduce el tren simulado desde
  donde habría tomado la palanca, por la vía, las cuestas, los límites y las señales que se grabaron.
- **Con la sesión 30,** V5 habría parado a 5,9 · 5,7 · 5,8 · 5,8 · 5,0 m del final (el jugador, a 6,8 · 6,9 · 19,8 · 37 · 16), con
  0,78 m/s² como mucho (el jugador, 1,17). Es un cálculo.
- **Cuánto fiarse:** cada frenada se repite también con la palanca del jugador. En cuatro el tren simulado para a 0,3–2,4 m del de
  verdad. En la de Bromsgrove, a 161 m, tras 3,3 km: en una bajada del 2,63 % la pendiente empuja algo menos de lo que cree V5 (J47).
- **Fallo grave encontrado y arreglado (J46):** desde la segunda cabina la aceleración del juego llega con el signo al revés. V5
  creía que el freno fallaba y pedía más del necesario (`apurar` en 1040 ciclos; ahora, 0). Ahora usa el cambio de la velocidad.
  El simulador no podía verlo, porque daba el signo bueno.
- **Comprobado:** la batería completa (632 casos) cumple. 331 tests. El arreglo no se ha visto en el juego.

## 2026-12-13 (30) — V5 en el juego, solo mirando: funciona

El usuario condujo el 5O03 / 2U03 con la 323 doble, de la salida a Bromsgrove y, desde la otra cabina, hasta Kings Norton.

- **Reconoció el tren y el servicio en 2 s.** Con el cambio de cabina siguió bien: Bromsgrove hecha, la siguiente Barnt Green.
- **Distancia `buena` siempre que había parada.** Se separó del odómetro 14,1 m como mucho en 23,2 km, y 2,6 m en 14,3 km.
- **Unos 16 ciclos por segundo** (se esperaban 10), hueco máximo de 0,3 s, 8 ciclos perdidos en total y ningún error del plugin.
- **Paradas del jugador,** hasta el final del andén: 6,8 · 6,9 · 19,8 · 37 · 16 m. V5 apunta a 5 m.
- **Dónde habría empezado a frenar V5:** Barnt Green a 1333 m (77 mph), Longbridge a 208 m (29,5), Northfield a 815 m (60),
  Kings Norton a 362 m (39,4). Nunca `no_llega`. *Corregido en la sesión 31:* aquí ponía que V5 pasaba a `apurar` porque el
  jugador frenaba más tarde, y no: era el signo de la aceleración (J46). Arreglado, no apura ni una vez.
- **Arreglado: 3,9 ms por ciclo con la parada a 23 km.** Buscaba todo el camino en cada ciclo. Ahora recuerda el recorrido desde
  el final de cada tramo: repetida la sesión, de 2,96 a 0,23 ms, con las 20.188 decisiones idénticas.
- **Arreglado: carpetas de un instante.** Al cambiar de cabina el juego pasa por otros vehículos; las sesiones de menos de 50
  ciclos ya no se guardan.
- **Ojo:** las puertas solo se han visto en tres paradas, todo con un tren y un servicio. El arreglo se ha comprobado repitiendo la
  sesión, no en el juego.
- 322 tests.

## 2026-12-13 (29) — Fase 4, paso 1: V5 en vivo, solo mirando (sin juego)

- **`agente/`:** el bucle en vivo. Cada sesión del plugin empieza de cero: tren (DLL), configuración, escenario y ruta, lo lento en
  otro hilo. Dice por la consola la parada siguiente, cuándo frenaría y por qué, y dónde se ha parado.
- **No puede mover nada:** la configuración no lleva `escribir`. Hay un test con el plugin Lua de verdad: rechaza la orden.
- **R-09 resuelta sin índice** (`reconocer.py`): la hora sale de los `ScenarioProperties.xml` en 0,2 s. Acierta con las capturas.
  Encontró que la captura `114527` es del 2P11 y no del 2R73.
- **Dos logs por sesión** en `datos/sesiones/`. El técnico, comprimido, se lee aunque el programa se corte.
- **`lab/en_vivo.py`:** el mismo proceso con una captura, o con una sesión grabada, en el sitio del juego.
- Con las capturas: 0,4 ms por ciclo, p99 de 1,6.
- **Sin ver todavía:** todo con el juego delante. Los escenarios en `.ap` no se leen. Si a un tren le faltan varios mandos, el plugin los
  dice de uno en uno y cada uno cuesta 2 s.

---

Las sesiones 1 a 28 están en [sesiones/2026-12.md](sesiones/2026-12.md).
