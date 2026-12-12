# Preguntas para el debate

Cada pregunta tiene un identificador para citarla, opciones y una **recomendación**. Al cerrarla, la
decisión va a un ADR en [decisiones/](decisiones/). Vale contestar «ok a todas», a medias o «no lo
sé» (eso abre una investigación).

Para la Fase L hacen falta **A, B y C**. D–G pueden esperar a la Fase 1.

> ✅ **Respondidas (2026-12-11):** «ok a todas». Se aceptan todas las recomendaciones; resumen en
> [0003](decisiones/0003-cierre-de-la-fase-0.md). Solo G.1 sigue sin respuesta (no bloquea).

---

## A. Producto

### A.1 ¿Base nueva desde cero, con V4 como oráculo?

- Opciones: (1) seguir depurando V4 y refactorizar poco a poco · (2) V5 desde cero sin mirar V4 ·
  (3) **V5 desde cero con V4 como oráculo** (por resultados y episodios, como TSW6 0008).
- Datos: [LO_QUE_SABEMOS § 2.2](LO_QUE_SABEMOS.md#22-lo-que-falló-y-por-qué-para-no-repetirlo):
  los fallos grandes (P1, P3, P5, P8) son de forma, no de detalle; refactorizarlos es casi reescribir.
- *Recomendación:* (3). Borrador en [0001](decisiones/0001-desde-cero-con-v4-como-oraculo.md).

### A.2 ¿Qué hace la v1?

- Opciones: (1) **solo frenar** (cartel, cadena de carteles, señal, andén) y soltar · (2) frenar y
  acelerar hasta el límite · (3) además modos SUGGEST y ARM como en V4.
- TSW6 V3 eligió (1) y llegó al juego en una semana. V4 ya tiene SUGGEST/ARM; V5 los puede dar
  gratis más tarde porque el núcleo ya calcula la orden (solo no la manda).
- *Recomendación:* (1). La tracción, el modo asistente (SUGGEST) y ARM pasan a la Fase 7+.

### A.3 ¿Cómo se mide que V5 es «sólido»?

- Propuesta (igual que TSW6 A.5, ajustada a TSC):
  - Parada en andén: **±2 m en ≥ 95 %** de las paradas (en el simulador y en el juego).
  - **0 carteles** pasados con la cabeza más de **+1 mph** por encima (y la cola, si se mide: R-06).
  - Deceleración máxima **≤ 1,0 m/s²** salvo emergencia; **0 emergencias** provocadas.
  - **0 mandos huérfanos** y **≤ 1 mando por cambio** de muesca (P4/P5).
- *Recomendación:* esta lista; las cifras se revisan con la línea base de V4 (R-05).

### A.4 ¿Para quién es?

- *Recomendación:* uso personal en este PC, segunda pantalla (como hoy). Sin red, sin token, sin
  instalador.

---

## B. Trenes y rutas

### B.1 ¿Con qué tren se empieza?

- Opciones: (1) **Class 323** (Cross City): perfil «gold», 227 frenadas aprendidas, golden tests,
  freno combinado · (2) Acela (Washington–Baltimore): ruta de la sesión de hoy, freno separado y
  dinámico por velocidad · (3) un tren alemán (ICE T).
- *Recomendación:* (1) para la Fase 3–4, porque es donde hay más datos y el freno más sencillo. El
  segundo, uno de **freno separado** (Acela o ICE T) para demostrar que «el tren es un dato».

### B.2 ¿Muchos trenes a largo plazo?

- *Recomendación:* sí, y por eso los paquetes de tren se **generan** (R-03). La v1 se valida con
  dos; el resto entra como datos.

### B.3 ¿Qué se hace con los 107 perfiles de V4?

- Opciones: (1) migrarlos todos con un conversor · (2) **ninguno a mano**: se regeneran con la
  herramienta de R-03 cuando haga falta cada tren, y los de V4 solo se consultan · (3) migrar
  solo 323, Acela, 350, 390 e ICE T.
- *Recomendación:* (2), con (3) como ayuda si la herramienta no saca algo (p. ej. nombres de
  muesca).

---

## C. Datos y laboratorio

### C.1 ¿Empezamos por el plugin Lua y su contrato?

- Como en TSW6 (su 0002): todo lo demás depende de lo que el plugin pueda leer y escribir.
- *Recomendación:* sí, con un **plugin de laboratorio** primero (Fase L). Borrador en
  [0002](decisiones/0002-empezar-por-el-plugin-lua.md).

### C.2 ¿De dónde sale la distancia a la parada?

- El problema más grande de V4 (P1, P2). Opciones en [R-01](investigaciones/R-01-distancia-a-la-parada.md):
  datos del escenario (`serz`, `scenarios.db`), posición del tren (Lua o DLL), OCR, o una mezcla.
- *Recomendación:* no decidir hasta medir en la Fase L. Hipótesis de trabajo: **escenario +
  posición** como fuente principal y el **OCR como comprobación**.
- *Recomendación:* no decidir hasta medir en la Fase L. Hipótesis de trabajo: **escenario +
  posición** como fuente principal y el **OCR como comprobación**.
- *2026-12-12:* medido en la Fase L. Propuesta en [0004](decisiones/0004-distancia-a-la-parada.md):
  distancia por la vía con la red de `Tracks.bin`, comprobada con `IsAtDestination`, sin OCR.

### C.3 ¿Se cambia ya algo de V4 para no perder datos?

- V4 rota los logs (5) y los tests ensucian `brake_events.json`. Cada sesión de V4 que se juegue
  hasta que exista V5 es un posible episodio.
- Opciones: (1) no tocar V4 · (2) **excepción a «solo depurar»**: subir la rotación (p. ej. 200) o
  copiar los logs a una carpeta de archivo, y que los tests usen un fichero temporal · (3) además,
  limpiar `brake_events.json` (separar las ~105 frenadas de prueba).
- *Recomendación:* (2) y (3): son arreglos, no funciones nuevas, y cuestan poco.

### C.4 ¿Plugin Lua y DLL a la vez?

- Opciones: (1) solo Lua · (2) **Lua para el mundo y las órdenes; DLL solo para identificar el tren
  y para el catálogo de mandos** (como V4, pero en un hilo aparte) · (3) también órdenes por DLL.
- *Recomendación:* (2). Las órdenes por DLL, solo si R-02 dice que el Lua no basta (latencia).

### C.5 ¿Se acepta depender de la app del RailDriver?

- El plugin solo corre en los trenes cuyo script ha parcheado esa app (J27).
- Opciones: (1) **aceptarlo** · (2) que V5 parchee los scripts por su cuenta.
- *Respuesta (2026-12-12):* (1), [0005](decisiones/0005-app-del-raildriver.md).

---

## D. Arquitectura

### D.1 ¿Dónde vive V5?

- Opciones: (1) **carpeta `V5/` en este repo** (como TSW6 `V3/`) · (2) repo nuevo.
- *Recomendación:* (1): comparte historia, logs y datos con el oráculo.

### D.2 ¿Qué se reutiliza de TSW6 V3?

- TSW6 V3 ya resolvió núcleo puro, árbitro, mando por curva, simulador, panel, logs y replay
  ([LO_QUE_SABEMOS T3–T14](LO_QUE_SABEMOS.md#3-lo-que-enseñó-tsw6-v3-aplicable-aquí)).
- Opciones: (1) nada, solo las ideas · (2) **copiar y adaptar** los módulos independientes del
  juego (≈ 3 900 líneas + sus tests), dejando escrito de dónde vienen · (3) un paquete común que
  importen los dos proyectos.
- (3) ata los dos proyectos: un cambio para TSC puede romper TSW6. (1) repite trabajo ya probado.
- *Recomendación:* (2). Revisar en la Fase 6 si conviene (3) cuando los dos estén estables.

### D.3 ¿Lenguaje?

- Opciones: (1) **Python** para todo (núcleo, plugin I/O, panel), Lua solo en el plugin · (2) seguir
  con TS en el núcleo y Python en el borde (como V4).
- (1) quita el sidecar Node, el WebSocket en el bucle de control y la duplicación (P3), y permite
  copiar de TSW6 (D.2).
- *Recomendación:* (1). Herramientas como TSW6: `uv`, ruff, pyright, pytest, import-linter; y
  **`luac -p` de RailWorks** para el plugin (J3), más tests del plugin con un intérprete Lua 5.0 si
  se encuentra (R-02).

### D.4 ¿Pantalla?

- Opciones: (1) React como V4 · (2) **panel HTML solo de lectura servido por Python** (TSW6 V3, panel
  2: una pantalla que se escala a la ventana) · (3) solo consola.
- *Recomendación:* (2). Mandar y parar con teclas (F8) y ficheros, no con botones de la web.

### D.5 ¿Unidades y nombres?

- *Recomendación:* como TSW6 (E1): identificadores en español, todo en SI dentro del núcleo, y la
  única etapa que sabe de mph/km/h y de PSI/bar es la de normalizar.

---

## E. Física y frenado

### E.1 ¿Se aprende en vivo, como `brakeStats`?

- Opciones: (1) aprender en vivo y usarlo al momento (V4) · (2) **medir en el lab y en sesiones,
  generar `fisica.json` con una herramienta y revisarlo** · (3) las dos.
- Aprender en vivo hace que el comportamiento cambie entre sesiones sin que nadie lo vea
  (TSW6 E.1: «nunca decide solo»).
- *Recomendación:* (2). Un «learner» que propone cambios a `fisica.json` va a la Fase 7+.

### E.2 ¿Cómo entra la formación (doble unidad, mercancías)?

- *Recomendación:* `formaciones.json` por tren (como TSW6) y que el simulador lo pruebe con P10
  (350 doble). Ver R-07.

---

## F. Calidad y datos

### F.1 ¿Dónde se guardan los logs?

- Opciones: (1) en git · (2) **fuera de git** (`V5/datos/`, en `.gitignore`) con copia de seguridad,
  y solo los **episodios recortados** en git · (3) en la nube.
- *Recomendación:* (2), como TSW6 (`trenes/<id>/logs` fuera de git; episodios dentro).

### F.2 ¿CI?

- *Recomendación:* GitHub Actions en Windows y Linux (núcleo, simulador, episodios). `luac -p` solo
  en Windows local (no se puede subir el `luac.exe` del juego).

---

## G. Forma de trabajar

### G.1 ¿Cuánto tiempo hay por semana?

- Sirve para dimensionar las fases. Sin respuesta no bloquea.

### G.2 ¿Una sesión, un objetivo?

- *Recomendación:* sí, con la bitácora [SESIONES.md](SESIONES.md) y «empezar por aquí» al cerrar
  (TSW6). Las sesiones con juego se preparan antes (qué probar, qué captura sacar).
