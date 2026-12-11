# 0002 — Empezar por el plugin Lua (laboratorio) y su contrato

- **Estado:** Aceptada (2026-12-11, usuario: «ok a todas las preguntas»; [0003](0003-cierre-de-la-fase-0.md))
- **Fecha:** 2026-12-11
- **Pregunta de origen:** PREGUNTAS § C.1
- **Investigaciones relacionadas:** R-01, R-02, R-03, R-04, R-06

## Contexto

- FACT: todo lo que V5 puede decidir depende de lo que el plugin lea y de cómo lleguen las órdenes.
- FACT: lo que más falló en V4 está en ese borde: la distancia a la parada (J9), la escritura no
  atómica (J11), los mandos huérfanos y repetidos (P4, P5), y un refactor del Lua que dejó sin
  telemetría (J2).
- FACT: en TSW6 V3, empezar por el mod (su 0002) y hacer antes un laboratorio (Fase L) cambió dos
  decisiones de arquitectura (0005, 0006) antes de escribir el núcleo.
- FACT: ahora se puede comprobar la sintaxis del Lua sin abrir el juego (`luac -p`, J3).

## Opciones consideradas

1. **Empezar por el núcleo** con los datos de V4. Rápido, pero se diseñaría sobre una distancia a
   la parada que no sabemos sacar bien.
2. **Empezar por el plugin de laboratorio (propuesta).** Un plugin que lee todo lo posible y prueba
   órdenes con eco, más herramientas sin juego (DLL, `serz`) y un panel de datos. Con lo medido se
   escribe el contrato 5.0.

## Decisión

**Aceptada (2026-12-11): opción 2.**

## Consecuencias

- La primera semana se juega para medir, no para conducir.
- El plugin de V5 va en su propia carpeta de intercambio y no sustituye al de V4 hasta la Fase 6;
  hay que poder instalar y quitar cada uno con un script.
- `luac -p` pasa a ser obligatorio antes de copiar el plugin al juego.
