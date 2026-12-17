# R-06 — Cuántos carteles y señales se ven por delante

- **Estado:** resuelta para la 323 (contrato 5.0); abierta por su «Falta»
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

## Resultados con las capturas (2026-12-12, sin juego)

Cinco capturas con unos 58 000 ciclos: tres de la 323 (144,2 m) y dos del Acela (204,7 m).

**El límite vigente ya protege la cola (punto 4).** `GetCurrentSpeedLimit(1)` da el límite de vía que vale para
el tren entero:

| Cambio | Cuándo cambia, desde que el cartel deja de estar delante |
|---|---|
| A menos velocidad | 0,2–2,9 m: en el ciclo siguiente |
| A más velocidad | 143,5–145,5 m en la 323; 204,7–208,1 m en el Acela: la longitud del tren |

- FACT: se cumple en los 39 cambios que se pueden emparejar con su cartel. V5 no tiene que calcular la cola,
  como hacía V4 (`tailProtection`).
- INFERENCE: la distancia a un cartel se mide desde la punta del tren, y no desde el centro del primer
  coche como `NX/NZ`: si no, la subida llegaría unos 10–12 m antes o después.

**Carteles (puntos 1 y 3):**
- FACT: 5 carteles y 4 señales por ciclo caben en 1 ms. Alcance: 10 km como mucho.
- FACT: en Cross City casi todos los límites salen **dos veces**, con tipo 1 y con tipo 2, a 0–2 m uno de
  otro en la mayoría de los ciclos, pero a veces a más de 100 m. Con 5 por ciclo se ven entonces 2 o 3 límites.
- Tipos, según [railworks-tstl](https://github.com/YoRyan/railworks-tstl-template): 1 = vía, sin cartel;
  2 = cartel; 3 = señal. FACT: el 3 solo sale en Washington–Baltimore, con 15, 45 y 80 mph, o con el float
  máximo («sin límite»).
- FACT: el límite de señal vigente (`lim_senal`) ha llegado a ser menor que el de vía (80 frente a 110 y 125
  mph): hay que respetar el menor de los dos.

**Señales (punto 2):**
- FACT: `GetNextRestrictiveSignal` acepta distancia mínima, y en bucle da las siguientes. «No hay más» es
  −1 en el primer valor.
- Estados, según la misma fuente: básico 0 libre, 1 aviso, 2 rojo; «pro» 1 amarillo, 2 doble amarillo, 3 rojo,
  10 y 11 destellos. En las capturas de la 323 cuadran entre sí (rojo = 2 y 3). En las del Acela el «pro» no
  es fiable: con aviso básico sale −1, 0, 1 y 3.

**Falta:** ver el límite de señal en rutas con señales de velocidad (Alemania); cuántos carteles hacen falta
en la WCML, donde salen repetidos.

## Salida

Lista de objetivos (cartel, señal, andén) con distancia y velocidad en el contrato, y la política
de cola (cuándo subir el límite) en el núcleo con su test.
