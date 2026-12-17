# R-09 — Cómo sabe V5 qué escenario está cargado

- **Estado:** hecha y probada en el juego (sesión 30); abierta por lo de «Falta»
- **Relacionadas:** R-01, [0004](../decisiones/0004-distancia-a-la-parada.md), `docs/estructura.md` § 5

## Qué hace falta

La distancia por la vía necesita la ruta (`Tracks.bin`) y las paradas del servicio (`Scenario.bin`). En el
laboratorio se le da a mano la carpeta del escenario. V5 tiene que encontrarla sola.

## La huella: hora de inicio y número de vehículo (2026-12-12, sin juego)

El plugin ya manda `hora` (hora del juego), `esc_t` (segundos desde que empezó el escenario) y `rv` (número
del vehículo con la llave). `hora − esc_t` es la hora de inicio, y `Scenario.bin` trae esa hora y los
números de los vehículos del jugador (`InitialRV`).

Comprobado con las capturas y los 512 escenarios de `scenarios.db`:

- FACT: las 4 capturas de escenario que traen los tres datos dan **un solo candidato, y es el correcto**
  (323: 08:13 y 07:10; Acela: 08:58 y 19:16). La hora sale con menos de 1 s de error, por arriba o por
  abajo: hay que comparar con margen.
- FACT: las capturas de la P42DC en conducción rápida no dan ningún candidato, como debe ser.
- FACT: 345 escenarios tienen una huella única; 84 la comparten con otro; 83 no tienen números de
  vehículo en la base de datos.
- FACT: de los 84, en 52 los que empatan son de la misma ruta y tienen las mismas paradas (copias). Da
  igual cuál se elija. Quedan 32 con un empate de verdad.

**Propuesta:** huella con margen de 2 s. Si empatan y sus paradas son distintas, desempatar con la posición
inicial o con la vía en la que está el tren. Si aun así no hay uno solo, V5 lo dice y deja elegir al usuario.

## Hecho: sin índice (2026-12-13, sin juego)

`nexus5.adaptadores.juego.reconocer`, comprobado con las capturas que traen los datos: acierta en las 6 de escenario (4 de la 323, 2 del Acela) y no se inventa nada en las 7 partidas de conducción rápida.

- FACT: la hora de inicio también está en `ScenarioProperties.xml`, que es texto. Leer los 512 cuesta 0,18 s y deja
  1,9 candidatos de media (82 en el peor caso, a las 12:00). Solo esos se convierten con `serz`.
- Si empatan, primero mira si son copias (misma ruta y mismas paradas); después, dónde está el tren. Si no hay uno
  solo, V5 lo dice y sigue sin andenes; el usuario puede decirle cuál es con `--escenario`.
- 69 escenarios están empaquetados (`.ap`), sin `Scenario.bin` suelto: V5 lo avisa, pero no los lee.
- FACT: corrigió un error de la sesión 28. La captura `20261212T114527` es del 2P11, no del 2R73.

- FACT: en el juego acertó a los 2 s, también al cambiar de cabina (sesión 30, un solo servicio de Cross City).

## Falta

1. Por qué 83 no tienen números de vehículo: ¿no los trae el escenario o no los leyó V3?
2. Leer los escenarios empaquetados en `.ap`.
3. Si `hora − esc_t` aguanta al reanudar una partida guardada, y al pasar de medianoche.
4. De qué ruta es una conducción rápida. Sin paradas no se necesita para parar, pero sí para el signo de la
   pendiente (J33), aunque la altura `ny` también lo da.

## Salida

El índice de escenarios en `datos/escenarios/` y la regla de reconocimiento en `docs/arquitectura.md`.
