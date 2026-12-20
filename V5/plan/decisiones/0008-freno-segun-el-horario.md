# 0008 — Cuánto freno usa V5, según cómo se va de horario

- **Estado:** Aceptada
- **Fecha:** 2026-12-14; umbrales cambiados el 2026-12-17 (sesión 42); dos casos precisados el 2026-12-20 (sesión 52)
- **Pregunta de origen:** sesión 40: «solo frena con 1 y con la muesca 2»; [ideas](../ideas/README.md), «Conducción por horario»
- **Investigaciones relacionadas:** R-01 (escenario), R-07 (frenos de la 323)
- **Enmienda:** la [0007](0007-seguridad-y-cesion.md), A5, solo cuando se va muy tarde

## Contexto

V5 empieza a frenar cuando hacen falta 0,45 m/s² (`frenado.decel_inicio_ms2`). En la 323, B1 da 0,38 más lo que frena el rodar,
así que casi todas las frenadas van con B1 (sesión 40). Es cómodo, pero lento: frena antes y durante más rato.

El usuario no quiere un umbral fijo más alto: **cuánto freno usar depende de cómo se va de horario.**

- **FACT:** cada parada del escenario trae `DueTime`, en segundos desde el inicio del escenario, y el servicio trae su hora de
  inicio (`StartTime`). V5 ya los leía (`Parada.hora_s`, `Servicio.inicio_s`).
- **FACT:** el plugin manda la hora del juego en cada ciclo (`hora`, campo `hora_s`).
- **INFERENCE:** `DueTime` es la hora de llegada. En la sesión `20261214T003220_class323`, el tren paró en Alvechurch a los
  444,7 s y su `DueTime` es 440. Se confirma en el juego mirando el HUD.
- **FACT (simulador, 2P11 por la vía real):** subir el umbral a 0,60 sigue parando bien (−1,4 a +0,3 m); a 0,65 se pasa 4 m en
  una bajada, porque queda demasiado cerca de B2 y apura. Con B3 como freno normal y el umbral en 0,85 para a −0,05/+0,35 m.
- **Lo que se gana es poco:** frenar con B2 en vez de B1 ahorra unos 8 s por parada a 40 mph, y con B3 unos 11 s. En el
  2P11 simulado: 69,4 min a tiempo, 67,0 tarde y 64,3 muy tarde. Casi todo el tiempo se recupera acelerando, y eso lo hace el jugador.
- **UNKNOWN:** lo que frena la palanca entre B2 y B3 (−0,55 a −0,70). Se supone proporcional, como entre B1 y B2 (J48).

## Opciones consideradas

1. **Un umbral fijo más alto** (0,60). Simple, pero frena fuerte también cuando se va con tiempo de sobra. El usuario no lo quiere.
2. **Tres niveles según el retraso a la parada siguiente.** El nivel solo cambia cuándo empieza a frenar V5 y si vale B3; la
   regla del árbitro es la misma.
3. **Llegar justo a la hora** (frenar para no llegar antes). Necesita la tracción, que aún no lleva V5 (Fase 7+).

## Decisión

La opción 2. El usuario aceptó escribirla e implementarla el 2026-12-14.

- **Retraso** = hora del juego + lo que falta para llegar − hora del horario. Lo que falta se cuenta yendo al límite (o más
  rápido, si ya se va) y frenando con la frenada de siempre: es la llegada más temprana razonable, así que en la duda se va
  «a tiempo». Por debajo de 1 m/s, o sin horario, sin reloj o sin distancia, no se cambia de nivel. El límite es el de cada
  tramo hasta la parada, con los carteles de vía del plugin, y el del último cartel que pasó la punta mientras la vía aún da
  el viejo (sesión 41: con solo el límite de ahora, al arrancar salía hasta «3225 s tarde»).
- **Niveles** (`frenado.horario` en `config/usuario.toml`):

  | Nivel | Cuándo | Empieza a frenar con | Planifica con |
  | --- | --- | --- | --- |
  | a tiempo | se llega a la hora o antes | 0,45 m/s² (`decel_inicio_ms2`) | B2 como máximo (0007, A5) |
  | tarde | desde 0 s (antes, 30) | 0,60 m/s² | B2 como máximo |
  | muy tarde | desde 10 s (antes, 120) | 0,85 m/s² | **B3** (se enmienda A5) |

- **Se busca siempre llegar a la hora** (usuario, 2026-12-17): los retrasos se acumulan de parada en parada. Con 30 s de margen,
  en el 2P11 de la sesión 41 Bournville, Selly Oak, Sutton, Four Oaks y Butlers Lane (12–29 s tarde) frenaron «a tiempo». B3
  entra a los 10 s porque B2 solo recupera 5–7 s por frenada.
- **FACT (simulador, 2P11 por la vía real, 42):** saliendo 6 min tarde a 60 mph, o 2 min a 40, en Five Ways se llega 42 s antes
  que con 30/120 (47 → 4 s y 98 → 56 s tarde), y para igual (−1,7 a +0,3 m).
- **Para bajar de nivel** hay que recuperar 5 s más (histéresis; antes, 15).
- **Mientras V5 frena, el nivel no cambia:** la frenada acaba como empezó.
- **Tampoco baja si ya se pasó el sitio de frenar más suave** (sesión 52): esperar a B3 reduce el retraso calculado, y bajar entonces a
  B2 dejó el tren 4,9 m pasado de su punto en Selly Oak.
- **Más allá del último cartel que se ve** (el plugin da 8), se cuenta con el límite más alto a la vista (sesión 52).
- **Se puede apagar** con `frenado.horario.activo = false`.
- Muy tarde se pasa de 1,0 m/s² (A.3): B3 frena 1,03–1,13. Se acepta solo en ese nivel, porque lo pide el usuario; desde la sesión 42 será más frecuente.

## Consecuencias

- `nucleo/horario.py` (función pura) da el nivel; `nucleo/paso.py` cambia con él el perfil del árbitro antes de decidir. La
  parada lleva su hora (`Parada.hora_s`, en hora del juego) desde el situador.
- El log de conducción apunta `horario` y `retraso_s` cada segundo y el evento `horario` al cambiar de nivel; el evento
  `parado` dice cuánto se llegó tarde. El informe pone el retraso de cada parada en la tabla.
- El simulador puede dar la hora del juego (`Escenario.hora_inicio_s`); `lab.conducir` la toma del servicio.
- **Falta en el juego:** confirmar que `DueTime` es la llegada, ver una frenada con B2 y otra con B3 de verdad, y medir lo que
  frena la palanca entre B2 y B3.
  - *Nota 2026-12-17 (sesión 42):* B3 ya se vio en el juego (Selly Oak, Bournville y Northfield, 0,98–1,01 m/s²) y −0,55
    frenó 0,83 m/s², lo de `fisica.json`. Siguen pendientes `DueTime` en el HUD y si al usuario le resulta cómodo B3.
- El panel lo enseña en la cabecera (nivel, retraso y si vale B3).
- **Pendiente:** si algún día V5 lleva la tracción, esta decisión se revisa: con tracción se puede llegar justo a la hora.
