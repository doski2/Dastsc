# R-04 — Signo del gradiente sin botón

- **Estado:** resuelta (J33, [0006](../decisiones/0006-cierre-de-la-fase-l.md)); falta comprobarlo desde la otra cabina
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
  323 con la cabina delantera positivo fue bajada en las dos capturas. La razón está en la sección
  siguiente.
- FACT: en deriva cuadra en pendientes fuertes: a −1,48 % frena 0,157 m/s² (la gravedad explica
  0,145). Con menos de 0,5 % la resistencia tapa la pendiente y el método de la aceleración se
  equivoca (de ahí las muestras contrarias de `resumen`).
- **Método propuesto:** comparar `grad` con `−Δny/Δs` al moverse el tren. Vale con tracción o con
  freno, y no hay que calibrar nada. Falta: otro tren y la otra cabina.

## De qué depende el signo: del sentido de cada tramo de vía (2026-12-12, Acela)

Captura `20261212T121413.jsonl`. El signo **cambia a mitad de ruta**, sin tocar nada en la cabina: en
28 tramos de más de 300 m el valor coincide siempre con la altura, pero en 2 (973 y 477 m) con el
signo contrario.

Cruzado con la red de `Tracks.bin` (`PosicionEnVia.sentido`), por ciclos con pendiente ≥ 0,2 %:

| Sentido del tren respecto al tramo | Positivo = bajada | Positivo = subida |
|---|---|---|
| Al revés del tramo (−1), Acela | 7659 | 3 |
| A favor del tramo (+1), Acela | 8 | 558 |
| Al revés (−1), 323 | 7776 | 40 |
| A favor (+1), 323 | 7 | 22 |

- FACT: `GetGradient` da la pendiente del tramo en el sentido en que está dibujado: positivo = el
  tramo sube. Con `sentido` +1 es subida para el tren; con −1, bajada. Los pocos casos contrarios
  son un 1 % y no se han mirado uno a uno.
- Responde a la pregunta 3: **no depende del tren ni de la cabina**. Por eso el botón + / − de V4 no
  puede acertar en todo el viaje.
- **Regla para V5:** pendiente del tren (+ = subida) = `grad × sentido`. La altura `ny` la comprueba.
- **Añadido (J43):** el tramo que cuenta es el de la **punta**, no el del centro del primer coche. Con eso, en
  dos capturas de la 323, 474 de 474 puntos con el signo bien (antes fallaban 7). Lo hace `nexus5.situador`.

## Salida

Regla en el mundo (`nucleo/mundo`) que decide el signo sola, con su calidad («aún no sé»), y el
signo de cada tren en `campos.json` si resulta fijo.
