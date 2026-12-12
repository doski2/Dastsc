# 0005 — V5 depende de la app del RailDriver para ejecutar el plugin

- **Estado:** Aceptada
- **Fecha:** 2026-12-12
- **Pregunta de origen:** PREGUNTAS § C.5
- **Investigaciones relacionadas:** R-02

## Contexto

- FACT (J27): el juego no tiene un «plugin global». La app *TSClassic Raildriver and Joystick
  Interface* (V3.3.0.9) cambia el script de cada locomotora por uno que carga
  `Railworks_GetData_Script.lua` y llama a `getdata()`.
- FACT: el plugin solo corre en los trenes parcheados: 206 scripts el 2026-12-12, entre ellos los de
  la 323, el Acela y el ICE T.
- FACT: V4 ya depende de la misma app.

## Opciones consideradas

1. **Aceptar la dependencia.** Ya funciona y no cuesta nada. Si la app cambia o un tren no está
   parcheado, no hay datos.
2. **Que V5 parchee los scripts.** Quita la dependencia, pero obliga a modificar ficheros del juego,
   a deshacerlo bien y a repetirlo tras cada actualización.

## Decisión

**Opción 1**, aceptada por el usuario el 2026-12-12.

## Consecuencias

- La app tiene que estar instalada, y el tren, parcheado por ella. V5 no modifica scripts del juego.
- V5 debe avisar con claridad si el plugin no escribe, en vez de quedarse esperando.
- Las herramientas que usan `FullEngineData` (`fichas_app`, `funciones`, `herramientas.tren`) también
  dependen de la app.
- Se revisa si la app deja de funcionar, o si hace falta un tren que ella no pueda parchear.
