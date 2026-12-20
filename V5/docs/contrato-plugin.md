# Contrato con el plugin (versión 5.0)

- **Estado:** **aprobado** por el usuario (2026-12-12), con C1–C5 como se recomendaban. Fase 1, segundo documento.
- **Fecha:** 2026-12-12
- **Sale de:** [0002](../plan/decisiones/0002-empezar-por-el-plugin-lua.md),
  [0004](../plan/decisiones/0004-distancia-a-la-parada.md),
  [0005](../plan/decisiones/0005-app-del-raildriver.md), [estructura.md](estructura.md) y lo medido con
  NexusLab (R-02, R-06, R-07). La forma es la del contrato 3.2 de TSW6 V3.

Qué se dicen el plugin Lua (`NexusV5.lua`) y Python, por dónde, y qué pasa cuando algo falla. Las dudas que
salieron y sus respuestas están en [§ 11](#11-dudas-contestadas) (C1–C5).

---

## 1. Reparto del trabajo

```text
TSC ─► app del RailDriver ─► NexusV5.lua ─► RailWorks\plugins\NexusV5_*.txt ─► Python
       (llama a getdata)     lee y aplica            (este contrato)           decide
TSC ─► RailDriver64.dll ─────────────────────────────────────────────────────► Python
                              qué tren es y qué mandos tiene
```

- **El plugin lee y aplica. No decide nada:** no tiene márgenes, umbrales ni reglas de frenado.
- **El plugin no sabe de trenes.** Qué mandos leer y cuáles puede mover se lo dice Python (§ 5).
- **Valores crudos,** en las unidades del juego. Python traduce con `campos.json`.
- **La DLL solo identifica el tren** y da su lista de mandos (C.4). Corre en un hilo aparte, porque sus
  llamadas bloquean (J17). Las órdenes van siempre por el plugin.

## 2. Versiones

- La versión es `MAYOR.MENOR`. Se empezó en **5.0**; el 2026-12-20, **5.1**, el vigilante (§ 5.1), y **5.2**, avisar al script (§ 5.2).
- **MENOR** sube al añadir algo opcional. Quien lee ignora las claves que no conoce.
- **MAYOR** sube al cambiar o quitar algo. Con una MAYOR distinta, Python no conduce y lo dice con las dos
  versiones, y el plugin rechaza la configuración.
- El plugin dice además su `build`, que va a los logs.

## 3. Transporte

Ficheros de texto en `RailWorks\plugins\`. Pares `clave:valor` separados por `|` o por saltos de línea; el valor
es todo lo que va tras el primer `:`. No es JSON: el Lua 5.0 del juego no lo trae, y este formato ya está probado.

| Fichero | Lo escribe | Cuándo | Qué lleva |
| --- | --- | --- | --- |
| `NexusV5_saludo.txt` | plugin | al tener la llave, y al aceptar o rechazar una configuración | § 4 |
| `NexusV5_ciclo.txt` | plugin | 10 veces por segundo | § 6 |
| `NexusV5_error.txt` | plugin | al fallar algo fuera de un dato concreto | el último error |
| `NexusV5_config.txt` | Python | al saber qué tren y qué servicio son | § 5 |
| `NexusV5_orden.txt` | Python | al cambiar lo que se pide | § 7 |

1. **Cada fichero se escribe entero y tiene una marca de final:** `simt` en el ciclo, `fin:1` en los demás. Sin
   la marca, quien lee lo descarta y espera al siguiente.
2. **El plugin escribe directamente,** sin renombrar. FACT: 0 lecturas a medias en las cuatro últimas
   capturas largas (unos 48 000 ciclos). Las 59 que hubo fueron con 41 vehículos escribiendo a la vez (J23),
   y ahora solo escribe el que tiene la llave.
3. **Python escribe en un temporal y lo renombra** (`os.replace`). Si Windows no deja porque el plugin lo
   tiene abierto, reintenta.
4. **Ningún fichero hay que borrarlo para estar seguro.** Uno viejo no hace nada, porque lleva la sesión (§ 4).
5. El ciclo se sobrescribe; el histórico lo graba Python.

## 4. `saludo`: hay tren

El juego ejecuta una copia del plugin por vehículo (J23). Solo trabaja la que tiene la llave
(`GetIsEngineWithKey() == 1`); las demás callan.

```text
contrato:5.0|build:20261215a|sesion:1797099520-15067-2022|rv:2022|config:0|rechazo:|rechazo_gen:0|fin:1
```

- `sesion` identifica esta carga del escenario y este vehículo: `os.time()`, milésimas de `os.clock()` y
  número de vehículo. Hacen falta las tres: `os.time()` avanza de 128 en 128 s (J39).
- **Una sesión nueva lo reinicia todo:** Python vuelve a reconocer el tren, la formación y el escenario, y manda
  otra configuración. Pasa al cargar un escenario y, como cada vehículo tiene su copia, también al cambiar
  de cabina (INFERENCE: sin probar en el juego).
- `config` es la última generación aceptada (0 = ninguna); `rechazo`, por qué no se aceptó la última que
  llegó, y `rechazo_gen`, cuál era. Al cargar es normal `rechazo:sesion`: el fichero de la vez anterior.
- Si el vehículo pierde la llave más de 1 s y la recupera (vuelta a la primera cabina), empieza otra sesión.

**Sin configuración,** el plugin da solo los datos comunes del § 6.1 y no acepta órdenes. Con eso Python ya sabe
que está vivo y puede reconocer el escenario (hora de inicio y número de vehículo, R-09).

## 5. `config`: qué leer y qué se puede mover

Una clave por línea; `leer`, `escribir` y `parada` se repiten:

```text
contrato:5.0
sesion:1797099520-15067-2022
gen:1
cada:3
carteles:8
senales:4
leer:VirtualBrake
leer:AirBrakePipePressurePSI
leer:TrainBrakeCylinderPressurePSI
escribir:0/0.4/VirtualBrake
escribir:0/0/VirtualThrottle
servicio:Acela Express #2167
parada:Baltimore Penn Track 7
parada:BWI Airport Track 3
fin:1
```

| Clave | Qué es | Límites |
| --- | --- | --- |
| `gen` | Generación: sube con cada configuración de la sesión | 1 a 2²⁴−1 |
| `cada` | Llamadas a `getdata()` por ciclo; hay una por fotograma. Python pide 3: 10 ciclos por segundo a 30 FPS | 1 a 60 |
| `carteles`, `senales` | Cuántos se piden hacia delante | 0 a 10 |
| `leer` | Mando cuyo valor va en cada ciclo, sacado de `campos.json` | 60 |
| `escribir` | `<mínimo>/<máximo>/<mando>`: lo único que una orden puede mover, y hasta dónde | 6 |
| `servicio`, `parada` | Para preguntar al juego si el tren está en cada parada (J29) | 30 paradas |

- El plugin mira el fichero cada 2 s de juego, y **lo acepta entero o lo rechaza entero** con el motivo:
  `version`, `sesion`, `incompleta`, `rango`, `demasiados`, `no_existe:<mando>` o
  `sin_aviso:<mando>`.
- **El rango es una barrera de seguridad.** Va de suelto a servicio máximo, así que el plugin no puede poner la
  **emergencia** ni dar **tracción** aunque Python se equivoque. En la 323 es `-0.75/0/ThrottleAndBrake`.
- Los nombres van al final de la línea y sin recortar: algunos acaban en espacio (R-03). Una parada con `|` en el
  nombre no se manda, y Python lo avisa.
- Se piden 8 carteles y no 5 porque en algunas rutas cada límite sale dos veces (R-06).

### 5.1 El vigilante (opcional)

```text
vigila:4
reposo:0/VirtualThrottle
reposo:0.75/VirtualBrake
```

- Si pasan `vigila` segundos de juego (3 a 30) desde la última orden aplicada, el plugin pone cada mando de `reposo` en su valor, en ese
  orden y **una sola vez**. También si el vehículo pierde la llave. Hasta la primera orden no vigila.
  Al pedirlo otra vez en la misma sesión sigue contando desde la última orden aplicada, así que salta enseguida: hay que pedirlo con el
  tren parado.
- Es para quien da tracción: solo lo pide `herramientas.medir_tren` ([0011](../plan/decisiones/0011-medir-un-tren-conduciendo-solo.md)), que repite su
  orden cada segundo para decir que sigue vivo. La conducción normal no lo pide, y C4 sigue igual.
- `reposo` tiene que caber en `escribir`; si no, o si falta una de las dos claves, se rechaza todo por `rango`.
- El ciclo lleva `vigila`: 0 sin órdenes todavía, 1 vigilando, 2 ha actuado. Si no sale, el plugin es anterior y no vigila.

### 5.2 Avisar al script (opcional)

```text
avisa:VirtualBrake
```

- Cuando el jugador mueve una palanca, el juego llama a `OnControlValueChange` del script de la locomotora. Con el `SetControlValue` del
  plugin, no. En la Class 143 el freno se aplica ahí: sin avisar, la palanca se mueve y el tren no frena (J56).
- Con `avisa`, el plugin llama a `OnControlValueChange(mando, 0, valor)` cada vez que mueve ese mando, también al poner el reposo. Si esa llamada
  falla, la orden sale rechazada por `fallo`.
- El mando tiene que estar en `escribir` (si no, `rango`) y el script tener esa función (si no, `sin_aviso:<mando>`).
- El ciclo lleva `avisa:1`. Si no sale, el plugin es anterior y **ese freno no entra**.
- Lo pide `mandos.freno.avisar` de la ficha del tren, que se pone en `ajustes.json`.

## 6. `ciclo`: el estado

Una línea, unos 3 000 caracteres como mucho (FACT: 2 949 de mediana en el laboratorio, que lee más mandos).

### 6.1 Siempre

| Clave | Qué es | Unidad |
| --- | --- | --- |
| `contrato`, `build`, `sesion`, `gen` | Quién habla y con qué configuración | |
| `seq` | Número de ciclo de la sesión, de uno en uno | |
| `rv` | Número del vehículo | |
| `v`, `acel` | Velocidad y aceleración, con signo. El de `acel` depende de la cabina (J46) | m/s, m/s² |
| `nx`, `ny`, `nz` | Centro del primer vehículo, dentro de la tesela (J30, J31) | m |
| `grad` | Pendiente **del tramo de vía**, no del tren: su signo lo pone Python (J33) | % |
| `masa`, `long` | Del tren entero | t, m |
| `hora`, `esc_t` | Hora del juego y tiempo de escenario | s |
| `lim_via`, `lim_senal` | Límites vigentes. El de vía ya cuenta la cola (J38) | m/s |
| `ms` | Lo que costó el ciclo anterior | ms |
| `script_n`, `script_err` | Fallos del script de la locomotora (J37); solo si hay | |
| `error_n` | Errores del plugin en la sesión; el texto, en `NexusV5_error.txt` | |
| `simt` | Tiempo del juego. **Siempre la última** | s |

### 6.2 Con configuración

| Clave | Qué es |
| --- | --- |
| `l<i>_t`, `l<i>_v`, `l<i>_d` | Cartel *i*: tipo (1 vía, 2 cartel, 3 señal), m/s y metros |
| `s<i>_r`, `s<i>_e`, `s<i>_p`, `s<i>_d` | Señal *i*: resultado, estado básico, estado «pro» y metros |
| `en_paradas` | Números de las paradas de la configuración en cuya zona está el tren (`3`, `3/7` o vacío) |
| `c_<mando>` | Valor de cada mando de `leer`, leído **después** de aplicar la orden |
| `orden_*` | Cómo va la última orden (§ 7.3) |
| `vigila` | Cómo está el vigilante; solo si se ha pedido (§ 5.1) |
| `avisa` | `1` si se avisa al script de algún mando; solo si se ha pedido (§ 5.2) |

- Un dato que el juego no da sale como `nil`, y uno que falla, como `x`. Nunca como 0.
- «Sin límite» es un número enorme (3,4·10³⁸, J25). Python lo convierte en «no hay» al leerlo.
- La lista de carteles y la de señales acaban donde no hay más: no sale una entrada vacía.
- El plugin **no** quita carteles repetidos ni elige el más restrictivo: eso es decidir.
- Se quita lo que el laboratorio probó y no sirve: `GetNextStation` (J9) y `getFarPosition` (J10).

## 7. `orden`: mover los mandos

```text
contrato:5.0|sesion:1797099520-15067-2022|gen:1|seq:42|caduca:1043.500|VirtualThrottle:0|VirtualBrake:0.4|fin:1
```

### 7.1 Cuándo se aplica

El plugin la lee una vez por ciclo. Se aplica **una sola vez**, y solo si todo esto es cierto:

1. es de esta sesión y de la generación aceptada;
2. `seq` es mayor que el de la última aplicada;
3. no ha caducado: `simt` ≤ `caduca` (Python pone 1 s de juego);
4. todos sus mandos están en `escribir`, y sus valores, dentro del rango.

Si falla algo **no se aplica nada**, ni se recorta el valor. Los mandos se mueven en el orden en que están
escritos: soltar puede necesitar varios (V2 de LO_QUE_SABEMOS).

`seq` tiene que ser menor que 2²⁴, porque el Lua del juego guarda los números en 32 bits (J24).

### 7.2 Cómo se aplica

- Con `SetControlValue`, **nunca** con `SetControlTargetValue`, que bloquea la palanca del jugador (J6).
- El plugin **no repite** la orden: escribe una vez y deja la palanca libre. No hace falta una orden de «soltar el
  mando», ni un permiso que alguien tenga que borrar (P5).
- FACT: si se le pide un valor entre dos muescas, la palanca de la 323 se queda ahí y el freno la sigue (J48). Con
  `paso_fino` en el tren, Python pide también posiciones entre la primera muesca y el servicio máximo.

### 7.3 El eco

| Clave | Qué dice |
| --- | --- |
| `orden_seq` | Última orden aplicada (−1 = ninguna) |
| `orden_t` | `simt` en que se aplicó |
| `orden_antes` | Valor de cada mando justo antes de aplicarla, en el mismo orden: `0/0.2` |
| `orden_rech` | Última orden rechazada (−1 = ninguna) |
| `orden_motivo` | `sesion`, `gen`, `vieja`, `caducada`, `mando`, `rango` o `fallo` |

- FACT: el eco volvió en 52–79 ms en las 3 pruebas del laboratorio. En esas pruebas ningún mando cambió de
  valor, pero el plugin de V5 sí movió la palanca el 2026-12-12 (§ 10).
- **Confirmada** = `orden_seq` es la suya y `c_<mando>` está en lo pedido, con una tolerancia de 0,005.
- Aplicada pero sin llegar a su valor: Python la repite con otro `seq`, tres veces como mucho. Después deja de
  mandar y avisa. Así no se repiten los 303 mandos en 11 minutos de V4 (P4).
- **El jugador ha movido la palanca** si `c_<mando>` cambia sin orden nuestra, o si `orden_antes` no es lo que
  se leyó en el ciclo anterior. Qué hace V5 entonces va en `arquitectura.md`.

## 8. Una sesión, en orden

```text
plugin: saludo (config:0) ─► ciclos con los datos comunes
Python: lee el saludo ─► tren (DLL), formación y escenario ─► escribe config gen 1
plugin: la acepta ─► saludo (config:1) ─► ciclos completos con gen:1
Python: ordena solo si el tren llega al nivel «manda» (estructura.md § 3.4)
```

## 9. Fallos y casos raros

| Caso | Qué hace el plugin | Qué hace Python |
| --- | --- | --- |
| Pausa, menú, o vista en la que el juego no llama al plugin | Nada: no escribe y `simt` se para | Tras 1 s sin ciclos no manda ni decide. Al volver sigue si la sesión es la misma |
| Python se cierra o se cuelga | Con vigilante, pone el reposo (§ 5.1). Sin él, nada: la palanca **se queda donde está** y la última orden caduca | Al arrancar no manda nada hasta reconocer todo |
| Orden o configuración de otro día | La rechaza por la sesión | — |
| Escenario nuevo, o cambio de cabina | Sesión nueva | Empieza desde el § 8 |
| `simt` vuelve atrás o `seq` se repite en la misma sesión | — | Lo trata como sesión nueva y lo registra |
| Una línea a medias | — | La descarta y espera |
| Falla un dato | Lo da como `x` y sigue | Si lo necesita una política, esa política se apaga y lo dice |
| Falla el script de la locomotora (P42DC, J37) | Sigue, porque lo llama protegido, y da `script_err` | Avisa una vez |
| El tren no está parcheado por la app (J27) | No corre | La DLL dice que hay tren y no llegan ciclos: avisa, y no manda |
| Versión MAYOR distinta | Rechaza la configuración | No conduce, y dice las dos versiones |

**La pausa y un plugin mudo se parecen.** Se distinguen por la DLL: si la velocidad o los mandos cambian sin que
lleguen ciclos, el juego corre y el plugin está callado.

## 10. Cómo se hace y se comprueba (Fase 2)

| Qué | Dónde |
| --- | --- |
| Plugin | `plugin/NexusV5.lua`, a partir de NexusLab, sin el diagnóstico de la llave (D7) |
| Lectura y escritura en Python | `src/nexus5/adaptadores/juego/`, a partir de `lab/contrato.py` |
| Ejemplos compartidos | `tests/fixtures/contrato/`: los mismos ficheros para los dos lados |
| Tests del plugin | `lupa` con un juego simulado; `luac -p` en el PC del juego |
| Instalador | Un modo nuevo, `-Modo v5`. Como ahora, solo hay un plugin puesto (E3) |

Reglas del Lua: 5.0 (sin `%`, `#` ni `string.gmatch`), todo dentro de `pcall`, y funciones globales con el prefijo
`N5_`. Los tests cubren cada motivo de rechazo y cada fila del § 9 que se pueda simular.

**Humo en el juego,** para cerrar la Fase 2: saludo, 30 s de ciclos, una orden que **mueva de verdad** el freno con
el tren parado, una orden fuera de rango rechazada y un cambio de cabina.

**Hecho el 2026-12-12:** el plugin (`build` `20261212a`), los dos lados con sus tests y la
prueba de humo, `python -m nexus5.herramientas.humo <tren> --mover --cabina`. Al programarlo se añadió `rechazo_gen` y
se precisó cómo acaban las listas y qué pasa al recuperar la llave.

**Humo en el juego, 2026-12-12 (323 doble, las dos cabinas): todo bien.**

- FACT: la orden mueve la palanca de B3 a B1 y vuelve, y el cilindro la sigue (3,44 → 2,58 bar). Eco en 140–156 ms.
- FACT: la emergencia se rechaza por `rango`, y al cambiar de cabina empieza otra sesión con la configuración rechazada.
- FACT: con `cada:5` salían 6,5–7,5 ciclos por segundo, no 10, porque depende de los FPS. Por eso ahora se pide 3.
- FACT (usuario): se mueve la palanca de la cabina, pero **no la del HUD** del juego.

## 11. Dudas contestadas

Contestadas por el usuario el 2026-12-12, todas con la recomendación.

- **C1. 10 ciclos por segundo** como mínimo (a 30 FPS). Cuesta 1–2 ms por ciclo, sin huecos. A 5 m/s son 50 cm entre ciclos. Se puede
  subir sin cambiar el contrato.
- **C2. La emergencia queda fuera del alcance de V5** en la v1, aunque vea que no llega a parar. Avisa en el panel
  y la pone el usuario.
- **C3. V5 puede cortar la tracción al frenar** en los trenes con dos palancas, solo poniéndola a 0. Nunca acelera:
  lo garantiza el rango `0/0`.
- **C4. Si V5 se cae mientras frena, el freno se queda donde está,** como en TSW6. Puede quedarse frenando, o sin
  frenar, hasta que el usuario lo vea.
- **C5. El plugin de V5 se prueba con V4 quitado.** Se pone para la prueba y se vuelve a V4 al acabar.
