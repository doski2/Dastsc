# R-08 — Sistemas de seguridad en la v1

- **Estado:** decidida para la v1 en [0007](../decisiones/0007-seguridad-y-cesion.md); falta verla en el juego (emergencia, frenada del propio tren)
- **Relacionadas:** V4 regla R3 (sin mandos si hay `SAFETY`), TSW6 0012 (ATC) y 0011 (el jugador
  toma la palanca)

## Qué se sabe

- FACT: el plugin lee AWS, AWSReset, DSD/vigilancia, DRA, puertas y arena (METRICAS § 3.8).
- FACT: en la sesión del 2026-12-11, a 120 mph, el agente mostró «AWS — intervención requerida» y
  poco después mandó B2; la sesión acabó un minuto más tarde.
- UNKNOWN: si el freno del AWS/TPWS se distingue del freno de servicio en la telemetría.

## Qué hay que decidir y medir

1. ¿V5 pulsa el AWS o el hombre muerto? (Recomendación: **no** en la v1; avisa en el panel y, si el
   sistema frena, cede y lo anota, como TSW6 0011/0012.)
2. Cómo se detecta que un sistema está frenando (presión sin orden nuestra, mando de emergencia).
3. Qué hay en Washington–Baltimore (ACSES/ATC) y en los trenes alemanes (PZB/LZB): solo inventario.

## Resultados con las capturas (2026-12-12, sin juego)

**En la 323 se distingue cuándo frena el tren por su cuenta.** Su palanca es `ThrottleAndBrake` y el freno interno,
`TrainBrakeControl`. Cuando frena el maquinista, el interno copia a la palanca; cuando frena el tren, el interno
se pone a 1 aunque la palanca pida menos.

| Captura | `simt` | Velocidad | Qué pasaba |
|---|---|---|---|
| `20261212T004803` | 387,5 | 6,9 → 0 m/s | AWS sin atender durante 3,7 s |
| `20261212T004803` | 468,0 | 24,1 → 18,9 m/s | `DVDAlarm` (hombre muerto) y AWS a la vez |
| `20261212T004803` | 474,2 | 17,5 → 16,8 m/s | Sigue la anterior |
| las tres de la 323 | — | parado | Casi siempre con puertas abiertas: el tren se retiene solo |

- FACT: en marcha, en 33 310 ciclos, el interno solo pasa de la palanca durante más de 2 ciclos en esos tres
  tramos. Hay 5 falsos de 1 o 2 ciclos, todos con la palanca a medio camino entre −0,75 y −1. Pidiendo 3 ciclos
  seguidos (0,3 s) desaparecen.
- FACT: `AWSWarnCount` pasa a 1 con el aviso y vuelve a 0 al atenderlo. En 26 de 29 avisos
  duró entre 1,0 y 2,0 s; los otros tres (3,3, 3,6 y 7,0 s) son de la primera captura. El tren frenó a los 3,7 s.
- FACT: en el Acela, `ATCCutIn` y `ACSESCutIn` están a 0 en las dos capturas: los sistemas van desconectados. Hay
  `TimeToPenalty`, `SpeedReductionAlert` y `SignalSpeedLimit`, sin ver en acción.
- UNKNOWN: si en el Acela el mando interno delata también una penalización.

**Cómo avisa y cómo suelta** (captura `20261212T004803`, 2026-12-13):

- FACT: `DVDAlarm` pasa a 1 cuando el hombre muerto pide respuesta. Sin contestar, el tren frenó a los 5 s. En marcha, avisa cada
  200 a 300 s.
- FACT: las tres veces, el tren no soltó su freno hasta que la palanca estuvo a 0. Con el AWS, además, hubo que atenderlo.
- Por eso, si frena el tren mientras frenaba V5, la palanca se queda donde la dejó V5 y la pone a 0 el jugador (0007, A4).

**Señales en rojo que luego se abren.** ¿Frenaría V5 sin necesidad? Con la deceleración necesaria para parar
20 m antes de cada rojo visible, en las cinco capturas:

- FACT: el máximo fue 0,42 m/s² (323, rojo a 748 m a 24,7 m/s, abierto después). Con un umbral de 0,45 no habría
  frenado ante ninguno. El margen es pequeño, y el usuario iba frenando por su cuenta con los amarillos.
- FACT: una señal puede salir en rojo a 0 m durante un solo ciclo, al pasarla. Hay que pedir varios seguidos.

## Salida

ADR de seguridad de la v1 y la lista de sistemas por región para la Fase 7+.
