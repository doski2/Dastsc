# R-06 — Cuántos carteles y señales se ven por delante

- **Estado:** abierta (2026-12-11)
- **Relacionadas:** LO_QUE_SABEMOS J7, J8, P6; V4 P1.1 (cadena 90→75→25 en la WCML)

## Qué se sabe

- FACT: V4 saca 2 carteles con `GetNextSpeedLimit` en bucle y una señal con
  `GetNextRestrictiveSignal`. Con una señal en rojo, el cartel devuelve una velocidad imposible.
- FACT: V4 protege la cola del tren calculándola en el frontend (`tailProtection`): el límite no
  sube hasta que la cola pasa el cartel.

## Qué hay que medir

1. Hasta cuántos carteles (y a qué distancia) se pueden pedir por ciclo sin coste notable (N = 2, 5, 10).
2. ¿`GetNextRestrictiveSignal` acepta una distancia mínima para ver la señal siguiente? ¿Qué
   significan los estados «pro» en UK, en EE. UU. (Acela) y en Alemania?
3. Qué devuelve `GetNextSpeedLimit` con el tipo (vía / señal) y si el tipo 2 de señal da el
   límite que impone el aspecto.
4. Si `GetCurrentSpeedLimit(1)` ya tiene en cuenta la cola (comparar con `TrainLength`).

## Salida

Lista de objetivos (cartel, señal, andén) con distancia y velocidad en el contrato, y la política
de cola (cuándo subir el límite) en el núcleo con su test.
