# R-02 — Qué permite el Lua 5.0 del juego para un contrato fiable

- **Estado:** abierta (2026-12-11)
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

## Salida

`docs/contrato-plugin.md` versión 5.0 (Fase 1) con estas cifras.
