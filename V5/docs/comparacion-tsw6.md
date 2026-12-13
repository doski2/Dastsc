# Comparación: Nexus V5 y TSW6 V3

Dos proyectos distintos con la misma idea: **el programa frena y tú conduces**. Este documento enseña cómo lo hace cada
uno, en qué punto va y qué puede aprender del otro. Es un documento vivo: cómo se actualiza está en [§ 7](#7-cómo-se-actualiza).

**Última revisión:** 2026-12-12 · TSW6 V3 en `33d5bd9` (2026-12-09) · V5 llevando el freno en el juego (Fase 4, paso 3); solo se han revisado esas filas

> **Ojo al comparar:** lo de TSW6 está funcionando en el juego. El freno de V5 **lleva tres paradas en
> el juego** (2026-12-13): casi todos sus resultados son del simulador, con la física medida en el juego.

---

## 1. Dónde está cada uno

| | TSW6 V3 | Nexus V5 |
| --- | --- | --- |
| Juego | Train Sim World 6 | Train Simulator Classic |
| Primer tren | M3A (Metro-North) | Class 323 (Cross City) |
| Segundo tren | M7A, empezado | Acela, freno medido |
| Arquitectura | Aprobada y programada | Aprobada (2026-12-12) |
| Simulador | Sí | Sí |
| Frena en el juego | **Sí**, desde el 2026-12-06 | Fase 4 |
| Ahora mismo | Sesiones reales, panel y segundo cartel | Conduce en el simulador; falta situarlo en la vía real |

## 2. La idea que comparten

Los dos se preguntan diez veces por segundo: **¿cuánto tengo que frenar para llegar bien a cada cosa que viene?** Para cada
cartel o parada sale una deceleración, y manda la mayor:

```text
a_nec = (v² − v_objetivo²) / (2 · distancia útil)
distancia útil = distancia − margen − lo que se recorre mientras el freno responde
```

Solo se empieza a frenar cuando la cifra llega a **0,45 m/s²**, una frenada cómoda. Antes, la palanca es tuya.

**Ejemplo:** parada en un andén, llegando a 20 m/s (45 mph), en llano.

| | TSW6 (M3A) | V5 (323), previsto |
| --- | --- | --- |
| Frenar de 20 a 0 m/s a 0,45 m/s² | 447 m | 447 m |
| Mientras el freno responde | 29 m (1,45 s) | unos 30 m (1–2 s, por afinar) |
| Margen antes del punto | 1 m | 5 m |
| **Empieza a frenar a** | **unos 477 m** | **unos 482 m** |

## 3. Cómo frena cada uno

| | TSW6 V3 | Nexus V5 | Por qué es distinto |
| --- | --- | --- | --- |
| **Palanca** | Casi continua: cualquier punto de 0,27 a 0,63 | Muescas: B1, B2 y B3 | Cada tren es como es |
| **Cuánto frena** | De 0,33 a 0,91 m/s² | B1 0,39 · B2 0,76 · B3 1,03–1,13 m/s² | Medido en cada juego |
| **De deceleración a palanca** | Curva al revés; entre muescas, la de más freno | Curva al revés y muesca | La 323 se queda entre muescas (2026-12-13): V5 lo usa, de 0,05 en 0,05 |
| **Corrección** | Compara lo pedido con lo medido y ajusta | Igual, sin cambiar de muesca por poco | En V5, un cambio de muesca se nota |
| **Respuesta del freno** | Fija: 1,45 s suelto, 0,9 s frenando | La dice el freno en cada momento | El Acela tiene que recargar aire |
| **Frenos con memoria** | No los tiene | Familia `tuberia` (Acela) | El freno de aire recuerda lo gastado |
| **Pendiente** | La usa al final de la parada; el resto, por corrección | La suma desde el principio | En TSC se lee la pendiente de la vía |
| **Al final de la parada** | Por debajo de 3 m/s no suelta si aún hace falta freno | La misma regla | Copiado de TSW6 |
| **Si no llega** | Palanca al fondo: freno máximo de servicio | Freno máximo de servicio y aviso | La emergencia, en los dos, es tuya |

## 4. Cómo decide cada uno

| Situación | TSW6 V3 | Nexus V5 |
| --- | --- | --- |
| **Carteles** | Ve el siguiente. Llega 1 mph por debajo y 10 m antes | Ve varios: 90 → 75 → 25 sale solo |
| **Límite vigente** | Frena a +0,5 mph y vuelve al límite | Igual |
| **Señal en rojo** | No frena | Para 20 m antes ([0007](../plan/decisiones/0007-seguridad-y-cesion.md)) |
| **Distancia a la parada** | La da el juego | La calcula por la vía ([0004](../plan/decisiones/0004-distancia-a-la-parada.md)) |
| **Salir de la estación** | Retiene hasta acabar el embarque y suelta; arrancas tú | Deja el freno puesto; lo sueltas tú |
| **Frena el propio tren** | No manda nada; después quita su freno si no lo has tocado | Igual |
| **Sistema que limita la velocidad** | ATC: frena antes de que avise | El Acela lo lleva desconectado: sin ver |
| **Mueves la palanca** | Te cede esa frenada | Igual |
| **Botones de seguridad** | Los pulsas tú | Los pulsas tú |

## 5. Qué resultados da

La meta de los dos es casi la misma: parar a ±2 m, no pasar un cartel por más de 1 mph y no provocar emergencias.

| | TSW6 V3 | Nexus V5 |
| --- | --- | --- |
| **Paradas en el juego** | 10 de 10, entre 0,2 y 0,8 m antes (2026-12-06; una, casi toda frenada por el jugador y el ACSES) | 3 de 3 llevando V5 el freno, entre 1,6 m pasado el punto y 0,8 m antes (2026-12-13) |
| **Paradas en el simulador** | 198 de 198 a ±2 m, siempre antes del punto | 460 de 460 a ±2 m, de 2,0 m antes a 0,5 m después. En la vía real de Cross City, 57 de 57, de 0,2 a 1,7 m antes |
| **Deceleración máxima** | 0,62 m/s² (simulador) | 0,93 m/s² (simulador; meta: 1,0) |
| **Precisión del freno** | Error medio por frenada casi siempre por debajo de 0,02 m/s² | — |
| **El sistema anterior** | V2 | V4: 55 frenadas hasta parar con la 323, 0,71 m/s² de mediana y 1,03 de máximo (R-05) |
| **Distancia a la parada** | La del juego | Error de hasta el 0,07 %, de 300 m a 4 km |

**Dónde falla TSW6 hoy,** según sus notas:
- En los 2 últimos metros la palanca baila (0,56 → 0,64 y vuelve).
- Con nieve y el freno al máximo, las ruedas se bloquean. El velocímetro cae a 0 y V3 soltó el freno con el tren a 40 mph.
- Solo conoce el cartel siguiente. Con 60 → 45 → 20 no sabe del 20 hasta pasar el 45.

## 6. Ideas para compartir

**Estado:** 💡 idea · 📐 en el diseño · 🧪 probándose · ✅ funciona en el juego · ❌ descartada, con el motivo

### De TSW6 a V5

| Nº | Idea | Estado en V5 |
| --- | --- | --- |
| T1 | Elegir lo que más freno pide, sin prioridades entre cartel, señal y andén | 🧪 |
| T2 | No soltar en los últimos metros si aún hace falta freno | 🧪 En V5 mira dónde pararía el tren con el freno más suave |
| T3 | Ceder la frenada cuando el jugador mueve la palanca | 🧪 |
| T4 | **No fiarse del velocímetro con las ruedas bloqueadas:** si cae a 0 de golpe, no soltar. Hay que ver si en TSC pasa | 💡 |
| T5 | Evitar el baile de los 2 últimos metros. En la 323 se notaría más, porque salta de muesca | 💡 |
| T6 | Corregir el simulador con paradas reales: en TSW6 decía 0,9 m y el juego da 0,5 | 💡 Fase 4 |
| T7 | Guía paso a paso para meter un tren nuevo | 💡 Fase 5 |

### De V5 a TSW6

| Nº | Idea | Estado en TSW6 |
| --- | --- | --- |
| N1 | **Que el freno diga de qué es capaz en cada momento,** en vez de una respuesta fija. Hará falta con trenes de freno de aire | 💡 |
| N2 | Un objetivo por cada cartel visible. V3 tiene el mismo plan, pero el juego aún no le da el segundo (su R-16) | 💡 |
| N3 | Parar ante un rojo, pidiendo que se vea varios ciclos seguidos | 💡 V3 lo aplazó (su 0012) |
| N4 | Contar la pendiente desde el principio de la frenada, no solo al final | 💡 |
| N6 | **Mirar si el juego aplica las pendientes suaves.** TSC ignora las de menos del 0,75 % en cada coche (J42). Al contarlo, el simulador pasó de fallar hasta 24 m a 1,4 m. En TSW6 se vería como un error que va al revés que la pendiente | 💡 |
| N5 | Guardar lo generado separado de lo corregido a mano, para rehacer un tren sin perder nada. En V5 ya está hecho (`ajustes.json`) | 💡 |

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

## 7. Cómo se actualiza

- **Cuándo:** al cerrar una fase de cualquiera de los dos, o cuando una idea cambie de estado. También si lo pides.
- **Qué:** la fecha y la versión de arriba, las tablas que cambien y el estado de las ideas.
- **Una idea no pasa sola de un proyecto a otro.** Se prueba primero en el simulador del que la recibe y la apruebas tú.
  Si cambia una decisión, lleva su ADR en ese proyecto.
- **Los números no se borran al cambiar:** pasan a la tabla de abajo, para ver si vamos a mejor.

| Fecha | Proyecto | Qué cambió | Antes → después |
| --- | --- | --- | --- |
| 2026-12-06 | TSW6 | El cálculo, corregido con el simulador (su 0010) | Paradas a ±2 m: 106 → 144 de 144 |
| 2026-12-12 | V5 | Primera vez que conduce, en el simulador | 0 → 460 de 460 paradas a ±2 m |
| 2026-12-09 | TSW6 | Mantiene la velocidad del ATC sin esperar al aviso | Avisos en 96 bajadas simuladas: 1273 → 2 |

**De dónde sale cada cosa.** TSW6 V3: `nucleo/arbitro.py`, `mando/curva/mando.py`, `politicas/`, `trenes/m3a_mnr/fisica.json`,
sus ADR 0010–0012 y su bitácora. V5: [arquitectura.md](arquitectura.md), [R-07](../plan/investigaciones/R-07-modelo-de-frenado.md)
y [R-08](../plan/investigaciones/R-08-sistemas-de-seguridad.md).
