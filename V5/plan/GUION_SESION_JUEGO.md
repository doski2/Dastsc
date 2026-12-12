# Guion de la próxima sesión con juego

Preparado el 2026-12-12. Las pruebas 1, 2 y 3 ya están hechas ([SESIONES](SESIONES.md), sesiones 13 y
15; el freno de la P42DC, en [R-07](investigaciones/R-07-modelo-de-frenado.md)). Estas son las tres siguientes, de la más corta a la más larga: **cada una vale por
separado**, así que se puede parar después de cualquiera.

| Prueba | Tren y sitio | Tiempo | Qué responde |
| --- | --- | --- | --- |
| 3b | P42DC, conducción rápida en Washington–Baltimore | ~1 min | ¿Por qué calla el plugin con este tren? (R-02) |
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

## Prueba 3b — Por qué calla el plugin con la P42DC

- **Dónde:** como la prueba 3: conducción rápida, ruta Washington–Baltimore, «[WB] GE P42DC» con coches.

```powershell
Remove-Item "$plugins\NexusLab_paradas.txt" -ErrorAction SilentlyContinue   # aquí no hay servicio
uv run python -m nexus5.lab.captura --nota "P42DC, diagnóstico de la llave"  # Ctrl+C al acabar
```

**Qué hacer:** arranca la grabadora ya en cabina, deja el juego **sin pausa** un minuto y mueve un poco el
tren. La consola dirá «EL PLUGIN LLEVA … CALLADO»: aquí es lo esperado.

**Qué se comprueba**, en `$plugins\NexusLab_diag.txt` (queda también en la captura, eventos `diag`):

| Qué sale | Qué significa |
| --- | --- |
| Líneas con `jugador:1` y `llave:0` (o un fallo, `llave_ok:0`) | Era la llave: hay que elegir el vehículo que escribe de otra forma |
| Solo líneas con `jugador:0` | El juego no trata a esa loco como la del jugador |
| No existe el fichero | No es la llave: el juego no llama a `getdata()` o no deja escribir |
| La consola da ciclos | Esta vez la llave ha llegado: comparar con la captura de la prueba 3 |

**En las pruebas 4 y 5 hace falta el plugin**, porque la posición sale de él. Antes de mover el tren, la
consola tiene que dar unos 10 ciclos/s. Si no, para y mira «Si algo falla».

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
uv run python -m nexus5.lab.historia_freno datos\lab\<captura>.jsonl
uv run python -m nexus5.lab.itinerario $acela --captura datos\lab\<captura>.jsonl
uv run python -m nexus5.lab.itinerario $nieve --captura datos\lab\<captura>.jsonl
```

Después, copiar las capturas a `Z:` ([mantenimiento](../docs/mantenimiento.md) § 2).

Los cambios de plugin valen al cargar un escenario nuevo. Las capturas quedan en `datos\lab\`.

## Si algo falla

- **No se crea `NexusLab_ciclo.txt`:** mira que la app del RailDriver esté abierta, y vuelve a cargar
  el escenario.
- **«EL PLUGIN LLEVA … CALLADO»:** en pausa es normal. Con el juego en marcha, la captura sigue con la
  DLL: vale para medir el freno, pero no da posición ni carteles.
- **La palanca no responde:** repite `-Modo lab`, que borra las órdenes viejas de V4.
- **El Acela o la P42DC no frenan:** palanca a 0, espera a que suba la tubería y frena de nuevo. Si no
  hay sitio, emergencia.
