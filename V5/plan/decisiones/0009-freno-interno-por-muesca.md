# 0009 — El núcleo admite que el freno interno marque más que la palanca

- **Estado:** Aceptada
- **Fecha:** 2026-12-20 (el cambio es del 2026-12-18, sesión 47)
- **Pregunta de origen:** [SESIONES](../SESIONES.md), «Decidir», sesión 50
- **Investigaciones relacionadas:** R-08 (seguridad del tren)
- **Excepción a:** «un tren nuevo no puede cambiar `nucleo/`» ([PLAN_DE_TRABAJO](../PLAN_DE_TRABAJO.md), Fase 5 y regla permanente 3)

## Contexto

V5 no manda nada cuando el tren frena solo (AWS, hombre muerto, puertas). Lo sabe porque el freno interno pide más que la palanca.

- **FACT:** en la 323, si solo frena la palanca, los dos marcan lo mismo. El núcleo lo daba por hecho para todos los trenes.
- **FACT:** en la 377/2 el interno marca 0,4 · 0,6 · 0,9 con la palanca a 0,25 · 0,5 · 0,75. Con la regla de la 323, V5 creía que el
  tren frenaba solo en cada frenada: más de 1000 ciclos seguidos de falsa alarma.

La regla ya era un dato de cada tren (`tren.seguridad`), pero no podía decir esto: fallaba la abstracción, no el dato.

## Opciones consideradas

1. **Dejar en el núcleo un dato opcional, `interno_normal`:** lo que marca el interno en cada muesca. Cambio pequeño y que sirve a otros
   trenes, pero es un cambio en `nucleo/`.
2. **Sacarlo del núcleo:** corregir el valor del interno antes de que llegue. Cumple la regla al pie de la letra, pero reparte la misma
   comprobación en dos sitios.
3. **No vigilar el freno interno en la 377/2.** Sin cambios, pero V5 no sabría cuándo frena el tren por su cuenta.

## Decisión

La opción 1, aceptada por el usuario el 2026-12-20.

- El dato es opcional: sin él, la regla es la de antes, y la 323 no cambia.
- El núcleo no nombra ningún tren. Los números están en `trenes/class377_2/ajustes.json`.
- **La excepción es solo para este cambio.** La regla sigue en pie: si otro tren pide tocar `nucleo/`, se para y se decide con su propio ADR.

## Consecuencias

- **FACT:** con el dato puesto, ninguna falsa alarma en 9829 ciclos (sesión 48), y en el juego V5 detectó el freno de las puertas en
  Watford y Hemel: 0,9 con la palanca a 0,25 (sesión 49).
- **UNKNOWN:** qué marca el interno con el AWS o el hombre muerto en la 377/2.
- **Límite (INFERENCE):** si el tren frena solo y el interno marca 0,9, con la palanca ya a 0,75 no se distingue, porque es lo normal en
  esa muesca.
- El «cero cambios en `nucleo/`» de la Fase 5 se cuenta desde aquí. Lo pone a prueba el siguiente tren, la Class 143.
