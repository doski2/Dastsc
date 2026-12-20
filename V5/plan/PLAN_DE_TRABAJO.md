# Plan de trabajo

Borrador (2026-12-11). Las fases se aprueban una a una; cada fase tiene **entregables** y
**criterios de salida** medibles. Ninguna empieza sin que la anterior cumpla los suyos.

Todo vive en **`V5/`** (PREGUNTAS § D.1). Las rutas de este plan son relativas a `V5/`.

El orden aprovecha lo aprendido en TSW6 V3: el laboratorio antes que la arquitectura, el simulador
antes que el juego, y **el juego antes que el segundo tren**.

```text
Fase 0  Debate y decisiones (A, B, C)                    cerrada
Fase L  Laboratorio: plugin de lab, herramientas, panel de datos   cerrada
Fase 1  Arquitectura escrita (estructura, contrato, arquitectura)   ✔ 2026-12-12
Fase 2  Cimientos (repo, CI, plugin mínimo, arnés de V4)   ✔ 2026-12-12
Fase 3  Núcleo + Class 323 en el simulador                 ✔ 2026-12-12
Fase 4  Juego real con la 323 (mirar → mandar → jugador → panel)   en marcha
Fase 5  Segundo tren (freno separado) sin tocar el núcleo
Fase 6  Retirada de V4
Fase 7+ Ampliaciones
```

---

## Fase 0 — Debate y decisiones

- **Entregables:** respuestas a [PREGUNTAS](PREGUNTAS.md) § A, B y C; ADR `Aceptada` para 0001 y
  0002; las investigaciones de la Fase L priorizadas.
- **Antes de la Fase L, si se acepta C.3:** en V4, rotación de logs a 200 (o archivo), tests sin
  escribir en `brake_events.json` y las frenadas de prueba apartadas. Es un arreglo pequeño y deja
  de perder episodios.
- **Salida:** sabemos qué hace la v1, con qué tren, cómo se mide, y qué hay que medir en el lab.

## Fase L — Laboratorio

Lo que no se sabe (R-01…R-04, R-06) se mide aquí, en el juego, antes de escribir la arquitectura.
Con lo que salga se revisan las preguntas C y D.

1. **Plugin de laboratorio** `plugin/lab/NexusLab.lua` (Lua 5.0, comprobado con `luac -p`):
   - Escribe un JSON por ciclo con número de ciclo (`seq`), tiempo del juego y **todo** lo que lea
     (posición `NX/NY/NZ` y `FarX/Z`, `GetNextStation` completo, hasta N carteles y N señales,
     gradiente, masa, presiones, mandos conocidos), a un fichero temporal y, si existe `os.rename`,
     renombrado (R-02).
   - Mide su propia frecuencia (frames por ciclo, ms del ciclo).
   - Prueba de órdenes: aplica una orden con `seq` y la devuelve en el ciclo siguiente (eco); mide
     la latencia orden → palanca → presión.
   - Se instala y desinstala con un script (copia, quita, comprueba que no queda nada en `plugins\`).
2. **Herramientas sin juego** (Python):
   - `catalogo_dll`: vuelca `GetLocoName`, `GetControllerList` y mínimos/máximos de la cabina (R-03).
   - `escenario`: con `serz.exe`, lee un escenario y saca paradas, andenes y posiciones; compara
     con `scenarios.db` (R-01).
   - `blueprint`: con `serz.exe`, lee el blueprint del tren y busca muescas y rangos de sus mandos
     (R-03).
   - `frenadas_v4`: limpia y resume `brake_events.json` por tren, muesca y banda (R-05, R-07).
3. **Panel de datos** (HTML local, solo lectura): series del lab por ciclo, para que el usuario mire
   y Claude lea los mismos ficheros («cuatro ojos ven más que dos», TSW6).
4. **Sesiones de lab** con la 323 en Cross City (y una con el Acela en Washington–Baltimore):
   - distancia a la parada por cada vía de R-01 frente al HUD, en 5 paradas;
   - un tramo con cadena de carteles (R-06);
   - subida y bajada con tracción a 0 para el gradiente (R-04);
   - frenadas a B1, B2 y B3 desde 3 velocidades (R-07).
- **Salida:** R-01, R-02, R-03 y R-04 cerradas con datos; se sabe de dónde sale la distancia a la
  parada y cómo será el contrato.

**Estado (2026-12-11):** los puntos 1, 2 y 3 están hechos y probados sin juego (ver
[SESIONES](SESIONES.md) y [V5/README](../README.md#laboratorio-fase-l)). Hay dos cambios sobre lo
escrito arriba:

- El ciclo no es JSON. Son líneas `clave:valor|…` (contrato `lab-1`) que terminan en `simt:`, así
  Python sabe si la línea está completa. La captura sí guarda JSONL.
- `catalogo_dll` se llama `dll`, y el panel también sirve `/estado` en JSON.

**Cerrada el 2026-12-12** ([0006](decisiones/0006-cierre-de-la-fase-l.md)), con cinco pruebas con juego hechas.
Lo que queda por medir está en SESIONES.

## Fase 1 — Arquitectura escrita

Tres documentos, como en TSW6, que el usuario aprueba antes de escribir código:

1. `docs/estructura.md`: árbol de carpetas, `trenes/<id>/` (`tren.json`, `campos.json`,
   `muescas.json`, `fisica.json`, `formaciones.json`), `rutas/<id>/` (paradas y andenes si R-01 lo
   pide), capas de configuración y esquemas.
2. `docs/contrato-plugin.md`: contrato **5.0** con el plugin: saludo, catálogo, ciclo, orden con
   `seq` y caducidad, eco, fallos (pausa, menú, cambio de cabina, escenario nuevo).
3. `docs/arquitectura.md`: capas, una vuelta del bucle, tipos (`Lectura`, `Medidas`, `EstadoMundo`,
   `Objetivo`, `Propuesta`, `Decision`, `Orden`, `Traza`), árbitro, mando, simulador.
**Estado (2026-12-12):** los tres, aprobados ([0007](decisiones/0007-seguridad-y-cesion.md)).

- **Salida:** se puede explicar en papel cómo entrarían el Acela (freno separado y dinámico) y el
  AWS sin tocar el núcleo.

## Fase 2 — Cimientos

- **Entregables:** `pyproject.toml` con `uv`, ruff, pyright, pytest, import-linter; CI en verde
  (Linux y Windows); `luac -p` en un test local; plugin mínimo `plugin/NexusV5.lua` (ciclo + orden
  + eco) en su propia carpeta de intercambio, sin tocar el de V4; **arnés de V4**: normalizador de
  sus logs y de `brake_events.json`, **línea base** (métricas de A.3 sacadas de lo que haya) y
  **episodios** recortados como fixtures.
- Si D.2 se acepta: copiar y adaptar de TSW6 V3 `nucleo`, `politicas`, `mando`, `simulador`,
  `config` y `panel`, con su procedencia anotada en cada módulo.
- **Salida:** CI verde; humo en el juego (saludo + 30 s de ciclos + una orden con eco); línea base
  calculada.

- **Cerrada el 2026-12-12.** CI verde, humo en las dos cabinas de la 323 y línea base calculada (R-05).
  De TSW6 V3 se ha adaptado `config`; `nucleo`, `politicas`, `mando` y `simulador` entran en la Fase 3, y
  `panel`, en la 4.

## Fase 3 — Núcleo + Class 323 en el simulador

- **Entregables:** mundo (con pausa y calidad de datos), políticas **cartel**, **cadena de
  carteles** (sale sola con el árbitro), **señal** y **andén**; árbitro por deceleración necesaria;
  mando por curva con `muescas.json`; paquete `trenes/class323/`; **simulador** con `fisica.json`
  medida; episodios de V4 como tests.
- **Salida:** en el simulador, la 323 cumple A.3 y **iguala o mejora la línea base de V4**
  en lo que se puede comparar, la suavidad (R-05);
  cobertura del núcleo ≥ 90 %.
- **Cumplida el 2026-12-12** (sesiones 26 a 28 de la [bitácora](SESIONES.md)).

## Fase 4 — Juego real con la 323

Por pasos, cada uno con su prueba en el juego (TSW6 Fase 5):

1. **Solo mirando**: el bucle real escribe los dos logs y dice qué habría hecho; conduce el usuario. **Hecho** (2026-12-13).
2. **Informe y replay** de una sesión (paradas, carteles, contrafactual con el simulador). **Hecho** (2026-12-13).
3. **Mandar el freno**, con fichero `PARAR` / Ctrl+C para parar. Probado en el juego (2026-12-13). La tecla F11 se quitó (sesión 39).
4. **El jugador toma la palanca**: V5 cede y vuelve; emergencia, AWS y DSD según R-08. Hecho (sesión 35); en el juego cedió bien cada vez que se le tomó la palanca (sesiones 38 y 41). Una frenada del propio tren (puertas), vista con la 377/2 (sesión 49). Falta ver una emergencia.
5. **Medir y ajustar**: el simulador se corrige con lo medido.
6. **Panel** en vivo, solo de lectura. Hecho (2026-12-13, sesión 36); al usuario le gusta (sesión 44).
7. **Sesiones de salida**: 10 sesiones reales con A.3 cumplido. Van 8 (sesión 53); las cuenta `nexus5.herramientas.salida class323`.
- **Salida:** A.3 en el juego en 10 sesiones.

## Fase 5 — Segundo tren sin tocar el núcleo

**Estado (2026-12-18):** adelantada por el usuario con la **Class 377/2** (freno combinado), que ya funciona: 4 de 4 paradas a ±2 m en su
primera sesión. Necesitó un cambio pequeño en `nucleo/mundo.py`, aceptado como excepción ([0009](decisiones/0009-freno-interno-por-muesca.md)). Sigue la Class 143, de
freno separado: ficha hecha, falta medirla en el juego (sesión 53). Después, el Acela.

- **Entregables:** paquete del Acela o del ICE T (B.1) generado con las herramientas de la Fase L,
  siguiendo la guía [tren-nuevo](../docs/tren-nuevo.md), escrita con lo aprendido en la Fase 4.
- **Salida:** A.3 en el simulador y en 5 sesiones reales con **cero cambios en `nucleo/`**. Si hace
  falta cambiarlo, se vuelve a la Fase 1 a corregir la abstracción.

## Fase 6 — Retirada de V4

- **Entregables:** V4 a `archive/` (o etiqueta git), documentación migrada según
  [documentacion/](documentacion/README.md), un solo lanzador `Iniciar_Nexus_V5.bat`.
- Revisar D.2 (¿paquete común con TSW6?).
- **Salida:** el repo contiene solo V5.

## Fase 7+ — Ampliaciones

Cada una con su ADR antes de empezar. Ver [ideas/](ideas/README.md).

| Ampliación | Depende de | Notas |
| --- | --- | --- |
| Tracción: acelerar hasta el límite y mantener | Fase 4 | Propuesta escrita: [0010](decisiones/0010-traccion.md) |
| Modo asistente (SUGGEST) y ARM | Fase 4 | El núcleo ya calcula la orden |
| Conducción por horario | Tracción | `scenarios.db` / escenario (R-01). El freno según el retraso ya está ([0008](decisiones/0008-freno-segun-el-horario.md)) |
| Freno separado y dinámico, mercancías | Fase 5 | BR189, Class 66: propagación del aire |
| Seguridad por región | R-08 | AWS/TPWS, PZB/LZB, ETCS como políticas |
| Asistente para añadir trenes | Fase 5 | Herramientas de R-03 en un solo comando |
| Panel ETCS (DMI) | Panel | `docs/ETCS/INVESTIGACION_ETCS.md` |
| Learner que propone `fisica.json` | Fase 4 | Nunca decide solo (E.1) |

## Mantenimiento a largo plazo (reglas permanentes, propuestas)

1. Todo cambio pasa CI (lint, tipos, tests, episodios) y `luac -p` si toca el plugin.
2. Toda regla de conducción tiene test y, si cambia comportamiento, ADR.
3. Un tren nuevo no puede cambiar `nucleo/`. Única excepción hasta ahora: la [0009](decisiones/0009-freno-interno-por-muesca.md).
4. El contrato con el plugin tiene versión; Python rechaza versiones incompatibles con un mensaje claro.
5. Los tests nunca escriben en datos reales (P11).
6. Revisión trimestral: ideas, deuda, dependencias, cambios del juego.
