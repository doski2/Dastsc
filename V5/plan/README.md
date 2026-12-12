# Planificación de Nexus V5

Esta carpeta es el punto de partida para **diseñar desde cero** la próxima base del proyecto. Aquí se
debate, se investiga y se decide. De momento solo hay código de laboratorio. Sigue el mismo método que funcionó en TSW6 V3 (`C:\Users\doski\TSW6\V3\plan\`).

> Estado: **Fase 4, lo siguiente** (Fases L, 1, 2 y 3 cerradas el 2026-12-12). Nada está decidido salvo lo que figure como
> `Aceptada` en [decisiones/](decisiones/).
>
> **Dónde vive:** carpeta `V5/` de este repo (PREGUNTAS § D.1). Las rutas `src/`, `docs/`, `plugin/`
> de estos documentos son relativas a `V5/`.

## Cómo está organizado

| Carpeta / archivo | Para qué sirve | Cuándo cambia |
| --- | --- | --- |
| [LO_QUE_SABEMOS.md](LO_QUE_SABEMOS.md) | **Empezar aquí.** Todo lo que ya sabemos de TSC, de V4 y de TSW6 V3, con su evidencia | Al cerrar una investigación |
| [PREGUNTAS.md](PREGUNTAS.md) | Preguntas abiertas, con opciones y recomendación | Se responden; luego pasan a decisiones |
| [decisiones/](decisiones/) | Registro de decisiones (ADR): una decisión = un archivo numerado | Al cerrar una pregunta |
| [investigaciones/](investigaciones/) | Lo que hay que medir, leer o probar en el juego antes de decidir | Al abrir o cerrar una investigación |
| [ideas/](ideas/) | Funciones futuras, sin compromiso | Cuando surja algo |
| [documentacion/](documentacion/) | Qué documentación tendrá V5 y qué se migra de `docs/` | Al cerrar la arquitectura |
| [PLAN_DE_TRABAJO.md](PLAN_DE_TRABAJO.md) | Fases, entregables y criterios de salida | Al aprobar cada fase |
| [deuda.md](deuda.md) | Atajos pendientes de arreglar | Al crear o pagar una deuda |
| [SESIONES.md](SESIONES.md) | Bitácora: qué se hizo y por dónde seguir. Las antiguas, en [sesiones/](sesiones/) | Al cerrar cada sesión |
| [GUION_SESION_JUEGO.md](GUION_SESION_JUEGO.md) | Las próximas pruebas con juego, paso a paso | Al preparar o hacer una prueba |

## Principios de partida (propuestos, a debatir)

Los cinco de TSW6 V3, que allí funcionaron, más tres que salen de V4:

1. **Desde cero, pero con oráculo.** V4 es la referencia: V5 se juzga por **resultados** (dónde
   para, si pasa un cartel por encima, cuánto frena) en las mismas situaciones, no por decidir
   igual tick a tick (lección de TSW6, su ADR 0008).
2. **El tren es un dato, no un `if`.** Un tren nuevo = una carpeta `trenes/<id>/` con JSON
   **generados por herramientas** (RailDriver + blueprints), no 107 perfiles escritos a mano.
3. **Núcleo puro, bordes sucios.** La lógica de decisión no sabe de Windows, ficheros, ctypes ni
   WebSocket. Se prueba en CI y con un simulador.
4. **Cada decisión es reproducible.** Todo ciclo se graba y se puede volver a ejecutar con el mismo
   resultado.
5. **Un solo hogar para cada cosa.** Una fuente de verdad por concepto.
6. **Un solo proceso decide.** En V4 la decisión de AUTO vive en dos sitios (navegador y backend
   con un sidecar Node). En V5, un único bucle; la pantalla solo mira.
7. **Un mando huérfano no puede hacer nada.** Las órdenes caducan solas (llevan número y tiempo
   del juego): se acaba la familia de fallos de `SendCommand.txt` y el `.flag` huérfanos.
8. **No se pierde ningún log.** V4 solo guarda los 5 últimos; sin logs no hay oráculo ni episodios.

## Cómo debatimos

1. Lee [LO_QUE_SABEMOS.md](LO_QUE_SABEMOS.md) y después [PREGUNTAS.md](PREGUNTAS.md). Vale contestar
   a medias o «no lo sé»: eso abre una investigación.
2. Cada pregunta cerrada se convierte en un ADR en `decisiones/` con estado `Aceptada`.
3. Con las secciones A, B y C cerradas se hace la **Fase L** (laboratorio) y, con sus datos, se
   escriben el contrato con el plugin y la arquitectura (Fase 1).
