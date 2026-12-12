# R-05 — Cuánto vale V4 como oráculo

- **Estado:** cerrada (2026-12-12)
- **Pregunta:** PREGUNTAS § A.1, A.3, C.3
- **Relacionada en TSW6:** R-02 (allí el replay de V2 no era lo que hizo en el juego)

## Qué se sabe

- FACT: solo quedan 5 logs en `logs/nexus-v4/` (rotación); 4 son de pruebas de segundos y uno de
  14 min del 2026-12-11 (Washington–Baltimore, AUTO, perfil `f7_expert`).
- FACT: ese log empieza con un tick de datos de prueba (Class 323, «Ashford», 67 mph), duplica
  `session_start`/`session_end` y no tiene distancia a la parada tras Baltimore.
- FACT: `brake_events.json`: 391 frenadas; ~105 son de tests o de «DETECTING...». Las demás traen
  muesca, velocidad inicial y final, deceleración media y máxima, duración, distancia, gradiente,
  masa y longitud.
- FACT: golden tests de `planBrake` (V4 contra V3) y 213 + 184 tests.

## Primer análisis de `brake_events.json` (2026-12-11, sin juego)

FACT (lectura del fichero, sin cambiarlo):

- **285 frenadas válidas** y 106 descartables (`loco` vacío, `DETECTING...`, `test_*` o perfil
  `unknown`). Todas son del **6 al 17 de agosto de 2026**: desde entonces no se ha guardado ninguna.
- Por tren: 323 (125), Acela (46), 350 (40), 377 (38), 390 (19), ICE T (17).
- **Class 323**, deceleración media por muesca (todas las bandas): B1 ≈ 0,43–0,47, B2 ≈ 0,73,
  B3 ≈ 0,77–1,07 m/s². Coherente y creciente.
- **323 simple (132 t) frente a doble (264 t)**: B1 0,43 / 0,49; B2 0,73 / 0,71 m/s². La masa casi
  no cambia la deceleración de la 323. INFERENCE: en el 350 doble (P10) la causa probable no es la
  masa en el plan; mirar otras (stats mezcladas, longitud para la parada, muesca distinta).
- La «deceleración máxima» de cada frenada es ruidosa: media de 1,1 (B1) a 2,7 m/s² (B3), muy por
  encima de la media. V4 planifica con 35 % del máximo: INFERENCE, eso sobreestima la frenada y
  puede hacer frenar tarde. Para V5, usar la deceleración estable (sin el llenado) y no el pico.
- **Datos raros que hay que entender antes de usarlos**:
  - Acela: a más de 30 m/s, 80 % frena **menos** que 40 % (0,47 frente a 0,66 m/s²).
  - ICE T: S6 frena **menos** que S3 (0,20–0,36 frente a 0,58).
  - Posibles causas: el nombre de muesca guardado no es el aplicado, mezcla con dinámico, o eventos
    cortados. Se mira en la Fase L (R-07) antes de confiar en ellos.

## Qué hay que hacer

1. Si se acepta C.3: dejar de perder logs ya, y jugar con V4 alguna sesión «normal» con la 323 en
   Cross City antes de la Fase 2 (serán la línea base).
2. Herramienta `frenadas_v4`: limpiar y separar por tren, muesca y banda de velocidad; con eso, un
   primer `fisica.json` de la 323 (R-07).
3. Decidir con qué se juzga a V5 si hay pocos logs: línea base de V4 en las sesiones que haya + los
   escenarios de los golden tests como episodios sintéticos.

## Resultado (2026-12-12)

`nexus5.herramientas.linea_base class323` lee lo que hay y escribe
[linea_base_v4.json](../../trenes/class323/linea_base_v4.json) y
[episodios_v4.json](../../trenes/class323/tests/episodios_v4.json).

**Lo que hay de la 323 (FACT):** 125 tramos del 6 al 13 de agosto; la distancia, la velocidad y el tiempo
cuadran en todos. Juntando los seguidos salen 108 frenadas enteras:

| | Frenadas | Deceleración mediana | 95 % por debajo de | Máxima en un tramo | Emergencias |
| --- | --- | --- | --- | --- | --- |
| Hasta parar | 55 | 0,71 m/s² | 0,94 | 1,03 | 1 |
| Reducciones | 53 | 0,42 m/s² | 0,80 | 1,03 | 0 |

Unas cuantas «reducciones» acaban a unos 2 m/s: son casi paradas que V4 dio por terminadas antes.

**Lo que no hay y no se puede reconstruir (FACT):** dónde paró respecto al andén, si pasó carteles con
exceso y cuántas órdenes mandó. No queda ningún registro de sesión con la 323. V4 tampoco apuntó quién
frenaba: son frenadas con V4 abierto, no siempre suyas.

**El único registro de sesión** (ACS-64, AUTO, 12 min, con el perfil del F7, que no es el suyo):
- FACT: 303 órdenes para 16 cambios de posición, y 9 de ellos a menos de 2 s del anterior. Es P5, medido.
- FACT: exceso máximo de 0,9 mph; nada por encima de +1 mph. El registro no dice qué frenadas fueron de V4
  y cuáles del usuario.

**Los datos de frenada, con cuidado (FACT, código de V4):**
- `notch` es la muesca que más tiempo estuvo puesta, no la única. Eso explica B1 con 0,6 m/s² y, quizá,
  las rarezas del Acela y del ICE T (INFERENCE). No valen para sacar la física: esa es la de R-07.
- `avg_decel` y `max_decel` llevan ruido; aquí se calcula con la velocidad y el tiempo.

**Con qué se juzga a V5:**
1. Precisión de parada, carteles y mandos: las cifras de A.3, sin comparar con V4.
2. Suavidad: igual o mejor que la tabla. Los ≤ 1,0 m/s² de A.3 son prácticamente lo que ya hacía V4.
3. Los 108 episodios, en el simulador: hacer la misma reducción en los mismos metros sin frenar más.

## Salida

Línea base de V4 (métricas de A.3) y lista de episodios disponibles; si no llega, el criterio de
A.3 se queda con cifras absolutas (±2 m, 0 carteles) sin comparar.
