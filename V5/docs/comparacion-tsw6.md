# Comparación: Nexus V5 y TSW6 V3

Dos proyectos distintos con la misma idea: **el programa frena y tú conduces**. Este documento enseña cómo lo hace cada
uno, en qué punto va y qué puede aprender del otro. Es un documento vivo: cómo se actualiza está en [§ 7](#7-cómo-se-actualiza).

**Última revisión:** 2026-12-20 · TSW6 V3 en la sesión 27, rama `v3/plan-mod-y-m3a` · V5 como en la revisión del 2026-12-18
(Fase 4, sesión 50)

> **Ojo al comparar:** los dos frenan en el juego. TSW6 desde el 2026-12-06; V5 desde el 2026-12-13, con 46 paradas
> llevando el freno con la 323 y la 377/2. Lo nuevo de TSW6 (2026-12-20) está casi todo
> probado solo en el simulador; se dice en cada sitio.

---

## 1. Dónde está cada uno

| | TSW6 V3 | Nexus V5 |
| --- | --- | --- |
| Juego | Train Sim World 6 | Train Simulator Classic |
| Primer tren | M3A (Metro-North) | Class 323 (Cross City), sencilla y doble |
| Segundo tren | M7A, empezado | Class 377/2, en el juego desde el 2026-12-18; el Acela, freno medido |
| Arquitectura | Aprobada y programada | Aprobada (2026-12-12) |
| Simulador | Sí | Sí |
| Frena en el juego | **Sí**, desde el 2026-12-06 | **Sí**, desde el 2026-12-13 |
| Ahora mismo | Sesiones reales; varios carteles, semáforo en rojo y panel nuevo, por probar en el juego | Sesiones reales con informe, panel y freno según el horario; ajustando las paradas |

## 2. La idea que comparten

Los dos se preguntan diez veces por segundo: **¿cuánto tengo que frenar para llegar bien a cada cosa que viene?** Para cada
cartel o parada sale una deceleración, y manda la mayor:

```text
a_nec = (v² − v_objetivo²) / (2 · distancia útil)
distancia útil = distancia − margen − lo que se recorre mientras el freno responde
```

Solo se empieza a frenar cuando la cifra llega a **0,45 m/s²**, una frenada cómoda. Antes, la palanca es tuya. V5, además,
cambia ese umbral según el horario ([0008](../plan/decisiones/0008-freno-segun-el-horario.md)): 0,60 si va tarde y 0,85
(con B3) desde 10 s tarde.

**Ejemplo:** parada en un andén, llegando a 20 m/s (45 mph), en llano.

| | TSW6 (M3A) | V5 (323), a tiempo |
| --- | --- | --- |
| Frenar de 20 a 0 m/s a 0,45 m/s² | 447 m | 447 m |
| Mientras el freno responde | 29 m (1,45 s) | 15 m (0,75 s, lo que tarda en llegar a B2) |
| Margen antes del punto | 1 m | 5 m |
| **Empieza a frenar a** | **unos 477 m** | **unos 467 m** (yendo tarde, a 0,60 m/s², unos 353 m) |

## 3. Cómo frena cada uno

| | TSW6 V3 | Nexus V5 | Por qué es distinto |
| --- | --- | --- | --- |
| **Palanca** | Casi continua: cualquier punto de 0,27 a 0,63 | Muescas B1, B2 y B3, y entre ellas, de 0,05 en 0,05 desde −0,25 (J48) | Cada tren es como es |
| **Cuánto frena** | De 0,33 a 0,91 m/s² | B1 0,38 · B2 0,75 · B3 1,13 m/s², en proporción entre medias; igual con una unidad que con dos (J51) | Medido en cada juego |
| **De deceleración a palanca** | Curva al revés; entre muescas, la de más freno | Curva al revés, con algo de reserva; planifica con muescas enteras | Sin reserva, un freno flojo cuesta abajo se pasaba un rojo (simulador) |
| **Corrección** | Compara lo pedido con lo medido y ajusta | Igual, sin cambiar de posición por poco; si aun así no llega, `apurar` | Cada cambio es una orden (A.3) |
| **Respuesta del freno** | Fija: 1,45 s suelto, 0,9 s frenando | La dice el freno en cada momento; en la 323, el cilindro sube a 1,93 bar/s, sin retraso | El Acela tiene que recargar aire |
| **Frenos con memoria** | No los tiene | Familia `tuberia` (Acela) | El freno de aire recuerda lo gastado |
| **Pendiente** | La usa al final de la parada; el resto, por corrección | La de cada coche desde el principio, y la que pisará cada 10 m; por debajo del 0,75 % no cuenta (J42) | En TSC se lee la pendiente de la vía |
| **Al final de la parada** | Por debajo de 3 m/s no suelta si aún hace falta freno | Frenada final propia: si el freno más suave se queda corto, suelta, y vuelve a frenar una sola vez, cuando ese freno deja el tren en el punto | Con muescas, la regla de TSW6 soltaba y volvía a frenar (sesiones 38 y 40) |
| **Freno con el que planifica** | Toda la palanca | B2; B3 solo yendo muy tarde ([0007](../plan/decisiones/0007-seguridad-y-cesion.md) A5, 0008) | B3 pasa de 1,0 m/s² |
| **Si no llega** | Palanca al fondo: freno máximo de servicio | Freno máximo de servicio y aviso | La emergencia, en los dos, es tuya |

## 4. Cómo decide cada uno

| Situación | TSW6 V3 | Nexus V5 |
| --- | --- | --- |
| **Carteles** | Ve varios, con la lista del HUD; llega 1 mph por debajo y 10 m antes de cada uno. En el simulador, 60 → 45 → 20: 0 de 81 se pasan. Falta probarlo en el juego con dos que bajen | Ve varios: 90 → 75 → 25 sale solo. En el juego, nunca más de 1 mph por encima |
| **Límite vigente** | Frena a +0,5 mph y vuelve al límite | Igual |
| **Señal en rojo** | Para 20 m antes; con un andén a menos de 100 m detrás, a 5 m. En el simulador, 0 de 90 se pasan. **Apagado en el juego:** falta saber si el juego mide desde la cabeza o desde el centro del coche | Para 20 m antes ([0007](../plan/decisiones/0007-seguridad-y-cesion.md)); con un andén detrás de la señal, a 5 m (sesión 42) |
| **Distancia a la parada** | La da el juego | La calcula por la vía ([0004](../plan/decisiones/0004-distancia-a-la-parada.md)) |
| **Salir de la estación** | Retiene hasta acabar el embarque y suelta; arrancas tú | Deja el freno puesto; lo sueltas tú |
| **Frena el propio tren** | No manda nada; después quita su freno si no lo has tocado | No manda nada y no lo suelta por ti: en la 323 hay que llevar la palanca a 0 (J50, A4). Pita |
| **Sistema que limita la velocidad** | ATC: frena antes de que avise | El Acela lo lleva desconectado: sin ver |
| **Mueves la palanca** | Te cede esa frenada | Igual; visto en el juego (sesiones 33, 38 y 41) |
| **Botones de seguridad** | Los pulsas tú | Los pulsas tú; V5 avisa del AWS y del hombre muerto |
| **Según el horario** | No (es una idea) | Yendo tarde empieza más tarde y con más freno (0008) |

## 5. Qué resultados da

La meta de los dos es casi la misma: parar a ±2 m, no pasar un cartel por más de 1 mph y no provocar emergencias.

| | TSW6 V3 | Nexus V5 |
| --- | --- | --- |
| **Paradas en el juego** | 10 de 10, entre 0,2 y 0,8 m antes (2026-12-06; una, casi toda frenada por el jugador y el ACSES); 3 de 3 el 2026-12-20, entre 0,2 y 0,6 m antes | **46 de 46 a ±2 m de su punto (la meta es el 95 %)**, del 2026-12-13 al 18; la peor, a 1,5 m. En el 2P11 (sesión 41), 18 de 18 a 0,5 m como mucho |
| **Paradas en el simulador** | 198 de 198 a ±2 m, siempre antes del punto | 454 de 460 a ±2 m en la batería (las 6 que no, con el freno un 20 % más flojo de lo medido). El 2P11 por la vía real, de 1,7 m antes a 0,3 m después |
| **Límites en el juego** | — | Nunca más de 1 mph por encima, en los cinco viajes |
| **Deceleración máxima** | 0,62 m/s² (simulador) | En el juego, 0,78 m/s²; con B3, yendo muy tarde, 1,01 (aceptado en 0008; meta: 1,0) |
| **Precisión del freno** | Error medio por frenada casi siempre por debajo de 0,02 m/s² | Lo medido en el juego con la palanca quieta, a 0,03 m/s² de `fisica.json` como mucho |
| **El sistema anterior** | V2 | V4: 55 frenadas hasta parar con la 323, 0,71 m/s² de mediana y 1,03 de máximo (R-05) |
| **Distancia a la parada** | La del juego | Error de hasta el 0,07 %, de 300 m a 4 km; en el juego, 14 m en 23 km |

Las paradas de V5 se cuentan sin New St 08A (el andén es más corto que el tren) ni las que hizo el jugador. El punto es la
punta a 5 m del final del andén (en Wylde Green, 2,4).

**Dónde falla TSW6 hoy,** según sus notas:
- En los 2 últimos metros la palanca baila (0,56 → 0,64 y vuelve).
- Con nieve y el freno al máximo, las ruedas se bloquean. El velocímetro cae a 0 y V3 soltó el freno con el tren a 40 mph.
- El juego a veces da un cartel falso, a una distancia que no cambia: V3 frenó 5 s por uno (2026-12-20). Arreglado; falta verlo en el juego.
- Solo cuenta la pendiente al final de la parada, y no mira el horario.

**Dónde falla V5 hoy:**
- El tren simulado acumula error en las frenadas largas: hasta 70 m con la 323, y 7–18 m con la 377/2.
- Ante un rojo con un andén más allá, para a 5 m y no a 20.
- Con la 377/2, dio un toque de B2 de 2 s para bajar 0,5 mph en un cartel (sesión 49).
- Sin probar: un andén más corto que el tren, una parada en andén desde la segunda cabina y la emergencia del jugador.

## 6. Ideas para compartir

**Estado:** 💡 idea · 📐 en el diseño · 🧪 probándose · ✅ funciona en el juego · ❌ descartada, con el motivo

### De TSW6 a V5

| Nº | Idea | Estado en V5 |
| --- | --- | --- |
| T1 | Elegir lo que más freno pide, sin prioridades entre cartel, señal y andén | ✅ Desde la sesión 33 |
| T2 | No soltar en los últimos metros si aún hace falta freno | ✅ Con regla propia: mira dónde pararía el tren con el freno más suave. Ninguna suelta en los últimos 150 m en 25 paradas (sesiones 41 y 42) |
| T3 | Ceder la frenada cuando el jugador mueve la palanca | ✅ Sesiones 33, 38 y 41 |
| T4 | **No fiarse del velocímetro con las ruedas bloqueadas:** si cae a 0 de golpe, no soltar. Hay que ver si en TSC pasa | 💡 |
| T5 | Evitar el baile de los 2 últimos metros. En la 323 se notaría más, porque salta de muesca | ✅ Salió como «soltar y volver a frenar»; lo resolvió la frenada final (T2) |
| T6 | Corregir el simulador con paradas reales: en TSW6 decía 0,9 m y el juego da 0,5 | 🧪 El informe repite cada frenada con la palanca de verdad: 0–2 m de error en las cortas, mucho más en las largas. Fase 4, paso 5 |
| T7 | Guía paso a paso para meter un tren nuevo | ✅ [tren-nuevo](tren-nuevo.md), de la ficha al primer viaje (sesión 53) |

### De V5 a TSW6

| Nº | Idea | Estado en TSW6 |
| --- | --- | --- |
| N1 | **Que el freno diga de qué es capaz en cada momento,** en vez de una respuesta fija. Hará falta con trenes de freno de aire | 💡 |
| N2 | Un objetivo por cada cartel visible. El juego da la lista con un gancho en el HUD (su R-16) | 🧪 En el simulador y leyendo bien la lista en el juego (su 0013) |
| N3 | Parar ante un rojo, pidiendo que se vea varios ciclos seguidos | 🧪 En el simulador, con 3 ciclos seguidos; apagado en el juego (su 0014) |
| N4 | Contar la pendiente desde el principio de la frenada, no solo al final | 💡 |
| N6 | **Mirar si el juego aplica las pendientes suaves.** TSC ignora las de menos del 0,75 % en cada coche (J42). Al contarlo, el simulador pasó de fallar hasta 24 m a 1,4 m. En TSW6 se vería como un error que va al revés que la pendiente | 💡 |
| N5 | Guardar lo generado separado de lo corregido a mano, para rehacer un tren sin perder nada. En V5 ya está hecho (`ajustes.json`) | 💡 |
| N7 | **Cuánto freno usar según el horario:** yendo tarde, empezar más tarde y frenar más (V5, 0008). Con la palanca casi continua de TSW6 sería solo cambiar el umbral | 💡 |

### Sin resolver en ninguno

| Nº | Pregunta | Dónde se puede probar |
| --- | --- | --- |
| P1 | **Con pocas muescas, ¿cuándo conviene empezar?** Resuelta en el simulador de V5: **pronto**, con B2 y aflojando a B1. Detalle debajo | — |
| P2 | ¿Cambiar el margen y el umbral con lluvia o nieve? | TSW6: el juego dice si llueve o nieva |
| P3 | ¿Aprender de cada sesión? Que un programa proponga nuevas cifras de freno y tú las apruebes | El primero que tenga 10 sesiones limpias |

**P1, con la 323 en 229 simulaciones** (cuestas, episodios de V4 y trenes que frenan un 15 % más o menos):

| Se empieza a | Cómo sale | Deceleración media | Tarda de media | Incumplen la A.3 |
| --- | --- | --- | --- | --- |
| 0,36 m/s² | Casi todo con B1 | 0,35 | 222 s | 0 |
| **0,45 (hoy)** | Unos segundos de B2 y el resto con B1 | 0,44 | 220 s | 0 |
| 0,55 | Más rato de B2 | 0,53 | 216 s | 0 |
| 0,65 | Casi todo con B2 | 0,63 | 217 s | 4 |
| 0,72 | Todo con B2 | 0,69 | 211 s | 9, y 4 veces necesita B3 |

Esperar ahorra segundos, pero deja sin reserva: si el tren frena un 15 % menos de lo medido, B2 ya no llega. Para TSW6, con
una palanca casi continua, no cambia nada.

*Después (sesiones 40–42):* el usuario dejó 0,45 para ir a tiempo y pidió que cuánto freno usar dependa del horario
(0008, N7). Con la palanca entre muescas, la diferencia entre B1 y B2 se suaviza.

## 7. Cómo se actualiza

- **Cuándo:** al cerrar una fase de cualquiera de los dos, o cuando una idea cambie de estado. También si lo pides.
- **Qué:** la fecha y la versión de arriba, las tablas que cambien y el estado de las ideas.
- **Una idea no pasa sola de un proyecto a otro.** Se prueba primero en el simulador del que la recibe y la apruebas tú.
  Si cambia una decisión, lleva su ADR en ese proyecto.
- **Los números no se borran al cambiar:** pasan a la tabla de abajo, para ver si vamos a mejor.

| Fecha | Proyecto | Qué cambió | Antes → después |
| --- | --- | --- | --- |
| 2026-12-06 | TSW6 | El cálculo, corregido con el simulador (su 0010) | Paradas a ±2 m: 106 → 144 de 144 |
| 2026-12-09 | TSW6 | Mantiene la velocidad del ATC sin esperar al aviso | Avisos en 96 bajadas simuladas: 1273 → 2 |
| 2026-12-12 | V5 | Primera vez que conduce, en el simulador | 0 → 460 de 460 paradas a ±2 m |
| 2026-12-13 | V5 | Primeras paradas llevando el freno en el juego | 0 → 3 de 3 a ±2 m |
| 2026-12-13 | V5 | La batería mide también las sueltas en los últimos metros, con frenos un 10–20 % distintos | 460 → 454 de 460 a ±2 m; frenadas que sueltan y vuelven a frenar: 189 → 83 |
| 2026-12-14 | V5 | El 2P11 entero en el juego | 18 de 18 a ±2 m; 0 sueltas en los últimos 150 m |
| 2026-12-17 | V5 | Llegar a la hora: B2 desde 0 s tarde y B3 desde 10 | Five Ways simulado: 47 → 4 s tarde; en el juego, 6 de 6 a ±2 m |
| 2026-12-18 | V5 | Segundo tren, la Class 377/2, en el juego | 4 de 4 a ±2 m (la peor, a 0,6 m) |
| 2026-12-20 | TSW6 | Ve todos los carteles por delante (su 0013), en el simulador | 60 → 45 → 20: se pasan 12 → 0 de 81 |
| 2026-12-20 | TSW6 | Para ante un rojo (su 0014), en el simulador | No frenaba → 0 de 90 se pasan |

**De dónde sale cada cosa.** TSW6 V3: `nucleo/arbitro.py`, `mando/curva/mando.py`, `politicas/`, `trenes/m3a_mnr/fisica.json`,
sus ADR 0010–0014 y su bitácora. V5: [arquitectura.md](arquitectura.md), [R-07](../plan/investigaciones/R-07-modelo-de-frenado.md),
[R-08](../plan/investigaciones/R-08-sistemas-de-seguridad.md), [SESIONES](../plan/SESIONES.md) y los `informe.md` de
`datos/sesiones/` (copia en `Z:`).
