# Arquitectura de V5

- **Estado:** **aprobado** por el usuario (2026-12-12), con A1–A5 como se recomendaban. Fase 1, tercer y último
  documento.
- **Fecha:** 2026-12-12
- **Sale de:** [estructura.md](estructura.md), [contrato-plugin.md](contrato-plugin.md),
  [0003](../plan/decisiones/0003-cierre-de-la-fase-0.md) (qué es «sólido», A.3),
  [0004](../plan/decisiones/0004-distancia-a-la-parada.md), R-06, R-07 y R-08. El diseño parte de la arquitectura de
  TSW6 V3 con lo que allí se corrigió tras el simulador y el juego (sus ADR 0010, 0011 y 0012).

Cómo está hecho V5 por dentro: qué pasa en una vuelta del bucle, los tipos, cómo se decide y cómo entra un tren
nuevo. Las dudas que salieron y sus respuestas están en [§ 11](#11-dudas-contestadas) (A1–A5).

---

## 1. Idea general

```text
         ┌───────────────────────── núcleo puro (sin I/O) ─────────────────────────┐
 ciclo ─►│ normalizar ► situar ► mundo ► políticas ► árbitro ► cesión ► mando ► envío │─► orden
         │                                              ▲                  │         │
         │                                              └── capacidad ─────┘         │─► traza
         └──────────────────────────────────────────────────────────────────────────┘
```

- **El núcleo es una función pura:** `paso(memoria, lectura, piezas) → (memoria', orden, traza)`. No lee ficheros,
  no mira el reloj y no guarda nada global. Por eso se puede repetir con una captura y probar con un simulador.
- **El árbitro pide deceleración, nunca posiciones de la palanca.** Es lo que permite que la 323 y el Acela
  compartan núcleo.
- **Todo lo que cambia entre trenes y rutas son datos** o una familia de mando.

## 2. Una vuelta del bucle

Con cada ciclo nuevo del plugin, 10 por segundo:

| # | Etapa | Qué hace | Dónde |
| --- | --- | --- | --- |
| 1 | Leer | Texto del ciclo → `Lectura` | `adaptadores/juego/` |
| 2 | Normalizar | Nombres genéricos y SI → `Medidas` | `nucleo/` con `campos.json` |
| 3 | Situar | Posición en la vía, sentido y distancia a la parada → `Situacion` | `situador.py`, con `via/` |
| 4 | Mundo | Junta todo, filtra y marca la calidad → `EstadoMundo` | `nucleo/` |
| 5 | Políticas | Cada una propone objetivos y avisos | `politicas/` |
| 6 | Árbitro | Elige el objetivo más exigente → `Decision` | `nucleo/` |
| 7 | Cesión | ¿Frena el tren solo, o manda el jugador? | `nucleo/` |
| 8 | Mando | Deceleración → posición de la palanca | `mando/<familia>/` |
| 9 | Envío | Orden nueva solo si cambia algo; confirma con el eco | `nucleo/` |
| 10 | Escribir y trazar | `orden.txt`, los dos logs y el panel | `adaptadores/` |

De la 2 a la 9 es núcleo puro. `via/` y `mando/` no los importa `nucleo/`: los recibe de `montaje.py`.

## 3. De los datos al mundo

### 3.1 Normalizar

- Es **la única etapa que sabe de unidades del juego.** Después todo va en m, m/s, m/s², s, kg y Pa.
- «Sin límite» (3,4·10³⁸) y los `nil` pasan a `None`. Nunca a 0.
- Las capturas del laboratorio (`lab-1`) tienen su propio lector y dan las mismas `Medidas`: así, las horas ya
  grabadas sirven para probar el núcleo.

### 3.2 Situar

- Hace lo de la 0004: tesela, posición en la vía y distancia por la vía hasta el andén de la parada siguiente.
- Guarda su estado en la memoria del núcleo, no en el objeto: `via.tesela.buscar_tesela` y
  `via.itinerario.seguir` reciben el estado del ciclo anterior y devuelven el nuevo.
- Da la distancia con su **calidad**: `buena`, `dudosa` o `ninguna`, con las cinco condiciones de la 0004. Solo con
  `buena` hay objetivo de andén.
- La distancia va de la **punta** del tren al final del andén: el juego da el centro del primer coche (J30).
- **En un desvío** las dos ramas casi se tocan. Se sigue la que cuadra con el odómetro, no la más cercana, que cambia
  de un ciclo a otro. Si el tren va de verdad por la que no llega al andén, la calidad pasa a `ninguna`.
- **Unos ciclos sueltos lejos de la vía** (hasta 30) no sueltan una frenada: la distancia sigue con el odómetro.
- **Si empieza dentro de un andén,** de ahí se sale: no para en él.
- **La pendiente de cada coche** es la que leyó la punta al pasar por donde está ahora ese coche (J43).

### 3.3 Mundo

| Dato | De dónde |
| --- | --- |
| Velocidad, deceleración filtrada | `v` y cómo cambia. `acel` no se usa: su signo depende de la cabina (J46) |
| Pendiente del tren (+ = subida) | `grad` × sentido de la vía (J33), coche a coche: solo cuentan los que pasan del 0,75 % (J42) |
| Límite vigente | El menor de vía y señal. Ya cuenta la cola (J38) |
| Carteles y señales por delante | La lista del ciclo, en metros desde la punta |
| Parada siguiente | `Situacion`, y `en_paradas` como comprobación del juego |
| Freno | Palanca, mando interno, tubería y cilindro |
| Seguridad | Sistemas del tren que están frenando (§ 6) |

**Pausa y huecos.** En pausa no llegan ciclos, así que el núcleo ni se entera. Si entre dos ciclos `simt` salta
más de 0,5 s, los filtros empiezan de nuevo.

**Falta un dato** → la política que lo necesita no propone nada, y la traza dice cuál falta. Sin velocidad no se
decide nada.

## 4. Políticas: qué objetivos hay

Cada política mira el mundo y propone cero o más objetivos. No saben que existen las demás.

| Política | Objetivo | Detalles |
| --- | --- | --- |
| `cartel` | Llegar a cada cartel más lento a su límite | Uno por cartel visible. La cadena 90→75→25 sale sola, y los repetidos no molestan |
| `limite` | No pasar del límite vigente, tampoco cuesta abajo | A +0,5 mph frena y vuelve **al** límite. Cuesta abajo, hasta 3 mph por debajo: si no, la palanca no pararía |
| `senal` | Parar 20 m antes de un rojo | Rojo = básico 2, en 3 ciclos seguidos (R-08); el «pro» 3 solo si falta el básico (R-06). Si el rojo está al final del andén, el margen se encoge, hasta 5 m, para poder parar en él. Los amarillos solo se enseñan |
| `anden` | Parar con la punta en el punto de la 0004 | Solo paradas del servicio que no son de paso |
| `avisos` | Ninguno | AWS, hombre muerto y demás: texto para el panel (§ 6) |

- **Andén donde el tren no cabe:** no hay objetivo. V5 avisa y la parada es del jugador (0006).
- **Parada hecha:** el tren ha estado parado en la zona y las puertas se han abierto y cerrado; si el tren no da
  las puertas, 20 s parado. Entonces se pasa a la siguiente.
- Las políticas no leen ficheros ni mueven mandos. Una política nueva no cambia el núcleo.

## 5. Árbitro: cuánto hay que frenar

Para cada objetivo, la deceleración que hace falta:

```text
a_nec = (v'² − v_obj²) / (2 · (d − margen − recorrido))        0 si ya va por debajo
```

`v'` y `recorrido` descuentan el **retardo** del freno: durante ese tiempo el tren sigue como iba.

**Gana el objetivo con mayor `a_nec`.** Se recalcula en cada ciclo, así que no hay prioridades entre señal, cartel y
estación, ni casos especiales como en V4 (P6).

### 5.1 La familia dice de qué es capaz el freno

Antes de decidir, el árbitro pregunta a la familia de mando:

```python
class Capacidad:
    a_minima_ms2: float  # lo menos que frena sin soltarlo
    a_confort_ms2: float  # lo que se usa para planificar
    a_max_ms2: float  # servicio máximo disponible AHORA
    retardo_s: float  # hasta que el freno hace efecto, desde el estado actual
    a_ahora_ms2: float  # lo que decelera el tren en este momento
    frena_otro: bool  # la palanca ya frena y no la puso V5
```

Todas son del tren, con la pendiente ya contada. Si el jugador ya frena lo suficiente, V5 no se mete.

En la 323 depende solo de si el freno ya está puesto. En el Acela cambia con la presión que queda: si hay que
recargar antes de volver a frenar, el retardo son segundos, y el árbitro empieza antes. **Es lo que se añade al diseño
de TSW6 V3**, donde el retardo era fijo.

### 5.2 Plan y límite real

Cada objetivo da dos números: el **plan** (con su margen) decide cuándo y cuánto frenar; el **límite real** (sin
margen) dice si todavía se llega.

| Modo | Cuándo | Qué se pide |
| --- | --- | --- |
| `libre` | Nadie pide nada, o menos que el umbral de inicio (0,45 m/s²) | Nada: la palanca es del jugador |
| `frenar` | El plan llega al umbral de inicio | `a_nec`, con techo en `a_confort` |
| `apurar` | Con `a_confort` ya no se llega al límite real | Hasta `a_max`. Se anota como fallo de planificación |
| `no_llega` | Ni con `a_max` | `a_max` y **aviso fuerte**: la emergencia la pone el jugador (C2) |
| `parado` | Detenido en el objetivo | Se queda el freno de servicio |
| `ceder` | Frena el tren, o el jugador ha tomado la palanca (§ 6) | Nada |
| `sin_datos` | Falta la velocidad o no se lee la palanca | Nada |

- **Empezar y soltar tienen umbrales distintos,** para no abrir y cerrar el freno en cada ciclo.
- **Cada frenada es de quien la empezó.** Otro objetivo toma el relevo solo si ya pide el 75 % de lo que hace falta para empezar
  (sesión 33): pasarse un poco del límite no alarga la frenada hasta un andén lejano.
- **Cerca del punto no se suelta** si todavía hace falta freno para parar. En TSW6, soltar a 1 m/s hacía llegar al
  punto en marcha. Por debajo de 4 m/s se mira dónde dejaría el tren el freno más suave, no la deceleración necesaria.
- Con el tren ya por debajo de un cartel, ese cartel puede **alargar** una frenada, pero no empezarla.
- En la 323, B1 frena a 0,38 m/s², B2 a 0,76 y B3 a 1,03–1,13 (capturas). La A.3 pide no pasar de 1,0: **planifica con
  B2** y B3 queda para `apurar`.
- **El horario cambia el umbral de inicio** ([0008](../plan/decisiones/0008-freno-segun-el-horario.md)): 0,45 a tiempo, 0,60
  en cuanto se llega tarde y 0,85 con B3 desde 10 s (`nucleo/horario.py`). Mientras frena, no cambia, y no baja si ya
  hace falta frenar más que lo del nivel de abajo.

Los umbrales son el punto de partida de TSW6. Se ajustan con el simulador (Fase 3) y después en el juego (Fase 4).

## 6. Ceder: el tren y el jugador

**Cuando frena el propio tren** (AWS sin atender, hombre muerto, puertas abiertas), V5 no manda nada.

- En la 323 se ve sin dudas: el freno interno pide más que la palanca durante 3 ciclos seguidos (R-08). La regla es un dato del tren, en
  `ajustes.json`, porque en otros será distinta:

```json
{ "clave": "tren.seguridad",
  "valor": [{ "sistema": "freno del tren", "interno_mayor_que_palanca": "TrainBrakeControl" }],
  "motivo": "AWS y hombre muerto", "fuente": "R-08" }
```

- En otros trenes el interno marca siempre más que la palanca. Entonces la regla lleva `interno_normal`, lo que marca en cada muesca si
  solo frena ella, y V5 compara con eso. En la 377/2 (J53): `{ "-0.25": 0.4, "-0.5": 0.6, "-0.75": 0.9, "-1": 1.0 }`.

- Al acabar, si la palanca sigue donde la dejó V5, V5 quita su freno; si la movió el jugador, es suya.
- V5 **no pulsa** el AWS ni el hombre muerto en la v1. El panel avisa en cuanto suena: en la 323 hay unos 3,7 s.

**Cuando el jugador mueve la palanca** mientras V5 frena, V5 le cede **esa** frenada. Se detecta con `orden_antes` y
con los cambios sin orden (contrato § 7.3). V5 vuelve con el objetivo siguiente, o cuando ya no hay que frenar. También si el tren se para antes de tiempo y vuelve a
andar; salvo que el jugador tomara la palanca ya parado, que es salir. Al salir solo se cede la parada en la que está el
tren (a 30 m como mucho): si el rojo en el que esperaba se ha abierto, el siguiente es de V5 (sesión 45).

**Ante un rojo, la cesión tiene un límite** (0007, A1, enmienda): si el jugador no frena lo que hace falta y parar pide ya el 95 % de
la frenada normal, V5 pita y vuelve a frenar, una sola vez por rojo.

**Para apagarlo:** el fichero `datos/PARAR` o Ctrl+C. V5 deja de mandar al momento y la palanca se queda donde está. El
fichero y un fallo de V5 no tienen vuelta, y además le quitan el permiso al plugin. **Sin tecla:** F11 no llegaba con el juego
delante, porque se ejecuta como administrador y V5 no (J49), y sí con el navegador del panel, donde es la pantalla completa
(sesión 38). Para quitarle una frenada basta con mover el freno.

## 7. Mando: de deceleración a palanca

Cada familia cumple la misma interfaz:

```python
class FamiliaMando(Protocol):
    def capacidad(self, mundo: EstadoMundo, mem: MemoriaMando) -> Capacidad: ...
    def mandar(
        self, dec: Decision, mundo: EstadoMundo, mem: MemoriaMando
    ) -> tuple[MemoriaMando, Posiciones]: ...
```

### 7.1 `curva` (la 323 y la 377/2)

1. La deceleración que debe dar el freno es la pedida más lo que empuja la pendiente.
2. La curva de `fisica.json` al revés da la posición, y se elige una muesca válida. Si la palanca se queda entre muescas
   (`paso_fino` en el tren), también las de en medio, de la primera muesca en adelante. Planificar, solo con muescas enteras.
3. Mide cuánto frena de verdad cada muesca, cuando el freno ya está quieto, y corrige la curva. Vale para las frenadas
   siguientes.
4. **No cambia de muesca por poco:** hay un tiempo mínimo entre cambios. Cada cambio es una orden, y solo una (A.3).
5. En `libre`, si V5 venía frenando, suelta a 0 y deja de mandar. Nunca vuelve a dar tracción.
6. **Nunca afloja un freno que ha puesto el jugador:** si su palanca ya frena más, también en emergencia, no la toca.

### 7.2 `tuberia` (el Acela, Fase 5)

Recibe la misma `Decision`. Lo que cambia queda dentro de la familia:

- solo usa 0,2 y 0,4, y únicamente para **subir** de freno: 0,2 → 0,4;
- para aflojar no baja de muesca, porque el freno se suelta entero (J35). Suelta a 0, espera a que la tubería cargue
  y vuelve a aplicar;
- su `Capacidad` sale de la tubería y el cilindro que se leen, no de lo último que mandó. Con la tubería a medias, el
  retardo incluye la recarga (unos 5 s);
- palanca pidiendo freno y cilindro vacío durante 3 s = **sin freno**: aviso fuerte y `a_max` = 0.

### 7.3 Envío

- Una orden nueva **solo si cambia la posición**. Sin confirmar en 1 s, se repite con otro número, tres veces como
  mucho; después V5 deja de mandar y avisa.
- En trenes con dos palancas, la primera orden de una frenada pone también la tracción a 0 (C3).

## 8. Tipos principales

Inmutables (`@dataclass(frozen=True, slots=True)`), con pyright en modo estricto.

| Tipo | Qué lleva |
| --- | --- |
| `Lectura` | El ciclo tal como llega, más el eco de la orden |
| `Medidas` | Nombres genéricos en SI; `None` si no hay dato |
| `Situacion` | Posición en la vía, sentido, parada siguiente, distancia y calidad |
| `EstadoMundo` | Todo lo que ven las políticas (§ 3.3) |
| `Objetivo` | Política, velocidad, distancia, margen y motivo, o una deceleración directa |
| `Propuesta` | Objetivos, avisos y acciones. Las acciones están **vacías** en la v1: son el hueco para pulsar el AWS |
| `Capacidad` | Lo que puede hacer el freno ahora (§ 5.1) |
| `Decision` | Modo, objetivo ganador, deceleración pedida y los demás objetivos con su `a_nec` |
| `Orden` | Mandos con su valor, en orden de escritura |
| `Memoria` | Lo que pasa de un ciclo al siguiente: situar, filtros, árbitro, cesión, mando y envío |
| `Piezas` | Lo montado al empezar: configuración, red de vías, políticas y familia de mando |
| `Traza` | Una línea por ciclo con todo lo anterior y sus tiempos |

## 9. Un solo proceso

```text
proceso nexus5
  ├─ bucle:  espera un ciclo nuevo ► paso() ► orden ► traza
  ├─ DLL:    qué tren es, su lista de mandos, y si el juego corre con el plugin mudo
  └─ panel:  página local; lee la última traza, no escribe nada
```

- El bucle no tiene reloj propio: va al ritmo del plugin. El objetivo es tardar menos de 20 ms por ciclo.
- Carga una sesión nueva en otro hilo: la red de una ruta ya convertida tarda 1,1 s (0004). Hasta que termina, solo
  mira.
- **Dos logs** por sesión, unidos por `seq`: el de conducción (uno por segundo y los eventos, para leerlo) y el
  técnico (cada ciclo, para repetirlo). El técnico guarda la línea cruda, así que toda sesión se puede volver a pasar
  por el núcleo.
- Un fallo de V5 se registra y V5 deja de mandar. No intenta seguir con datos a medias.
- **Se configura en dos tiempos:** primero con el tren, para ver ya carteles y señales; cuando se sabe el escenario, otra
  vez con sus paradas. Si al vehículo le falta un mando, se quita de la lista y se sigue.
- **En modo «solo mirar»** la configuración no lleva ningún `escribir`: aunque V5 se equivocara, el plugin rechazaría la
  orden. Como lo que pide no llega al tren, en cada ciclo olvida su orden (`paso.sin_mandar`).

Hecho (2026-12-13): `agente/`, mirando (probado en el juego) y mandando con `--mandar` (tres paradas en el juego). Falta comparar con la DLL si el plugin calla.

- **Un solo V5 a la vez** (`agente/unico.py`). Dos configurarían el mismo plugin y cada uno le quitaría el permiso al otro.
  Si otro programa lo configura, V5 vuelve a poner lo suyo, hasta cinco veces por sesión.
- **El panel** (`panel/`) va en un hilo del mismo proceso, en `127.0.0.1:8767`. Recibe cada traza y no devuelve nada. Si
  falla, se apaga y V5 sigue. Se ve en una ventana propia (`panel/ventana.py`, pywebview sobre el WebView2 de Windows), que es otro
  proceso: si se cierra, V5 sigue frenando. Sin WebView2, o con `--abrir navegador`, sale en el navegador.

## 10. Pruebas y salida de la fase

| Nivel | Qué prueba |
| --- | --- |
| Unidad | Cada etapa con entradas a mano |
| Contrato | Los mismos ficheros para el Lua y para Python |
| Repetición | Las capturas reales por el núcleo: qué habría hecho V5, sin fallos ni órdenes absurdas |
| Simulador | Bucle cerrado: `paso()`, un tren con `fisica.json` y la vía real (ya la recorre `lab.ensayo`). Mide la A.3 |
| Episodios | Casos de V4 (P1.x, cadenas, 350 doble) por resultado, no por decidir lo mismo |
| Juego | Por pasos: mirar, mandar, ceder (Fase 4) |

La repetición no dice si V5 conduce bien, porque el tren hizo lo que mandó el jugador. Para eso está el simulador.

**¿Entran el Acela y el AWS sin tocar `nucleo/`?** (criterio de salida de la Fase 1)

| Caso | Qué se añade | Núcleo |
| --- | --- | --- |
| Acela | `trenes/acela/` y la familia `mando/tuberia/` | Igual: pide deceleración y pregunta la `Capacidad` |
| AWS que frena solo | Una línea en `ajustes.json` | Igual: `ceder` |
| AWS, pulsarlo algún día | Una acción en la política `avisos` y el mando en `escribir` | Igual: deja pasar las acciones |
| Sistema que impone una curva (PZB, LZB) | Una política que propone objetivos | Igual |
| Freno por tiempo (BR 442) | La familia `mando/por_tiempo/` | Igual. INFERENCE: sin medir ninguno |

## 11. Dudas contestadas

Contestadas por el usuario el 2026-12-12, todas con la recomendación
([0007](../plan/decisiones/0007-seguridad-y-cesion.md)).

- **A1. Si el jugador mueve la palanca mientras V5 frena,** V5 vuelve al acabar esa frenada.
- **A2. El freno para salir de una estación lo suelta el jugador.** En la 323 basta con dar tracción; en el Acela hay que
  soltarlo a mano.
- **A3. V5 frena ante señales en rojo,** para parar 20 m antes. Alguna vez puede frenar antes de que se abra.
- **A4. V5 no pulsa el AWS ni el hombre muerto** en la v1. Avisa en el panel.
- **A5. B3 de la 323, solo para apuros.** V5 planifica con B2 y empieza a frenar un poco antes.
