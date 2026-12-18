# 0007 — Cierre de la Fase 1: qué hace V5 con la seguridad del tren y con el jugador

- **Estado:** Aceptada
- **Fecha:** 2026-12-12
- **Pregunta de origen:** PLAN_DE_TRABAJO § Fase 1 (criterio de salida); [arquitectura](../../docs/arquitectura.md) A1–A5
- **Investigaciones relacionadas:** R-06, R-07, R-08

## Contexto

Con `estructura.md` y `contrato-plugin.md` aprobados, faltaba decidir cuándo manda V5 y cuándo no. Las capturas de la
323 muestran que se distingue cuándo frena el propio tren (R-08). En el Acela no se ha visto.

## Decisión

Aceptadas por el usuario el 2026-12-12, todas con la recomendación:

- **A1.** Si el jugador mueve la palanca mientras V5 frena, V5 le cede **esa** frenada y vuelve al acabarla.
  - *Enmienda 2026-12-18 (sesión 45, pedida por el usuario):* ante un **rojo**, si el jugador la tomó en marcha, no frena lo que
    hace falta y se acaba el sitio para parar con la frenada normal (B2), V5 pita y vuelve a frenar. Una sola vez por rojo: si
    se la quita otra vez, es suya. Al salir de parado no se aplica.
- **A2.** Para salir de una estación, el freno lo suelta el jugador.
- **A3.** V5 para 20 m antes de una señal en rojo.
- **A4.** V5 no pulsa el AWS ni el hombre muerto en la v1: avisa. Si el tren frena por su cuenta, V5 no manda nada.
- **A5.** En la 323, V5 planifica con B2. B3 queda para cuando ya no se llega de otra forma.
  - *Enmienda 2026-12-14 ([0008](0008-freno-segun-el-horario.md)):* yendo muy tarde (desde la sesión 42, 10 s), también planifica con B3.

## Consecuencias

- **La Fase 1 queda cerrada:** los tres documentos están aprobados, y el Acela y el AWS entran, sobre el papel, sin
  tocar `nucleo/`. Empieza la Fase 2.
- Frenar ante rojos tiene poco margen: 0,42 m/s² medidos frente a un umbral de 0,45. Alguna vez V5 puede frenar antes
  de que la señal se abra. Se revisa con los logs de la Fase 4.
- Antes de que V5 mande en el Acela (Fase 5) hay que ver cómo se nota allí una penalización.
