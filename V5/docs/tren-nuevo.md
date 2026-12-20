# Añadir un tren

De los ficheros del juego a V5 llevando el freno. Escrita con lo aprendido en la 323 y la 377/2. Todo desde `V5/`.

Resumen: **ficha → una sesión midiendo → números → simulador → primer viaje.** V5 no toca el freno hasta que el tren tiene lo
necesario: sin `fisica.json` o sin `centro_a_punta_m` solo mira y graba, aunque se arranque para mandar.

## 1. La ficha (sin juego)

```powershell
uv run python -m nexus5.herramientas.tren "Class 143" --ver              # solo lo enseña
uv run python -m nexus5.herramientas.tren "Class 143" --id class143      # escribe trenes/class143/
uv run python -m nexus5.herramientas.frenos "Class 143"                  # la familia del freno
```

- **«V5 no conoce este tren»** con un tren que ya tiene ficha: el escenario le ha cambiado el nombre. Se apunta en `ajustes.json`, en
  `tren.otros_nombres`, como en la Class 143.
- El nombre tiene que coger **todas las cabinas** del tren: cada una es un vehículo. Si coge trenes distintos, los lista.
- **Familia.** V5 solo sabe frenar la familia `curva`: la posición de la palanca dice cuánto frena. Si `frenos` dice `por_tiempo` o
  `suppression`, parar aquí: hace falta otra familia de mando (R-03, R-07).
- **Script parcheado:** junto al script de la locomotora tiene que haber un `.rdbak` ([mantenimiento](mantenimiento.md) § 3). Si no,
  el plugin no escribe.
- `tren.json`, `campos.json` y `muescas.json` no se tocan a mano. Lo que falte o esté mal, en `ajustes.json`, con motivo y fuente.
- **Freno interno:** si el blueprint tiene `TrainBrakeControl` aparte de la palanca, se pone en `tren.seguridad` para que V5 lo grabe.
  Si sus muescas no son las de la palanca, con `interno_normal` y «SIN COMPROBAR».
- `uv run pytest tests/config` carga todos los trenes y dice qué no vale.

## 2. El escenario (sin juego)

`uv run python -m nexus5.lab.ensayo <carpeta del escenario>`: tiene que encontrar las paradas por la vía. Los ensayos, de uno en uno: dos
a la vez de una ruta nueva chocan al convertir sus ficheros. Mirar también que el nombre de la locomotora que sale sea uno de los de
`tren.json`; si no, V5 la dará por desconocida.

## 3. La sesión de medir (en el juego)

**Sola, con `Medir_Tren.bat`** ([0011](../plan/decisiones/0011-medir-un-tren-conduciendo-solo.md)): acelera, rueda y frena con cada posición. La 323, en el juego: 12 minutos y medio y 6,6 km.

1. Ensayarla sin juego: `uv run python -m nexus5.herramientas.medir_tren --simular class143`.
2. El plugin de V5 al día (`herramientas\lab_instalar.ps1 -Modo v5`) y Nexus V5 cerrado.
3. Un escenario con vía por delante. Tren parado, puertas cerradas, inversor adelante.
4. Abrir `Medir_Tren.bat`, decir los km de vía que hay y volver al juego. **El AWS y el hombre muerto son tuyos:** contesta cuando pite, sin tocar
   la palanca. No para en estaciones.
5. Para quitárselo, mover la palanca. Si se corta, abrirlo otra vez: sigue por lo que falta. Los números quedan en `medidas.md`.

**Si la palanca se mueve y el freno no entra** («el cilindro sigue sin aire»), y con tu tecla sí: el script espera un aviso que el plugin no da
(J56). Se arregla con `tren.mandos.freno.avisar: true` en `ajustes.json`, como en la Class 143.

Solo vale para la familia `curva`. Lo que puede faltar al acabar es la cuesta, si la vía no tenía ninguna.

**A mano,** si no se puede usar: se arranca V5 como siempre y se conduce. No hace falta parar en andenes. Para que salga todo:

| Qué | Cómo |
| --- | --- |
| Freno | Una frenada de la velocidad más alta a 0 **con cada muesca**, sin moverla. En llano, si se puede |
| Rodar | Medio minuto en neutro, deprisa, y otro medio, despacio |
| Cuesta | Pasar por alguna de más de un 1 %, en neutro o frenando con una muesca ya medida en llano |
| Centro a punta | Nada: sale solo si la pendiente cambia por el camino |

Los primeros 4 s de cada posición no cuentan (el freno está entrando), así que las frenadas cortas no sirven.

## 4. Los números

```powershell
uv run python -m nexus5.herramientas.medir datos\sesiones\<sesión> [otra…]
```

(`Medir_Tren.bat` ya lo hace al acabar.) Da todo lo anterior, lo que acelera cada posición de tracción, y lista las muescas sin medir. Admite varias sesiones del mismo tren y la misma formación. **No escribe nada:**
con eso se rellenan `fisica.json` y `ajustes.json`, copiando la forma de los de la 377/2.

- **`bandas_ms`:** si una muesca frena igual a cualquier velocidad, basta una (la 323). Si no, una en cada sitio donde cambia (la 377/2).
- **`respuesta`:** las dos cifras de «Respuesta».
- Lo que no se haya medido se apunta como SUPUESTO en `_doc`. Por encima de la velocidad medida, suponer siempre **menos** freno.
- `formaciones.json`, con el largo con el que se midió: lo usa la batería.

Comprobada con lo que ya se sabía (2026-12-20):

| | Con `medir` | En el paquete |
| --- | --- | --- |
| 323: −0,25 · −0,50 | 0,374–0,377 · 0,744–0,753 m/s² | 0,375 · 0,750 |
| 323: respuesta | 0,626 y 0,335 m/s³ | 0,626 y 0,335 |
| 377/2: −0,50 a 7,7 y 2,1 m/s | 0,729 y 0,559 m/s² | 0,726 y 0,555 |
| 377/2: rodar (c0, c2) | 0,0232 y 0,000080 | 0,023 y 0,000082 |
| Centro a punta, 323 y 377/2 | 13,0 y 10,5 m | 12 y 10 (de 0,5 a 1 m más: J55) |

## 5. El simulador (sin juego)

```powershell
uv run python -m nexus5.simulador.bateria class377_2 --fallos
```

Andenes, carteles, rojos y cuestas con ese tren. Tiene que decir «cumple». «Episodios de V4: no tiene» es normal en un tren nuevo.

## 6. El primer viaje con V5 al freno

- **Pedir el visto bueno del usuario** antes de poner `fisica.json` y `centro_a_punta_m`: en cuanto están, V5 manda.
- Sin pasar de la velocidad medida. Mirar la primera parada a ojo: los metros del informe los calcula V5 con `centro_a_punta_m`.
- Después, `nexus5.herramientas.informe` y `nexus5.herramientas.salida <id>`, que cuenta las sesiones que cumplen la A.3.

## Qué no se toca

`src/nexus5/nucleo/`. Si un tren lo pide, se para y se decide con su ADR ([0009](../plan/decisiones/0009-freno-interno-por-muesca.md)).
