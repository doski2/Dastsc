# Planificación de Nexus V5

Aquí se debate, se investiga, se decide y se lleva la bitácora de V5, la base nueva del proyecto. Sigue el mismo método
que funcionó en TSW6 V3 (`C:\Users\doski\TSW6\V3\plan\`).

> Estado: **Fase 4 en marcha**: V5 lleva en el juego el freno de la 323 y, desde el 2026-12-18, el de la 377/2 (Fases 0, L, 1, 2 y 3 cerradas el 2026-12-12).
> Nada está decidido salvo lo que figure como `Aceptada` en [decisiones/](decisiones/). Cómo está hecho V5 está en
> [docs/](../docs/).
>
> **Para retomar el trabajo: [SESIONES.md](SESIONES.md) § «Siguiente».**
>
> **Dónde vive:** carpeta `V5/` de este repo (PREGUNTAS § D.1). Las rutas `src/`, `docs/`, `plugin/`
> de estos documentos son relativas a `V5/`.

## Cómo está organizado

| Carpeta / archivo | Para qué sirve | Cuándo cambia |
| --- | --- | --- |
| [SESIONES.md](SESIONES.md) | **Empezar aquí.** Bitácora: qué se hizo y por dónde seguir. Las antiguas, en [sesiones/](sesiones/) | Al cerrar cada sesión |
| [LO_QUE_SABEMOS.md](LO_QUE_SABEMOS.md) | Todo lo que ya sabemos de TSC, de V4 y de TSW6 V3, con su evidencia | Al cerrar una investigación |
| [PREGUNTAS.md](PREGUNTAS.md) | Las preguntas de la Fase 0 (A–G), con opciones y recomendación; todas contestadas en [0003](decisiones/0003-cierre-de-la-fase-0.md) | Si se abre un debate nuevo de ese tamaño |
| [decisiones/](decisiones/) | Registro de decisiones (ADR): una decisión = un archivo numerado | Al cerrar una pregunta |
| [investigaciones/](investigaciones/) | Lo que hay que medir, leer o probar en el juego antes de decidir | Al abrir o cerrar una investigación |
| [ideas/](ideas/) | Funciones futuras, sin compromiso | Cuando surja algo |
| [documentacion/](documentacion/) | Qué documentación tiene y tendrá V5, y qué se migra de los `docs/` de V4 | Al escribir un documento nuevo |
| [PLAN_DE_TRABAJO.md](PLAN_DE_TRABAJO.md) | Fases, entregables y criterios de salida | Al aprobar cada fase |
| [deuda.md](deuda.md) | Atajos pendientes de arreglar | Al crear o pagar una deuda |
| [GUION_SESION_JUEGO.md](GUION_SESION_JUEGO.md) | Las pruebas de laboratorio (NexusLab) que quedan, paso a paso | Al preparar o hacer una prueba |

## Principios de partida

Se escribieron al empezar (Fase 0) y los aplica la arquitectura aprobada ([docs/arquitectura.md](../docs/arquitectura.md)).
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

## Cómo se trabaja

1. Cada sesión empieza por [SESIONES.md](SESIONES.md) § «Siguiente» y acaba anotando qué se hizo y por dónde seguir.
2. Lo que cambia cómo conduce V5 se pregunta al usuario y, aceptado, va a un ADR en `decisiones/` (o a una enmienda fechada).
3. Lo que no se sabe y hay que medir va a `investigaciones/`; lo medido, con su evidencia, a [LO_QUE_SABEMOS.md](LO_QUE_SABEMOS.md).
4. Las reglas de cada cambio y de cada sesión con juego están en [docs/mantenimiento.md](../docs/mantenimiento.md).

La Fase 0 se debatió con [PREGUNTAS.md](PREGUNTAS.md) (A–G, cerradas en [0003](decisiones/0003-cierre-de-la-fase-0.md)).
