# Guion de la próxima sesión con juego

Preparado el 2026-12-12. Las pruebas 1 y 2 de ese día ya están hechas ([SESIONES](SESIONES.md),
sesión 13). Estas son las tres siguientes, de la más corta a la más larga: **cada una vale por
separado**, así que se puede parar después de cualquiera.

| Prueba | Tren y sitio | Tiempo | Qué responde |
| --- | --- | --- | --- |
| 3 | P42DC, conducción rápida en Washington–Baltimore | ~10 min | ¿Se suelta el freno más allá de «Suppression»? (R-07) |
| 4 | Acela, Baltimore → BWI | ~15 min | Parada buena con otro tren (ADR 0004) y 0,6 directo (R-07) |
| 5 | 323 **sencilla**, New Street → New Street 08A | ~45 min | Andén más corto que el tren (R-01) y una unidad frente a dos (R-07) |

Los escenarios de las pruebas 4 y 5 se han recorrido en seco con `nexus5.lab.ensayo` y hay camino
entre todas las paradas con marcador. Conduces tú, sin autopiloto; NexusLab solo graba.

Todo en PowerShell, desde `V5/`. La app del RailDriver tiene que estar abierta, como siempre (J27).

## Antes de abrir el juego

```powershell
powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo lab
$plugins = "C:\Program Files (x86)\Steam\steamapps\common\RailWorks\plugins"
$rutas = "C:\Program Files (x86)\Steam\steamapps\common\RailWorks\Content\Routes"
$acela = "$rutas\00000097-0000-0000-0000-000000002021\Scenarios\590dc3c0-48e2-4da2-be42-3b502e9400e2"
$nieve = "$rutas\00000098-0000-0000-0000-000000002021\Scenarios\f3b59899-6fff-44d7-9f0b-053789dde703"
```

Si cierras la ventana de PowerShell, hay que repetir las cuatro últimas líneas. En cada prueba, el
primer comando va **antes** de cargar el escenario, y el segundo, ya en cabina.

## Prueba 3 — El freno de la P42DC

- **Dónde:** conducción rápida (Quick Drive), ruta Washington–Baltimore, locomotora «[WB] GE P42DC».
  Vale cualquier composición; mejor una con coches («Empire Builder» o «Silver Star»). Con buen
  tiempo y desde cualquier estación.

```powershell
Remove-Item "$plugins\NexusLab_paradas.txt" -ErrorAction SilentlyContinue   # aquí no hay servicio
uv run python -m nexus5.lab.captura --nota "P42DC, freno"                   # Ctrl+C al acabar
```

**Qué hacer**, con vía libre y lejos de estaciones, a unas 40 mph y con la tracción a 0. La palanca
es la del freno de tren (`TrainBrakeControl`, de 0 a 1). No hace falta clavar el valor: la captura
guarda el que sea.

1. **Aflojar a medias:** 0 → 0,5 durante 10 segundos → 0,3 durante 10 segundos → 0. Espera en 0 hasta que
   la tubería deje de subir.
2. **Más allá de «Suppression»:** vuelve a 40 mph. 0 → 0,75 durante 10 segundos → **0,9** durante 10 segundos → 0.
   Espera otra vez a que cargue.
3. Para el tren con 0,5 y corta la captura.

Zonas de la palanca: 0–0,16 suelta · 0,17–0,72 gradual · 0,73–0,83 «Suppression» · 0,84–0,95
«ContinuousService» · desde 0,96, emergencia.

**Qué se comprueba:** si en el paso 2 el cilindro cae al pasar de 0,75 a 0,9, como en el Acela. La
respuesta vale en principio para los 21 vehículos con esa forma.

## Prueba 4 — Parada buena del Acela

- **Escenario:** «5. Frozen in Place» (Acela Express #2167, sale de Baltimore Penn a las 19:18). Es de
  invierno: frena con tiempo.
- **Cuánto:** hasta **BWI Airport Track 3** (19:31, andén de 324 m). Después de esa parada se puede cortar.

```powershell
uv run python -m nexus5.lab.escenario $acela --lab
uv run python -m nexus5.lab.captura --nota "Acela, 2167, BWI"            # Ctrl+C al acabar
```

**Qué hacer:**
1. Frena solo con `VirtualBrake` a **0,2 y 0,4**. No pases de 0,4 a 0,6: suelta el freno. 0,8 es «Handle
   Off», que ni frena ni recarga. Para volver a frenar, pon 0 hasta que la tubería llegue a 72,5 psi.
2. A mitad de camino, con vía libre y la tubería a 72,5: de 0 **directo a 0,6** durante 10 segundos, y
   otra vez a 0 hasta que cargue. Hazlo lejos de BWI.
3. En **BWI**, para con la punta **unos 5 metros antes del final del andén**, abre puertas y espera a
   que cierren. Mira desde fuera cuántos metros sobran o faltan y apúntalo.

**Qué se comprueba:** δ y margen con el Acela en una parada buena; si sus puertas avisan igual que las
de la 323 (J34); si 0,6 desde suelto frena más que 0,4.

## Prueba 5 — 323 sencilla y New Street 08A

- **Escenario:** «5. [323] Snow Joke» (2R73, sale de New Street 12B a las 18:16). Una sola unidad. Va a
  Barnt Green, cambia de sentido y vuelve. También es con nieve.
- **Cuánto:** entero, hasta **New Street 08A** (18:59). El marcador de ese andén mide 51 m, menos que el
  tren.

```powershell
uv run python -m nexus5.lab.escenario $nieve --lab
uv run python -m nexus5.lab.captura --nota "323 sencilla, 2R73"          # Ctrl+C al acabar
```

**Qué hacer:**
1. Para con la punta unos 5 m antes del final en cada andén y espera a que cierren las puertas.
2. En Barnt Green cambias de cabina. **No cortes la captura:** interesa ver qué pasa con la posición,
   el signo de la pendiente y los mandos en la otra cabina.
3. Alguna frenada limpia en B1, B2 y B3 desde unas 50 mph, sin mover la palanca durante 10 segundos.
4. **New Street 08A:** para donde te pida el juego. Apunta si da la parada por buena y qué coches abren.

**Qué se comprueba:** qué regla vale cuando el tren no cabe; la otra cabina (J33); si una unidad frena
igual que dos (R-07).

## Al terminar

```powershell
powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo v4
uv run python -m nexus5.lab.resumen datos\lab\<captura>.jsonl
uv run python -m nexus5.lab.itinerario $acela --captura datos\lab\<captura>.jsonl
uv run python -m nexus5.lab.itinerario $nieve --captura datos\lab\<captura>.jsonl
```

Después, copiar las capturas a `Z:` ([mantenimiento](../docs/mantenimiento.md) § 2).

Los cambios de plugin valen al cargar un escenario nuevo. Las capturas quedan en `datos\lab\`.

## Si algo falla

- **No se crea `NexusLab_ciclo.txt`:** mira que la app del RailDriver esté abierta, y vuelve a cargar
  el escenario.
- **La palanca no responde:** repite `-Modo lab`, que borra las órdenes viejas de V4.
- **El Acela o la P42DC no frenan:** palanca a 0, espera a que suba la tubería y frena de nuevo. Si no
  hay sitio, emergencia.
