# Nexus V5 — base nueva desde cero (Train Simulator Classic)

Aquí vivirá la versión nueva del proyecto, empezada desde cero con lo aprendido en Nexus V4 y en
TSW6 V3. Estado: **planificación** (borrador del 2026-12-11). Todavía no hay código.

- [plan/](plan/README.md): planificación. Se empieza por [plan/LO_QUE_SABEMOS.md](plan/LO_QUE_SABEMOS.md)
  y [plan/PREGUNTAS.md](plan/PREGUNTAS.md).
- V4 (`Dastsc-V4/`, `backend/`, `nexus-agent/`, `nexus-kernel/`, `lua/`) es el **oráculo**: V5 tiene
  que igualar o mejorar sus resultados en las mismas situaciones antes de sustituirlo
  ([decisión 0001](plan/decisiones/0001-desde-cero-con-v4-como-oraculo.md), propuesta).
- V4 sigue en la regla de «solo depurar»: queda congelado mientras V5 no lo alcance.

No importar nada de V4 desde el código de V5 (ni de TSW6 en tiempo de ejecución: lo que se reutilice
se copia y se adapta, ver [PREGUNTAS § D.2](plan/PREGUNTAS.md#d2-qué-se-reutiliza-de-tsw6-v3)).
