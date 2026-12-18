# Estructura de V5

- **Estado:** **aprobado** por el usuario (2026-12-12), con E1–E5 como se recomendaban. Fase 1, primer documento.
- **Fecha:** 2026-12-12
- **Sale de:** [0003](../plan/decisiones/0003-cierre-de-la-fase-0.md) (respuestas A–G),
  [0004](../plan/decisiones/0004-distancia-a-la-parada.md) (distancia por la vía),
  [0005](../plan/decisiones/0005-app-del-raildriver.md) (app del RailDriver), R-03 (mandos desde los
  ficheros del juego), R-07 (frenos con memoria) y `docs/estructura.md` de TSW6 V3.

Qué carpetas tiene V5, qué va en cada una y cómo se describe un tren, una ruta y la configuración. Las
dudas que salieron al escribirlo y sus respuestas están en [§ 10](#10-dudas-contestadas) (E1–E5).

---

## 1. Reglas

1. **Los trenes y las rutas son datos.** En `trenes/<id>/` y `rutas/<id>/` no hay lógica de conducción.
2. **El código vive una sola vez, en su familia.** Si un tren necesita algo nuevo, se añade a su familia
   de mando y vale para todos los trenes de esa familia.
3. **Un tren o una ruta nuevos no cambian `nucleo/`.** Si hace falta, se discute con un ADR.
4. **Lo que sale de los ficheros del juego no se escribe a mano,** y lo escrito a mano no se pierde al
   volver a generar (§ 3).
5. **Todo fichero de datos tiene esquema y versión** y se valida al cargar. Un error para con un mensaje
   claro: fichero, clave y motivo. Nunca se sustituye en silencio por un valor por defecto.
6. **Lo que no se sabe es `null`,** y con un dato necesario en `null` V5 mira, pero no manda (§ 3.4).
7. **Producción no importa el laboratorio.** `lab/` y `herramientas/` usan el resto; nunca al revés.
8. **Arreglar un tren no puede romper otro:** los tests de todos corren en cada cambio.
9. **Identificadores en español y SI dentro** (D.5). Solo `campos.json` sabe de mph, PSI y bar. En inglés
   quedan los nombres del juego.
10. **Lo grande va en `datos/`,** fuera de git (F.1). A git van los recortes que usan los tests.

## 2. El árbol

**Hoy** = ya existe · **F2**, **F3**… = fase en la que se crea. No se crean carpetas vacías.

```text
V5/
  README.md, pyproject.toml, uv.lock                                              hoy
  docs/                     documentación definitiva                              hoy
    estructura.md             este documento
    contrato-plugin.md        contrato 5.0 con el plugin                          F1
    arquitectura.md           capas, una vuelta del bucle, tipos                  F1
    mantenimiento.md          qué se revisa y cuándo                              hoy
  plan/                     preguntas, ADR, investigaciones y bitácora            hoy
  esquemas/                 JSON Schema de cada fichero de datos, y claves.json   hoy
  config/
    usuario.toml            preferencias del usuario                              hoy
  plugin/
    lab/NexusLab.lua        laboratorio                                           hoy
    NexusV5.lua             producción: lee y aplica órdenes                      hoy
  herramientas/             scripts de PowerShell: poner y quitar plugins         hoy
  trenes/<id>/              un tren (§ 3)                                         hoy (class323, class377_2)
  rutas/<id>/               ajustes de una ruta, solo si hacen falta (§ 4)        cuando haya uno
  src/nexus5/               el paquete Python (§ 7)
    nucleo/                   bucle, árbitro y tipos; no sabe de trenes           hoy
    politicas/                cartel, señal y andén                               hoy
    mando/curva/              «quiero −0,8 m/s²» → posición de la palanca         hoy
    via/                      red de vías, posición del tren y distancia          hoy
    config/                   carga, valida y resuelve las capas                  hoy
    adaptadores/juego/        plugin, DLL y ficheros del juego (serz)             hoy
    adaptadores/ficheros/     lo que guardó V4 y logs de sesión de V5             hoy
    simulador/                tren simulado y batería de pruebas                  hoy
    agente/                   el proceso en vivo: mira o lleva el freno           hoy
    panel/                    página local y su ventana, solo de lectura          hoy
    situador.py               dónde está el tren y a qué distancia está la parada   hoy
    montaje.py                une núcleo, políticas y familia de mando            hoy
    herramientas/             generar un tren, informes, límites                  hoy
    lab/                      capturas y análisis de laboratorio                  hoy
  tests/                    tests del código común                                hoy
  datos/                    fuera de git (§ 6)                                    hoy
```

El código de V5 no importa nada de V4 (0001). Lo que se copie de TSW6 V3 lleva anotada su procedencia en
el módulo (D.2).

## 3. Carpeta de un tren: `trenes/<id>/`

El id es ASCII en minúsculas: `class323`, `acela`. Dentro hay dos clases de ficheros:

| Fichero | Qué es | Quién lo escribe | Hoy |
| --- | --- | --- | --- |
| `tren.json` | Vehículos que lo forman, mandos de tracción y freno, familia | **Generado** | hoy |
| `campos.json` | Nombre genérico → dato del plugin o mando, con su factor a SI | **Generado** | hoy |
| `muescas.json` | Muescas de cada palanca, con nombre y valor | **Generado** | hoy |
| `ajustes.json` | Lo que los ficheros del juego no dicen o dicen mal | **A mano**, con el motivo | hoy |
| `fisica.json` | Cuánto frena cada posición, respuesta y resistencia | **Medido**, revisado a mano | hoy |
| `formaciones.json` | Qué cambia con dos unidades, o con más coches | **Medido** | hoy |
| `NOTAS.md` | Qué se sabe del tren y sus problemas | Claude y el usuario | F3 |
| `linea_base_v4.json` | Cómo lo hacía V4 (0001, R-05) | Herramienta | hoy |
| `tests/` | Casos propios y episodios. Hoy, `episodios_v4.json`: las frenadas de V4 | Claude y herramienta | hoy |

Los generados se rehacen enteros con `nexus5.herramientas.tren` y **nunca se tocan a mano**. Si falta o
falla algo, se escribe en `ajustes.json`, que se aplica encima.

### 3.1 Cómo se reconoce el tren

`GetLocoName()` de la DLL da proveedor, producto y nombre (`DTG`, `CrossCity`, `[CC] Class 323 DMS(A)`).
`tren.json` ya lista los vehículos con su nombre y su blueprint, que lleva proveedor y producto: el índice
sale de ahí al cargar. No hay un `indice.txt` aparte que mantener. Dos trenes con el mismo vehículo son un
error de datos.

### 3.2 `tren.json` y `ajustes.json`

`tren.json` (esquema `nexus5-tren/1`):

```json
{
  "esquema": "nexus5-tren/1",
  "id": "class323",
  "familia": "curva",
  "vehiculos": [{ "nombre": "[CC] Class 323 DMS(A)", "blueprint": "assets\\DTG\\CrossCity\\…" }],
  "mandos": {
    "freno": {
      "control": "ThrottleAndBrake", "sentido": -1, "combinada": true,
      "suelto": 0.0, "servicio_maximo": -0.75, "emergencia": -1.0
    }
  }
}
```

`paso_fino`, opcional, dice que la palanca se queda entre muescas y cada cuánto pedirla. Sin él, V5 solo usa las muescas.

`ajustes.json` (esquema `nexus5-ajustes/1`) solo puede tocar claves de `tren.json`, `campos.json` y
`muescas.json`, y cada ajuste lleva de dónde sale. El del Acela, con lo medido en R-07:

```json
{
  "esquema": "nexus5-ajustes/1",
  "ajustes": [
    { "clave": "tren.mandos.freno.servicio_maximo", "valor": 0.4,
      "motivo": "0,6 frena igual y, viniendo de 0,4, suelta el freno", "fuente": "R-07" },
    { "clave": "tren.parada.centro_a_punta_m", "valor": 10.0,
      "motivo": "centro del primer vehículo a la punta", "fuente": "R-01, prueba 2" }
  ]
}
```

Si al regenerar un tren el fichero del juego ya da ese valor, la herramienta avisa de que el ajuste sobra.

Al cargar también se comprueba que los ficheros cuadran entre sí: cada posición del freno existe en la
palanca, y de suelto a servicio máximo y a emergencia siempre se frena más. Así el servicio máximo nunca
puede ser la emergencia por error.

### 3.3 Familias de mando

La familia dice **qué código** convierte «quiero frenar a 0,8 m/s²» en una posición, y qué bloque lleva
`fisica.json`. La herramienta mira primero la palanca que se mueve y después las muescas del mando interno
(R-07 § Familias):

| Familia | Trenes con cabina | Qué la distingue | Cuándo |
| --- | --- | --- | --- |
| `curva` | 516 (323, 377/2…) | Cada posición frena siempre lo mismo a la misma velocidad | F3 |
| `tuberia` | 42 (Acela, P42DC…) | Tiene memoria: cuenta la presión que queda en la tubería | F5 |
| `por_tiempo` | 61 (BR 442, F7…) | Frena más cuanto más se mantiene la palanca | F7+ |
| sin familia | 30 | La palanca y el mando interno no cuadran, o no se reconocen | V5 solo mira |

Solo se escribe una familia cuando hay un tren que la usa. `tuberia` entra con el Acela: no es una curva
con otros números, porque necesita recordar el estado del freno y prever la recarga antes de la parada.

**`fisica.json`** (esquema `nexus5-fisica/1`) tiene una parte común, la respuesta del freno y la resistencia, y un
bloque que depende de la familia. En SI, como todo. La de la 323, medida (R-07):

```json
{ "familia": "curva",
  "respuesta": { "apretar_ms3": 0.626, "soltar_ms3": 0.335 },
  "resistencia": { "c0_ms2": 0.0068, "c2_s2_m": 0.000018, "pendiente_ms2_por_pct": 0.1057,
                   "umbral_pendiente_pct": 0.75, "coche_m": 24 },
  "curva": { "bandas_ms": [0], "muescas": { "-0.25": [0.375], "-0.5": [0.75], "-0.75": [1.126] } } }
```

La curva es **solo el freno**, sin resistencia ni pendiente. Si depende de la velocidad, `bandas_ms` lleva varias y entre ellas se
interpola: la 377/2, con freno eléctrico, tiene seis (J52). El bloque `tuberia` se define con el Acela (Fase 5); sus
cifras, en R-07:

```json
{ "familia": "tuberia",
  "tuberia": { "suelta_pa": 499870,
               "posiciones": { "0.2": { "tuberia_pa": 458500, "decel_ms2": 0.24 },
                               "0.4": { "tuberia_pa": 310264, "decel_ms2": 0.77 } },
               "recargar": 0.0 } }
```

### 3.4 Qué puede hacer V5 con cada tren

Se calcula al cargar; no se escribe en ningún fichero:

| Nivel | Qué tiene | Qué hace V5 |
| --- | --- | --- |
| Desconocido | No hay carpeta | Enseña los datos y registra. Dice cómo generarla |
| Mira | Generado, pero falta física, o hay un dato necesario en `null` | Calcula y registra; no manda |
| Manda | Todo lo necesario, y de una familia que existe | Frena y suelta |

Para el nivel «manda» hacen falta: freno con `suelto` y `servicio_maximo`, la distancia del centro a la
punta, y una `fisica.json` válida. El panel dice qué dato falta.

### 3.5 Formaciones

El plugin manda la masa y la longitud: la 323 doble son 264 t y 144,2 m. `formaciones.json` reconoce la
formación por la longitud y, si empata, por la masa, y solo dice lo que cambia respecto a `fisica.json`
(`factor_freno`). Una formación que no está en la lista usa la física base y se avisa en el panel y el log.

## 4. Rutas

**Una ruta nueva no necesita carpeta.** Andenes, vías y distancias salen de `Tracks.bin`, y las paradas, de
`Scenario.bin`. Lo convertido se guarda en `datos/`, por el identificador del juego
(`00000098-0000-0000-0000-000000002021`).

`rutas/<id>/ruta.json` (esquema `nexus5-ruta/1`) existe solo para corregir algo medido:

```json
{
  "esquema": "nexus5-ruta/1",
  "id": "cross_city",
  "carpeta": "00000098-0000-0000-0000-000000002021",
  "nombre": "Birmingham Cross City",
  "andenes": {
    "<nombre del marcador>": { "ajuste_parada_m": -3.0, "motivo": "ejemplo, sin medir" }
  }
}
```

La clave de cada andén es el nombre del marcador en `Tracks.bin`, que es el mismo que usa el servicio.

## 5. Qué se reconoce al empezar una sesión

| Qué | De dónde sale | Si no se sabe |
| --- | --- | --- |
| Tren | `GetLocoName()` de la DLL (§ 3.1) | Nivel «desconocido» |
| Formación | Longitud y masa del plugin (§ 3.5) | Física base, con aviso |
| Escenario | Hora de inicio y número de vehículo, sin índice ([R-09](../plan/investigaciones/R-09-que-escenario-esta-cargado.md)) | Sin paradas: V5 frena para carteles y señales, y la parada es del jugador |
| Ruta | La carpeta donde está el escenario | Igual que sin escenario |

La huella del escenario ha acertado en las 4 capturas comprobadas, y 345 de los 512 escenarios que indexó V4 la
tienen única. El resto y las conducciones rápidas están en R-09.

## 6. Lo que va fuera de git: `datos/`

| Carpeta | Qué hay | ¿Se puede borrar? |
| --- | --- | --- |
| `sesiones/<fecha>_<tren>/` | `conduccion.jsonl` (1 por segundo y los eventos), `tecnico.jsonl.gz` (cada ciclo, unos 4 MB por hora) y `sesion.json` (tren, escenario y configuración) | **No.** Copia en `Z:` |
| `lab/`, `catalogos/`, `humo/` | Capturas de laboratorio y pruebas de humo | **No.** Copia en `Z:` |
| `serz/`, `rutas/`, `escenarios/` | Ficheros del juego convertidos e índice de escenarios | Sí, se rehacen |
| `ensayos/` | Recorridos simulados y capturas repetidas | Sí |
| `plugin_respaldo/` | Copias del plugin antes de cada cambio | No |

Los logs de una sesión no se rotan ni se borran solos (principio 8 del plan). `sesiones/` va aquí y no en la
carpeta del tren, como en TSW6, para que haya un solo sitio que copiar.

## 7. Código: `src/nexus5/`

```text
agente, panel, herramientas, lab ─► montaje ─► nucleo ◄─ politicas, mando
         │                                       ▲
         └─► adaptadores, simulador ─────────────┘
via, config: las usan los demás y no dependen de nadie del paquete
```

- `nucleo/` recibe ya construidas las políticas y la familia de mando. No lee ficheros ni sabe del juego.
- `politicas/` y `mando/` no leen ficheros ni se conocen entre sí.
- `via/` son cuentas sobre la red de vías ya leída: ni `serz` ni disco.
- `situador.py` une `via/` con lo que pide el núcleo. No conoce nada más del paquete.
- `adaptadores/` es lo único que habla con el plugin, la DLL y el disco.
- Lo comprueba `import-linter` en la CI desde la Fase 2.

**Qué se movió del laboratorio en la Fase 2.** Hecho el 2026-12-12, con las mismas salidas en las
capturas reales ([mantenimiento](mantenimiento.md) § 1):

| Estaba en `lab/` | Está en |
| --- | --- |
| `geometria`, `red`, `posicion`, `tren_en_via` (sin leer capturas) e `itinerario` (solo el seguidor) | `via/` |
| `dll`, `escenario`, la carga de `vias`, la conversión con `serz` y `rutas` | `adaptadores/juego/` |
| `blueprint`, `mapa_teclas`, `funciones`, `fichas_app`, `frenos` | `herramientas/` |
| los comandos `dll`, `escenario`, `vias` e `itinerario`, `captura`, `contrato`, `ensayo`, `orden`, `panel`, `resumen`, `historia_freno`, `frenadas_v4` | se quedan |

## 8. Configuración por capas

De la más concreta a la más general. Para cada clave gana la primera capa que la tenga:

```text
sesión → formación → tren → ruta → usuario → valores por defecto del código
```

| Capa | De dónde sale | Ejemplo |
| --- | --- | --- |
| sesión | Lo leído al empezar (§ 5) | servicio, longitud |
| formación | `formaciones.json` | `factor_freno` |
| tren | Generados, más `ajustes.json`, más `fisica.json` | curva de freno |
| ruta | `ruta.json` | ajuste de un andén |
| usuario | `config/usuario.toml` | margen de parada, puerto del panel |
| por defecto | `src/nexus5/config/` | lo que nadie define |

- `esquemas/claves.json` dice qué capas pueden definir cada clave. La curva de freno solo puede venir del
  tren o de la formación: una preferencia no puede pisar la física.
- El resultado es fijo durante la sesión, y cada valor lleva su origen para el panel y los logs.
- El panel no cambia nada (D.4): la configuración se cambia en los ficheros.

```toml
esquema = "nexus5-usuario/1"

[frenado]
margen_parada_m = 5.0      # la punta, a 5 m del final del andén (0004)

[panel]
puerto = 8767
```

## 9. Tests

| Dónde | Qué |
| --- | --- |
| `tests/` | Código común: núcleo, políticas, mando, vía, capas, adaptadores |
| `trenes/<id>/tests/` | Casos del tren y episodios de sus logs |
| `tests/` con `lupa` | Los dos plugins Lua, con un juego simulado; `luac -p` en el PC del juego |

Un solo `pytest` los recoge todos. Ninguno escribe en `datos/` (P11).

**Comprobación de la salida de la fase.** El Acela entra con una carpeta `trenes/acela/` (tres ficheros
generados, sus ajustes y su física) y la familia `mando/tuberia/`, sin tocar `nucleo/`. El AWS entra como
una política que avisa; qué hace exactamente se decide en `arquitectura.md` con R-08.

## 10. Dudas contestadas

Contestadas por el usuario el 2026-12-12, todas con la recomendación.

- **E1. Lo generado va separado de lo escrito a mano** (`ajustes.json`). Los trenes se generan por decenas, y
  así se regeneran tras una actualización del juego sin perder correcciones.
- **E2. El escenario se reconoce solo, por su huella.** Se elige a mano únicamente si hay duda (R-09).
- **E3. V4 y V5 no están puestos a la vez.** La 0001 preveía dos plugins conviviendo, pero la app del
  RailDriver solo carga `Railworks_GetData_Script.lua` (J27). El instalador cambia uno por otro, y cada uno
  usa sus propios ficheros (`NexusV5_*.txt`).
- **E4. Los esquemas se validan con `jsonschema`,** la primera dependencia de ejecución de V5 (la misma de
  TSW6 V3).
- **E5. El margen de parada por defecto es de 5 m,** o la mitad de la holgura si el andén es justo (0004). Se
  cambia en `usuario.toml`.
