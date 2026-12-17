# Guion de la próxima sesión con juego

Preparado el 2026-12-12. Las pruebas 1 a 4 ya están hechas ([SESIONES](SESIONES.md), sesiones 13 y 15
a 17). Queda la 5, **sin fecha**: se hace cuando al usuario le apetezca jugar ese escenario. Hace falta antes
de que V5 pare sola en un andén más corto que el tren ([0006](decisiones/0006-cierre-de-la-fase-l.md)).

Es una prueba de **laboratorio** (NexusLab graba, V5 no conduce). Para jugar con V5 basta `Iniciar_Nexus_V5.bat`.

| Prueba | Tren y sitio | Tiempo | Qué responde |
| --- | --- | --- | --- |
| 5 | 323 **sencilla**, New Street → New Street 08A | ~45 min | Andén más corto que el tren (R-01). Una unidad frente a dos ya está (J51) |

El escenario se ha recorrido en seco con `nexus5.lab.ensayo` y hay camino
entre todas las paradas con marcador. Conduces tú, sin autopiloto; NexusLab solo graba.

Todo en PowerShell, desde `V5/`. La app del RailDriver tiene que estar abierta, como siempre (J27).

## Antes de abrir el juego

```powershell
powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo lab
$plugins = "C:\Program Files (x86)\Steam\steamapps\common\RailWorks\plugins"
$rutas = "C:\Program Files (x86)\Steam\steamapps\common\RailWorks\Content\Routes"
$nieve = "$rutas\00000098-0000-0000-0000-000000002021\Scenarios\f3b59899-6fff-44d7-9f0b-053789dde703"
```

Si cierras la ventana de PowerShell, hay que repetir las tres últimas líneas. El
primer comando va **antes** de cargar el escenario, y el segundo, ya en cabina.

**Hace falta el plugin**, porque la posición sale de él. Antes de mover el tren, la
consola tiene que dar unos 10 ciclos/s. Si no, para y mira «Si algo falla».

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

**Qué se comprueba:** qué regla vale cuando el tren no cabe; la otra cabina (J33). Que una unidad frena igual que
dos ya se vio con V5 (J51, 2026-12-17).

## Al terminar

```powershell
powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo v4
uv run python -m nexus5.lab.resumen datos\lab\<captura>.jsonl
uv run python -m nexus5.lab.historia_freno datos\lab\<captura>.jsonl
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
