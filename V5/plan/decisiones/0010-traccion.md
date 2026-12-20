# 0010 — Cómo llevaría V5 la tracción

- **Estado:** Propuesta (nada hecho; se decide al cerrar la Fase 4)
- **Fecha:** 2026-12-20
- **Pregunta de origen:** [PLAN_DE_TRABAJO](../PLAN_DE_TRABAJO.md), Fase 7+; [ideas](../ideas/README.md)
- **Investigaciones relacionadas:** R-07 (frenos), R-08 (seguridad del tren)

## Contexto

Hoy V5 solo frena: acelera el jugador. Llevar la tracción es lo que falta para llegar justo a la hora, porque con solo el freno se
recupera poco ([0008](0008-freno-segun-el-horario.md)).

- **FACT:** V4 tenía pensados `planThrottle` y `evaluateCruise`, pero no se llegaron a hacer. No hay código que adaptar.
- **FACT:** en la 323 y la 377/2 la tracción va en la misma palanca que el freno; en la Class 143, en otra.
- **FACT:** la [0007](0007-seguridad-y-cesion.md) dice que V5 nunca da tracción y que de la estación se sale porque la da el jugador (A2).
- **FACT:** cuánto acelera cada muesca según la velocidad lo da ya `herramientas.medir` (2026-12-20). Falta sacarlo de las sesiones.
- **UNKNOWN:** si el jugador quiere dejar de acelerar él: es lo que le queda por hacer conduciendo.

## Opciones consideradas

1. **Dejarlo como está.** Sin riesgo, y conducir sigue siendo cosa del jugador. No se puede llegar justo a la hora.
2. **Mantener la velocidad.** El jugador acelera; cerca del límite, V5 pone la tracción justa para no pasarse ni caer. Al salir, siempre el
   jugador. Quita los toques de freno al pasar el límite por 0,5 mph, que es cuando más se le toma la palanca a V5.
3. **Todo:** salir de la estación, acelerar y mantener. Obliga a estar seguro de que las puertas están cerradas y la señal abierta, y un
   fallo mueve el tren cuando no debe.

## Decisión

**Sin decidir.** Se propone la 2, y la 3 solo después de que la 2 lleve 10 sesiones buenas. Con la 2:

- La decisión sale del mismo árbitro: con algo por lo que frenar, tracción a 0. Nunca tracción y freno a la vez.
- Nunca da tracción con el tren parado, con las puertas sin cerrar, si frena el propio tren o si el jugador ha tomado la palanca.
- Se apaga por configuración y viene apagada.

## Consecuencias

- Habría que enmendar la 0007 y medir la aceleración por muesca (`herramientas.medir` ya sabe hacerlo con el freno).
- La tracción sería otro dato del tren (`fisica.json`), y un tren sin medir no la tendría.
- Llegar a la hora justa pasaría a ser posible, y la 0008 se revisaría.
- **Pendiente del usuario:** si quiere la 1, la 2 o la 3.
