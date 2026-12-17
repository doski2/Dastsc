# R-02 — Qué permite el Lua 5.0 del juego para un contrato fiable

- **Estado:** resuelta para la 323 (contrato 5.0, [0006](../decisiones/0006-cierre-de-la-fase-l.md)); abierta por sus flecos
- **Pregunta:** PREGUNTAS § C.1, C.4
- **Relacionadas:** LO_QUE_SABEMOS J1–J6, J11, P4, P5

## Qué se sabe

- FACT: Lua **5.0.2** (`luac -v`); `luac -p` sirve para comprobar sintaxis sin el juego.
- FACT: el plugin global escribe y lee ficheros en `plugins\` con `io.open`; borra con
  `os.remove`.
- FACT: V4 usa `NexusApplyCommands.flag` como permiso y borra `SendCommand.txt` tras aplicarlo; si
  el backend se cae, el flag queda (el 2026-12-11 seguía allí).
- FACT: en V4 el plugin no devuelve qué orden aplicó: el backend deduce el efecto mirando el freno,
  y eso provoca reenvíos (303 mandos en 11 min el 2026-12-11).

## Propuesta de contrato a validar

1. **Ciclo** (`plugin → ciclo.json`, o una línea `clave:valor` si JSON en Lua 5.0 sale caro): `seq`
   del plugin, `SimulationTime`, versión del contrato, datos.
2. **Orden** (`Python → orden.txt`): `seq_orden`, **caduca en** (tiempo del juego), y pares
   `mando:valor`. El plugin solo la aplica si no ha caducado y si `seq_orden` es nuevo; nunca
   necesita que alguien la borre.
3. **Eco**: el ciclo siguiente lleva `orden_aplicada:<seq_orden>` y el valor que quedó en cada
   mando. Python reenvía solo si no hay eco (TSW6 7.3, «confirmación»).
4. **Sin permiso por fichero**: si no llega una orden nueva en X s del juego, el plugin no hace nada
   (el jugador manda). Se acaba el `.flag`.
5. **Escenario nuevo / cambio de cabina**: `saludo` con `LocoName`, número de RV y lista de mandos
   que existen (`ControlExists` de una lista conocida).

## Qué hay que medir (Fase L)

1. **Frecuencia real** del ciclo con `delay = 1, 2, 5` (frames por segundo del juego, ms que tarda
   el plugin). ¿Cae el rendimiento del juego?
2. **`os.rename`** existe y es atómico sobre un fichero que ya existe (en Windows, `rename` falla si
   el destino existe: probar `remove` + `rename` y ver si Python puede leer «a medias»).
3. **Latencia** orden escrita → aplicada (eco) → palanca → presión del cilindro, en la 323 y en el
   Acela.
4. **`SetControlValue` y muescas**: si al mandar un valor entre muescas la palanca salta a la muesca
   (TSW6 0009: allí el mod tuvo que «cruzar» las muescas).
5. **Coste de leer muchos mandos** con `ControlExists` + `GetControlValue` por ciclo.
6. **Intérprete Lua 5.0 para tests** fuera del juego (compilar Lua 5.0.3 o buscar uno; si no, tests
   del plugin con un `Call` falso en Lua 5.1 evitando lo que 5.0 no tiene, y `luac -p` del juego
   como filtro de sintaxis).

## Preparado sin juego (2026-12-11)

- `plugin/lab/NexusLab.lua` (contrato `lab-1`) mide `frames`, `ms_prev`, `escritura`
  (`directo`/`rename`) y `rename_ok`. Se configura en caliente con `NexusLab_config.txt` (`cada`,
  `escritura`, carteles, señales, mandos).
- Las órdenes llevan `seq`, `sesion` y `caduca` (tiempo del juego). El eco sale en `orden_seq` y el
  rechazo con motivo en `orden_rech_seq`. Los tests con lupa cubren orden repetida, de otra sesión,
  caducada y con un mando que no existe.
- Pregunta abierta: ¿el juego carga cualquier `.lua` de `plugins\` o solo
  `Railworks_GetData_Script.lua`? Se prueba con `lab_instalar.ps1 -Modo aparte`. Si sí, V5 puede
  convivir con V4 sin sustituirlo.
- Punto 6: la vía elegida es Lua 5.1 (lupa) con shims de 5.0, más `luac -p` del juego.

## Resultados con juego (2026-12-12, 323 en «Morning Rush Hour»)

| Pregunta | Resultado |
|---|---|
| ¿Qué función llama el juego? | **`getdata()`**, más o menos una vez por frame (≈ 50 por segundo de juego). Nunca `Update` (J4). NexusLab no hacía nada hasta cambiar su entrada a `getdata` (build `20261212a`). |
| ¿Cuántas copias del plugin corren? | **Una por vehículo** (41). Solo escribe la que tiene la llave (J23, build `20261212b`). |
| Frecuencia con `cada:5` | 10,1 ciclos por segundo de juego, sin huecos de `seq`. |
| Coste del ciclo | 1 ms de mediana y 2 como máximo, con 5 carteles, 4 señales y 25 mandos. `os.clock` tiene poca resolución (J24). |
| Lectura «a medias» en modo `directo` | 22 de 1 006 lecturas vacías mientras corrían las 41 copias; 0 de 289 con una sola. Queda medir `rename` con carga real. |
| Órdenes | Eco en **52–79 ms** (3 de 3, con `cada:5`). Los números son float32: el `seq` tiene que ser < 2²⁴ y ahora es el último aplicado más uno (J24). Las órdenes viejas del fichero se rechazan por sesión al recargar, como se diseñó. |
| ¿Carga el juego cualquier `.lua`? | Sin probar (modo `aparte`). |
| ¿Hace falta `SetRailDriverConnected`? | Sin aclarar: en todas las pruebas buenas estaba conectado (la captura lo hace al arrancar, como V4). Probar con `captura --sin-raildriver`. |
| Prueba de muescas (punto 4) | La 323 se queda donde se le pide y el cilindro la sigue, de −0,25 a −0,75 (J48). Falta por debajo de −0,25: `humo --entre`. |

## NexusLab mudo con la P42DC (2026-12-12, prueba 3)

- FACT: con la build `20261212d` escribió 4 ciclos (0,5 s) y se calló; con la `20261212e`, ninguno en
  toda la conducción. No hay `NexusLab_error.txt`.
- FACT: el script de la locomotora siguió corriendo: `SpeedoUnits`, que escribe su `Update`, va con
  la velocidad en 3 539 de 3 569 muestras. El envoltorio llama a `getdata()` justo después.
- **No era la llave** (primera sospecha, descartada en la prueba 3b): el diagnóstico tenía una línea de
  cada locomotora del escenario, incluida la segunda P42 del tren, y ninguna de la que se conducía.
- FACT: el `Update` original de la P42DC falla en cada fotograma y corta el envoltorio antes de
  `getdata()`. Error recogido en el juego: ``bad argument #1 to `mod' (number expected, got nil)``, 648
  veces en 12,6 s.
- INFERENCE (desensamblado): el `nil` es `gTStrackspeed`, que sale de
  `tonumber(string.sub(mensaje, 8))` en `OnCustomSignalMessage`. La señal no manda ahí un número.
- FACT: arreglado en la build `20261212g`. El envoltorio guarda el script original en las globales
  `previous_update`, `previous_MainUpdate` y `previous_Run` **antes** de cargar el plugin, y NexusLab las
  envuelve con `pcall`. El fallo sale en el ciclo (`script_n`, `script_err`). Con eso la P42DC escribe:
  130 ciclos en 12,6 s.
- V4 se carga con el mismo envoltorio, así que con este tren le pasará lo mismo (INFERENCE).
- La grabadora ya no se queda sin datos: tras 2 s de silencio lee los mandos por la DLL.

## Fuentes externas (GitHub, 2026-12-12)

- **API Lua de RailWorks tipada:** [YoRyan/railworks-tstl-template](https://github.com/YoRyan/railworks-tstl-template),
  `src/lib/railworks.ts` (1 352 líneas, con la documentación de cada función). Funciones que el
  plugin aún no prueba:
  - del vehículo/motor: `GetIsPlayer`, `GetTotalMass`, `GetCurvatureAhead(m)`, `GetIsInTunnel`,
    `GetIsNearCamera`, `GetTractiveEffort` (0–100 %), `GetIsDeadEngine`, `IsExpertMode`,
    `IsControlLocked`, `GetWiperValue`;
  - `SysCall("ScenarioManager:…")`: **`IsAtDestination(servicio, parada)`** (¿está el tren en la
    parada? daría la zona aceptada del andén, R-01), `GetScenarioTime`, `GetSeason`,
    `ShowAlertMessageExt` (mensajes al conductor dentro del juego);
  - `SysCall("WeatherController:…")`: tipo, densidad y velocidad de la precipitación (adherencia).
  - Firmas confirmadas: `GetNextRestrictiveSignal(dir, min, max)` → tipo (−1 nada, 0 fin de vía),
    estado, distancia, estado «pro»; `GetNextSpeedLimit(dir, min, max)` → tipo, m/s, distancia.
- **[Havner/trainsim-helper](https://github.com/Havner/trainsim-helper):** no usa el plugin global, sino que
  inyecta una llamada en el script de motor de cada loco (`trainsim-helper-engine-template.lua`).
  Es otra vía (más invasiva). `trainsim-helper-find-values.lua` prueba unos 280 nombres de mandos de
  muchos trenes: sirve de catálogo para R-03.
- Ejemplos de scripts de motor que leen señales y carteles:
  [JachyHm/RailWorksLUAscriptExamples](https://github.com/JachyHm/RailWorksLUAscriptExamples) (LZB),
  [ArcanoxDragon/RailWorks-APM](https://github.com/ArcanoxDragon/RailWorks-APM) (ATC/ATO).

## Salida

`docs/contrato-plugin.md` versión 5.0 (Fase 1) con estas cifras.
