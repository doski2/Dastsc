# R-04 — Signo del gradiente sin botón

- **Estado:** abierta (2026-12-11)
- **Relacionadas:** LO_QUE_SABEMOS J12, P7

## Qué se sabe

- FACT: V4 acabó con un botón + / − porque el signo de `Gradient` cambia según el tren y la cabina
  (y la tabla por cabina UK del perfil no bastaba).
- FACT: el plugin da `Gradient`, `Acceleration` (con signo invertido según la guía), `GetSpeed`,
  `ActiveCab` y `Reverser`.

## Idea

Con tracción y freno a 0, la aceleración medida (derivada de la velocidad, no la de `GetAcceleration`)
es ≈ −g·pendiente − resistencia. Si la aceleración y `Gradient` tienen el mismo signo durante
varios segundos, el signo está invertido. Basta un tramo con pendiente apreciable (> 5 ‰).

## Qué hay que medir

1. Con la 323 en Cross City: un tramo en deriva en subida y otro en bajada (> 5 ‰ según `Gradient`),
   en las dos cabinas.
2. Lo mismo con el Acela y el ICE T.
3. ¿Depende del tren, de la cabina, del sentido de la vía o del `Reverser`?

## Primer dato con juego (2026-12-12, 323, cabina delantera)

En la captura `20261212T004803.jsonl` (Four Oaks → Sutton Coldfield), con `ThrottleAndBrake` y
`Regulator` a 0 y v > 2 m/s: **758 de 814 muestras** tienen la aceleración con el **mismo signo**
que `Gradient` (56 con el contrario). En la 323 con esta cabina, `Gradient` positivo es **bajada**:
el signo está invertido respecto a «positivo = subida». Falta: mirar las 56 contrarias (¿freno
dinámico, transiciones?), repetir con la otra cabina y con otro tren.

## La altura da el signo sin esperar a una deriva (2026-12-12, 323)

- FACT: el plugin ya manda `ny`, la altura del tren. En 24 tramos de pendiente constante (150–2311 m,
  capturas `20261212T014335` y `20261212T114527`, una en cada sentido de la línea), `−100·Δny/Δs`
  coincide con `grad` con un error de 0,02 como mucho, con signo incluido.
- FACT: por tanto `GetGradient` viene en **%**, no en ‰ (el Lua de V4 lo multiplica por 10), y en la
  323 con la cabina delantera **positivo es bajada en los dos sentidos** de la línea.
- FACT: en deriva cuadra en pendientes fuertes: a −1,48 % frena 0,157 m/s² (la gravedad explica
  0,145). Con menos de 0,5 % la resistencia tapa la pendiente y el método de la aceleración se
  equivoca (de ahí las muestras contrarias de `resumen`).
- **Método propuesto:** comparar `grad` con `−Δny/Δs` al moverse el tren. Vale con tracción o con
  freno, y no hay que calibrar nada. Falta: otro tren y la otra cabina.

## Salida

Regla en el mundo (`nucleo/mundo`) que decide el signo sola, con su calidad («aún no sé»), y el
signo de cada tren en `campos.json` si resulta fijo.
