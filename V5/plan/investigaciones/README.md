# Investigaciones

Preguntas técnicas que necesitan medir, leer o probar en el juego antes de decidir. Cada una dice
qué se sabe (FACT / INFERENCE / UNKNOWN), qué hay que medir y qué sale de ella.

| ID | Tema | Estado | Fase | Necesita juego |
| --- | --- | --- | --- | --- |
| [R-01](R-01-distancia-a-la-parada.md) | Distancia a la parada sin OCR | abierta | L | sí |
| [R-02](R-02-contrato-plugin-lua.md) | Lua 5.0: frecuencia, `os.rename`, orden con eco | abierta | L | sí |
| [R-03](R-03-catalogo-de-mandos-y-muescas.md) | Mandos y muescas desde DLL y blueprints | abierta | L | en parte |
| [R-04](R-04-signo-del-gradiente.md) | Signo del gradiente sin botón | abierta | L | sí |
| [R-05](R-05-calidad-del-oraculo-v4.md) | Cuánto vale V4 como oráculo | cerrada | 0–2 | no |
| [R-06](R-06-carteles-y-senales.md) | Cuántos carteles y señales se ven | abierta | L | sí |
| [R-07](R-07-modelo-de-frenado.md) | Modelo de frenado y formación | abierta | L–3 | sí |
| [R-08](R-08-sistemas-de-seguridad.md) | Seguridad en la v1 | abierta | 1–4 | en parte |
| [R-09](R-09-que-escenario-esta-cargado.md) | Qué escenario está cargado | hecho; falta probarlo en el juego | 1–4 | en parte |

## Lo que se puede adelantar sin juego

- R-05 entero (logs y `brake_events.json`).
- R-03: herramienta `blueprint` con `serz.exe` sobre los `.bin` instalados.
- R-01 punto 4 (origen de `scenarios.db`) y la lectura de escenarios con `serz.exe`.
- R-02 punto 6 (intérprete Lua 5.0 para tests).
