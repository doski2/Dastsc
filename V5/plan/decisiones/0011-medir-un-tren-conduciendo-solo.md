# 0011 — Un programa aparte acelera y frena solo para medir un tren nuevo

- **Estado:** Aceptada
- **Fecha:** 2026-12-20
- **Pregunta de origen:** idea del usuario: él carga el escenario con el tren nuevo y V5 hace el resto
- **Investigaciones relacionadas:** R-02 (contrato), R-07 (frenos), R-08 (seguridad del tren)

## Contexto

Para que V5 lleve un tren hacen falta sus números: cuánto frena cada posición a cada velocidad, cómo rueda y cómo responde el freno.
Hasta ahora salían de una sesión conducida a mano con una tabla delante ([tren-nuevo](../../docs/tren-nuevo.md) § 3).

- **FACT:** `herramientas.medir` necesita frenadas enteras con la palanca quieta y ratos en neutro. A mano salen pocas: en las sesiones de
  la 377/2 hicieron falta tres viajes.
- **FACT:** la [0007](0007-seguridad-y-cesion.md) dice que V5 nunca da tracción, y el plugin lo garantiza con los rangos (C3).
- **FACT:** si Python se cae, la palanca se queda donde está (C4). Frenando no importa; con tracción, el tren seguiría acelerando.
- **UNKNOWN:** el juego no dice dónde acaba la vía.

## Opciones consideradas

1. **Seguir a mano.** Sin riesgo, pero lento y con medidas que faltan.
2. **Que lo haga V5 normal.** Mete la tracción en la conducción de siempre, que es lo que la 0010 deja sin decidir.
3. **Un programa aparte,** que solo mide y solo lo arranca el usuario para eso.

## Decisión

**La 3.** `nexus5.herramientas.medir_tren`, con `Medir_Tren.bat`. Es el único programa de V5 que da tracción. La 0007 no cambia para
la conducción normal, y esto no decide la [0010](0010-traccion.md).

**Qué hace.** Cada prueba: acelerar, 12 s en neutro, frenar hasta 0 con una posición fija y esperar parado. Con todas las posiciones de
servicio, a 20 mph y a la velocidad que deje el límite. Mira qué hay ya medido en sesiones suyas y hace solo lo que falta.

**Vale para otros trenes** porque lo que cambia sale de sus ficheros:

| Qué cambia | De dónde sale |
| --- | --- |
| Una palanca o dos, hacia dónde frena y tira | `tren.json` |
| Cuántas posiciones probar; una palanca sin muescas, en cuartos | `muescas.json` |
| Cuánto se fía del freno al principio | `fisica.json` si lo hay; si no, 0,3 m/s² con el servicio máximo |
| Qué pruebas hacer | La familia del freno, en `pruebas.PLANES` |

Solo existe el plan de la familia `curva`. Con las demás (`suppression` del Acela, `por_tiempo`) **se niega y lo dice**: allí cuánto
frena no depende solo de dónde está la palanca, y hace falta otro plan de pruebas.

**Cuidados:**

1. Solo acelera si, frenando con lo que ya sabe seguro (el 70 % de lo medido) y contando la cuesta como bajada, para 60 m antes de un rojo,
   cumple los carteles y no llega a 200 m del final de los km que da el usuario. Una señal que no dice cómo está cuenta como roja.
2. Empieza despacio y con el servicio máximo: es el que usará si algo va mal. Nunca la emergencia, ni tracción y freno a la vez.
3. Si el jugador mueve una palanca, el tren es suyo y no vuelve. Con dos palancas, si tocó el freno, antes se quita la tracción.
4. Si el tren frena por su cuenta, para y acaba. El AWS, el hombre muerto y las puertas siguen siendo del jugador (A4).
5. Al acabar por lo que sea (Ctrl+C, `PARAR`, un fallo), deja puesto el servicio máximo.
6. **Vigilante en el plugin (contrato 5.1):** con 4 s sin órdenes, el plugin quita la tracción y frena él solo. Con un plugin que no lo sabe
   hacer, el programa no empieza.

## Consecuencias

- El plugin cambia (`build` `20261220a`): hay que volver a ponerlo una vez. A V5 normal no le afecta: no pide el vigilante.
- `nucleo/` no cambia. `medir` da también lo que acelera cada posición de tracción, que es lo que le faltaba a la 0010.
- El programa propone números y el usuario decide: no escribe nada en `trenes/`.
- **Comprobado en el juego** con la 323 (2026-12-20, 6,6 km): sale el freno de `fisica.json` a 0,002 m/s². Falta la Class 143.
- El jugador tiene que contestar al hombre muerto y al AWS. El programa pita si la ficha del tren dice cuáles son.
- No ve topes de vía ni mira los andenes: el escenario no se puntúa, y los km los dice el usuario.
