# Investigaciones

Preguntas técnicas que necesitan medir, leer o probar en el juego antes de decidir. Cada una dice
qué se sabe (FACT / INFERENCE / UNKNOWN), qué hay que medir y qué sale de ella.

Las de la Fase L tienen resuelto lo que necesita la 323 ([0006](../decisiones/0006-cierre-de-la-fase-l.md)) y siguen
abiertas solo por sus flecos, que se miden mientras el usuario juega ([SESIONES](../SESIONES.md) § «Siguiente»).

| ID | Tema | Estado | Lo que falta |
| --- | --- | --- | --- |
| [R-01](R-01-distancia-a-la-parada.md) | Distancia a la parada sin OCR | resuelta para la 323 ([0004](../decisiones/0004-distancia-a-la-parada.md)); flecos | Andén más corto que el tren (New Street 08A) |
| [R-02](R-02-contrato-plugin-lua.md) | Lua 5.0: frecuencia, `os.rename`, orden con eco | resuelta para la 323 (contrato 5.0); flecos | `rename`, captura sin RailDriver. Entre muescas, ya medido (J48) |
| [R-03](R-03-catalogo-de-mandos-y-muescas.md) | Mandos y muescas desde DLL y blueprints | resuelta para la 323; flecos | `AWS` de la Class 350, emergencia del ICE T |
| [R-04](R-04-signo-del-gradiente.md) | Signo del gradiente sin botón | resuelta (J33); flecos | La otra cabina, como comprobación |
| [R-05](R-05-calidad-del-oraculo-v4.md) | Cuánto vale V4 como oráculo | cerrada | — |
| [R-06](R-06-carteles-y-senales.md) | Cuántos carteles y señales se ven | resuelta para la 323; flecos | Límite de señal en Alemania; carteles repetidos en la WCML |
| [R-07](R-07-modelo-de-frenado.md) | Modelo de frenado y formación | la 323 medida (`fisica.json`), sencilla y doble (J51), y la 377/2 (J52); abierta para la Fase 5 | Aflojar a medias (P42DC); mercancías |
| [R-08](R-08-sistemas-de-seguridad.md) | Seguridad en la v1 | decidida en [0007](../decisiones/0007-seguridad-y-cesion.md); flecos | En el juego: la emergencia y la frenada del propio tren en marcha (con las puertas, vista en la 377/2, J53) |
| [R-09](R-09-que-escenario-esta-cargado.md) | Qué escenario está cargado | hecha; probada en el juego (sesión 30) | Escenarios en `.ap`, partidas guardadas |
