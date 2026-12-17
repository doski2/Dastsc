# Ideas

Funciones futuras, sin compromiso. Se revisan al cerrar cada fase; las que se aprueban pasan al
[plan de trabajo](../PLAN_DE_TRABAJO.md) con su ADR.

| Idea | De dónde sale | Notas |
| --- | --- | --- |
| Tracción automática (acelerar y mantener) | V4 § 8.4 | `planThrottle`, `evaluateCruise`, aprendizaje de aceleración por muesca |
| Modo asistente (SUGGEST) y ARM | V4 | El núcleo ya calcula la orden; solo cambia si se manda |
| Conducción por horario | V4, TSW6 | Llegar a tiempo, no antes. **En parte hecho:** el freno según el retraso ([0008](../decisiones/0008-freno-segun-el-horario.md)); llegar justo a la hora necesita la tracción |
| Panel ETCS (DMI) | `docs/ETCS/INVESTIGACION_ETCS.md` | Velocímetro con curvas de supervisión; solo lectura |
| Mercancías y freno de aire separado | V4 `TIPOS_DE_FRENOS.md` | Propagación del aire en la tubería; BR189, Class 66 |
| AWS / TPWS / PZB / LZB como políticas | V4, TSW6 0012 | Una política por sistema, activada por `tren.json` |
| Asistente «tren nuevo» en un comando | R-03 | DLL + blueprint + sesión de lab → paquete |
| Learner que propone cambios a `fisica.json` | V4 `brakeStats`, TSW6 E.1 | Propone; el usuario acepta |
| Informe de sesión comparado con el HUD | TSW6 `herramientas.informe` | El informe ya existe (Fase 4, paso 2); falta la nota del juego y el error por parada según el HUD |
| Núcleo común TSC/TSW6 | PREGUNTAS D.2 | Revisar en la Fase 6 |
| Protección de cola | V4 `TAIL_PROTECTION_V6_README.md` | Entra en la v1 si R-06 dice que el juego no la hace |
