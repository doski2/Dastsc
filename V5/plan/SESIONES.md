# Bitácora de sesiones (planificación V5)

Qué se hizo en cada sesión y por dónde seguir. Lo más reciente va arriba.

---

## Siguiente — empezar por aquí

NexusLab va por la build `20261212f` (diagnóstico de la llave).
NexusLab está instalado en el juego (2026-12-12) para las pruebas 4 y 5: al terminar hay que volver a
V4. Todo desde `V5/` (`cd V5`).

**Decidir (usuario):** nada pendiente. El ADR
[0004](decisiones/0004-distancia-a-la-parada.md) (distancia a la parada por la vía) está aceptado.

**Sin juego:** nada pendiente de la Fase L. Faltan los resultados de las dos pruebas de abajo.

**Con juego**, siguiendo [GUION_SESION_JUEGO](GUION_SESION_JUEGO.md) (comandos incluidos):
1. Prueba 4: el Acela de Baltimore a BWI, una parada buena (ADR 0004).
2. Prueba 5: la 323 sencilla hasta New Street 08A, andén de 51 m (R-01, R-07).

**Con juego, más adelante** (sin guion):
1. La Class 350 en Cross City: qué definición de `AWS` (repetido en el blueprint) usa el juego,
   comparando con la lista de la DLL (R-03).
2. El ICE T: qué muesca de `VirtualBrake` es la emergencia (R-03).
3. R-02: modo de escritura `rename`, muescas, captura con `--sin-raildriver`.
4. R-02: por qué calla NexusLab con la P42DC. Instalar la build `20261212f`, entrar un minuto con la
   P42DC en conducción rápida y mirar los eventos `diag` de la captura.
5. R-07: aflojar a medias sin pasar por 0, y el aflojado de un mercancías (GP38-2 o SD70M).

---

## 2026-12-12 (15) — Prueba 3 con juego: el freno de la P42DC

- Primer intento perdido: NexusLab escribió 4 ciclos y calló. La grabadora lee ahora la DLL si el
  plugin calla, y la repetición se grabó así: `20261212T135044.jsonl`, 377 s.
- **R-07 / J36:** pasar de 0,77 a 0,90 no suelta el freno. Al soltar del todo tarda 24 s en quedar libre.
- **R-02 / J37:** NexusLab siguió mudo en la repetición (build `20261212e`). Causa probable: la llave.
- Después, sin juego: la build `20261212f` apunta en `NexusLab_diag.txt` qué contesta el juego a los
  vehículos sin llave (sin probar en el juego), y `nexus5.lab.historia_freno` saca de cualquier captura
  qué hizo el freno en cada posición. Repite lo medido a mano en la P42DC y el Acela.

## 2026-12-12 (14) — Qué trenes frenan como el Acela (sin juego)

- `nexus5.lab.frenos`: familia de freno de cada tren por los nombres de sus muescas. De 649 con cabina,
  551 son proporcionales y 59 tienen «Suppression»; solo el Acela tiene exactamente sus muescas.
- 21 más tienen un servicio más allá de «Suppression»: por medir, empezando por la P42DC.
- `nexus5.herramientas.tren` ya no da 0,6 como servicio máximo del Acela: lo deja por medir.
- V4: ningún otro perfil tiene el fallo.
- [Guion](GUION_SESION_JUEGO.md) nuevo con las pruebas 3, 4 y 5. Los dos escenarios se han ensayado en
  seco. Para la P42DC no hay escenario de jugador en Washington–Baltimore: va en conducción rápida.
- **Fallo encontrado y arreglado** al preparar el guion: NexusLab solo vigilaba las 12 primeras paradas
  del servicio y New Street 08A es la 14.ª. Ahora, hasta 30 (build `20261212d`).

## 2026-12-12 (13) — Pruebas 1 y 2 con juego: sentido contrario y Acela

- Captura `20261212T114527.jsonl`: 323, 2P11, Redditch → Longbridge (4 paradas, 12,2 km). No se llegó a
  Kings Norton ni a New Street.
- **R-01 / ADR 0004:** la distancia por la vía funciona en el sentido contrario (error ≤ 0,14 % entre
  1 y 4 km) y δ sigue siendo 12 m.
- **J34:** la puerta de cabeza no abre si la punta pasa del final del andén, aunque sean 2,6 m.
- **R-04 / J33:** la altura `ny` da el signo de la pendiente sin calibrar. `Gradient` viene en %, no
  en ‰.

**Prueba 2 (Acela, Washington → BWI), captura `20261212T121413.jsonl`:**

- **R-01 / ADR 0004:** la distancia por la vía vale también con otro tren y otra ruta (≤ 0,12 % entre 1
  y 4 km); δ ≈ 10 m.
- **R-04 resuelta en lo principal:** el signo de la pendiente depende del sentido de cada tramo de vía y
  cambia a mitad de ruta.
- **R-07 / J35:** el usuario notó que el freno «se vacía». Al pasar de 0,4 a 0,6 la tubería sube y el
  freno se suelta; se pasó BWI por 68 m. Con 0,8 no se recarga.
- **V4:** el perfil del Acela trataba 0,6 y 0,8 como más fuertes que 0,4. Corregido: fuera las dos.
- `nexus5.lab.resumen` mide el signo de la pendiente con la altura, no con la deriva.
- **Decidido por el usuario:** ADR 0004 aceptado.

## 2026-12-12 (12) — Escenarios preparados y ensayo en seco

- `nexus5.lab.ensayo <escenario>`: un tren simulado recorre el servicio por la vía y su captura pasa
  por el mismo código que las reales. Probados 6 escenarios (3 de Cross City y 3 del Acela): hay
  camino entre todas las paradas con marcador.
- **Fallo encontrado y arreglado:** la tesela es ambigua en el 57 % de Washington–Baltimore.
  `vias.BuscadorDeTesela` lleva todas las posibles y descarta al avanzar. Las dos capturas reales de
  Cross City dan exactamente lo mismo que antes.
- **Fallo encontrado y arreglado:** los puntos con `MinSpeed` > 0 son de paso, no paradas.
- [Guion](GUION_SESION_JUEGO.md) de la próxima sesión: «Up & Down to the Valley» (323) y «A Typical
  Day» (Acela).
- **Decidido por el usuario:** V5 depende de la app del RailDriver
  ([0005](decisiones/0005-app-del-raildriver.md)).
- [docs/mantenimiento.md](../docs/mantenimiento.md) (versión corta) y [deuda.md](deuda.md).
- **Deuda D2 pagada:** `vias.py` (682 líneas) se parte en `geometria`, `red`, `tren_en_via` y `vias`
  (carga de la ruta y comandos). Sin cambios de lógica: las mismas salidas, byte a byte, en las dos
  rutas, las dos capturas y los seis ensayos. `BuscadorDeTesela` y `posiciones_de_captura` están
  ahora en `tren_en_via`.
- **Deuda D1 pagada:** CI en GitHub (`.github/workflows/v5.yml`) con ruff, pyright y pytest en Linux
  (3.12 y 3.13) y Windows (3.13). Primera ejecución en verde: 68 tests pasan y 1 se salta (`luac`).
- **Deuda D3 pagada:** capturas y catálogos copiados a `Z:\Nexus-V5-capturas` (9 ficheros, 58 MB,
  comprobados con SHA-256).

## 2026-12-12 (11) — Borrador del paquete de un tren

- `nexus5.herramientas.tren <loco> --id <id>`: genera `tren.json`, `campos.json` y `muescas.json`
  desde los ficheros del juego, con la lista `por_medir`. `--ver` lo enseña sin escribir.
- Primer paquete: `trenes/class323/`. Coincide con las capturas del lab (21 836 ciclos, sin campos
  que falten).
- De los 649 vehículos con cabina, 377 salen con el freno completo. El servicio máximo y la
  emergencia quedan en `null` si no son seguros.
- **Para la Fase 1:** al menos 61 trenes frenan por tiempo (Release · Neutral · Apply), no por
  posición. Necesitan otra familia de mando.

## 2026-12-12 (10) — Tracción y freno de servicio de cada tren

- `nexus5.lab.mapa_teclas`: lee los 159 mapas de teclas del juego (`InputMappers`). Cada motor
  nombra el suyo, y de ahí sale qué mando es la tracción y cuál el freno, y hacia dónde.
- `nexus5.lab.funciones`: lo cruza con el blueprint (modo simple, palanca de cabina o mando
  interno, palanca múltiple). **583 de los 649 vehículos con cabina salen sin dudas**; el resto
  avisa de la duda en vez de adivinar.
- El sentido del freno cuadra con la muesca de emergencia en los 414 que la tienen. La 323 y el
  Acela coinciden con V4; el perfil del ICE T de V4 usaba el mando del modo simple.
- Pendiente de medir: el neutro de 16 combinadas 0..1 (Class 166, 375 y 377 antiguas).

## 2026-12-12 (9) — Mandos de la app frente a los blueprints

- `nexus5.lab.fichas_app`: lee las fichas de `FullEngineData` de la app y las compara con el
  blueprint de cada motor. **Coinciden las 861.** La app solo ordena las muescas por valor y, con un
  mando repetido (80 locomotoras), toma la última definición.
- En la 323, la DLL da los mismos rangos que la ficha (95 mandos).
- `blueprint.mandos` saca también el valor por defecto, el número de muescas y si el mando se
  queda en muesca, y ya no recorta los nombres («Sander »).
- Conclusión (R-03): el catálogo de mandos de un tren nuevo sale del blueprint, sin la app.

## 2026-12-12 (8) — ADR 0004, distancia a la parada (Propuesta)

- Propuesta: la distancia a la parada sale **por la vía**, con la red de `Tracks.bin`, la posición
  del plugin y la parada siguiente del servicio. El juego la confirma (`IsAtDestination`, puertas)
  y el OCR sale de V5. Define `dist_parada_m` (punta del tren hasta el final del andén menos un
  margen), cuándo se fía y qué hace V5 cuando no se fía.
- Coste medido: 1,1 s al cargar la red; 0,09 ms por ciclo para situar el tren y 0,04 ms para la
  parada siguiente.
- Falta para aceptarla: sentido contrario y otro tren en el juego.

## 2026-12-12 (7) — Andén de la parada siguiente

- `nexus5.lab.itinerario`: une el servicio del escenario con los marcadores de `Tracks.bin` por
  nombre (casan las 11 paradas de «Morning Rush Hour») y sigue la parada siguiente con la
  posición, la velocidad y el tiempo. Una parada cuenta si dura al menos 20 s; los puntos de paso,
  al pasarlos.
- Con las dos capturas: la secuencia del servicio, la distancia por la vía a cada parada y las
  paradas hechas en su posición (Duddeston +87,5 m).
- `vias.posiciones_de_captura` sitúa en la vía el tren de una captura (lo usan `vias` e
  `itinerario`).

## 2026-12-12 (6) — Distancia por la vía

- `Red` en `nexus5.lab.vias`: nodos de `Tracks.bin`, desvíos sin pasar de rama a rama, situar el
  tren en la vía y `hasta_anden` (camino más corto; negativo si el tren se ha pasado).
- **J31:** la tesela de `NX/NZ` sale de la red, sin el escenario. Con ella, 0 de 12 337 ciclos fuera
  de la vía, y la distancia coincide con el odómetro con un error ≤ 0,2 %.
- `vias --captura`: las paradas de una captura respecto a su andén. Repite todas las de las sesiones
  (3) y (4), incluida la de pasarse en Duddeston (+87,5 m).

## 2026-12-12 (5) — Andenes y geometría de la vía de `Tracks.bin`

- `nexus5.lab.vias` (con tests): convierte `Networks/Tracks.bin` y las `Track Tiles` con serz y saca
  la geometría de la vía (rectas y arcos exactos, clotoides por la cuerda) y los andenes, uniendo los
  trozos de continuación. Cross City: 196 marcadores en `datos/rutas/<id>/andenes.json`.
- **J29:** la zona de `IsAtDestination` es el andén de `Tracks.bin`; el marcador de `scenarios.db`
  está en su centro (≤ 5 cm en 5 andenes).
- **J30:** `getNearPosition` es el centro del primer coche (δ ≈ 12 m en la 323). Ventanas de parada en
  R-01; las paradas de la sesión (4) cuadran.

## 2026-12-12 (4) — Mecanismo real del plugin y zonas de parada

- **GitHub:** API Lua documentada en `railworks-tstl-template` (R-02). Funciones nuevas probadas en
  el juego: todas responden (`GetTractiveEffort`, `GetIsInTunnel`, `GetCurvatureAhead`,
  `IsExpertMode`, estación, lluvia…).
- **J27:** el «plugin global» no es del juego. La app *TSClassic Raildriver and Joystick Interface*
  parchea el script de cada locomotora (206 scripts) para cargar `Railworks_GetData_Script.lua` y
  llamar a `getdata()`. Explica J4 y J23. **J28:** la app tiene los mandos y muescas de 861
  locomotoras en `FullEngineData`.
- **R-01:** `IsAtDestination` funciona desde el plugin y da la zona de cada andén (5 zonas medidas
  en Cross City, 148–198 m). Regla: el tren entero dentro de la zona (±3 m). Pasarse un coche
  (Duddeston, +25 m) aún carga pasajeros, pero el coche de cabeza no abre.
- **R-04:** en la 323 (cabina delantera), `Gradient` positivo = bajada.
- La captura escribe los mandos de la DLL para el plugin (95 en la 323) y `escenario --lab` deja el
  servicio y las paradas.

---

## 2026-12-12 (3) — Primera sesión de lab con juego

Se instaló NexusLab en la 323 de «Morning Rush Hour» y no escribía nada. Con una sonda mínima
(`plugin/lab/NexusSonda.lua`) se encontró la causa y salieron cuatro hechos nuevos (J4 corregido,
J23–J26):

- El juego llama a **`getdata()`**, no a `Update` (el `Update` de V4 es código muerto).
- Corre **una copia del plugin por vehículo** (41); solo debe escribir la que tiene la llave.
- Los números del Lua son **float32**: el `seq` de las órdenes tiene que ser < 2²⁴.
- El juego no se pausa al perder el foco.

Además, con NexusLab funcionando: 10 ciclos por segundo de juego a 1 ms por ciclo, órdenes con
eco en 52–79 ms, `getFarPosition` y `GetNextStation` dan `nil`, 5 carteles y 4 señales por ciclo, y
la DLL ve 96 mandos más la latitud y longitud. Cambios en el código: entrada `getdata`, escribir
solo con llave, `seq` pequeño, y la captura conecta `RailDriver64.dll` como V4.

**No hecho:** conducir entre paradas (R-01, R-04, R-06), `rename`, muescas, modo `aparte` y la
prueba sin la DLL conectada.

---

## 2026-12-11 (2) — Fase 0 cerrada; herramientas de la Fase L (sin juego)

El usuario respondió «ok a todas las preguntas, empieza con la fase L».

**Hecho:**

- Fase 0: ADR 0001 y 0002 aceptadas, y nueva [0003](decisiones/0003-cierre-de-la-fase-0.md) con
  las respuestas A.1–G.2.
- C.3 en V4 (excepción aceptada): la rotación de logs pasa a 200 sesiones (la UI lista 20). Se
  apartaron las 106 frenadas de prueba de `brake_events.json` (quedan 285; hay copia). Los 213 tests
  del backend pasan.
- Historia de R-01 recuperada de git: V3 ya tuvo `scenario_index.py`, que leía `Tracks.bin` con
  serz y adivinaba el tile por la entidad más cercana. Se actualizaron J9, J10, J20 y J22.
- Plugin `plugin/lab/NexusLab.lua` (contrato `lab-1`, pasa `luac -p`) y el instalador
  `herramientas/lab_instalar.ps1`.
- Paquete `nexus5.lab`: contrato, rutas, captura, orden, posición (seguidor de tile), resumen,
  escenario, dll, blueprint, frenadas_v4 y panel. Pasan ruff, pyright estricto y 30 tests (el
  plugin se prueba con lupa y un `Call` falso).
- **R-01:** en «Morning Rush Hour» la posición inicial del escenario (`cFarMatrix`) cae a 60 m del
  marcador de Four Oaks Platform 3 de `scenarios.db`. Escenario y ruta usan las mismas coordenadas,
  así que se puede seguir el tile desde el inicio sin adivinarlo.
- **R-03:** el blueprint del motor de la 323 trae las muescas con su valor (`ThrottleAndBrake`:
  Brake 3 = −0,75 … Power 4 = 1). El juego usa `Simulation\t\Class 323 Engine Simulation.bin`, y
  el `.xml` suelto de `Simulation\` (de junio de 2026) **no** coincide con él.
- Con el juego cerrado no hay ningún `CurrentSave` en disco. El `.flag` huérfano de V4 ya no está en
  `plugins\`.

**No hecho:** todo lo que necesita el juego (lista de arriba). Nada confirmado en git.

---

## 2026-12-11 (1) — Borrador del plan V5 (sin juego)

Petición del usuario: rediseñar el proyecto desde cero, como se hizo en TSW6 V3, con lo que ya
sabemos, y dejar el plan y lo que hay que investigar.

**Hecho:**

- Revisados el plan de TSW6 V3 (`plan/`, ADR 0001–0012, fases L–7, arquitectura, mantenimiento) y
  V4 entero (docs, análisis F1–F25, pendientes P0–P3, Lua v12, perfiles, datos).
- Analizado el log de la sesión de hoy (`logs/nexus-v4/session_2026-12-11_22-07-07.json`,
  Washington–Baltimore, AUTO, 14 min): 303 mandos (120 «Mantener freno en andén» cada 0,5 s, 131
  «Aplicar B3»), distancia a la parada en −1 tras Baltimore, AWS a 120 mph, tick inicial con datos
  de prueba y `session_start`/`session_end` duplicados.
- Comprobado con `RailWorks\luac.exe`: el Lua del juego es **5.0.2** y no acepta `%` ni `#`; el
  script de V4 pasa `luac -p`.
- Encontrado `backend/data/scenarios.db`: 512 escenarios, 1 457 paradas (113 con posición en el
  mundo) y 234 entidades de ruta, sin código que la use.
- Escritos: `V5/README.md` y `V5/plan/` (README, LO_QUE_SABEMOS, PREGUNTAS A–G, PLAN_DE_TRABAJO
  fases 0–7, ADR 0001 y 0002 propuestos, investigaciones R-01–R-08, ideas, documentación).

**No hecho:** nada de código; V4 sin tocar. Nada confirmado en git (a decidir por el usuario).
