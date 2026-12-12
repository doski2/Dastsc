# Guion de la próxima sesión con juego

> Pruebas 1 y 2 hechas el 2026-12-12 ([SESIONES](SESIONES.md), sesión 13). Quedan New Street 08A
> (prueba 1) y una parada buena del Acela (prueba 2).

Preparado el 2026-12-12 con `nexus5.lab.ensayo`: los dos escenarios se han recorrido en seco por la
vía y todas sus paradas tienen andén y camino. Conduces tú, sin autopiloto; NexusLab solo graba.

Todo en PowerShell, desde `V5/`. La app del RailDriver tiene que estar abierta, como siempre (J27).

## Antes de abrir el juego

```powershell
powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo lab
$rutas = "C:\Program Files (x86)\Steam\steamapps\common\RailWorks\Content\Routes"
$valle = "$rutas\00000098-0000-0000-0000-000000002021\Scenarios\8be83e58-90a3-4e39-9ad2-b7e809b351d8"
$acela = "$rutas\00000097-0000-0000-0000-000000002021\Scenarios\7a644e95-2b22-4f4a-9547-b1a1aaecea06"
```

Si cierras la ventana de PowerShell, hay que repetir las tres últimas líneas.

## Prueba 1 — Sentido contrario (Cross City, 323)

- **Escenario:** «3. [323] Up & Down to the Valley» (2P11, sale de Redditch a las 07:10).
- **Cuánto:** hasta Kings Norton son 6 paradas y unos 25 minutos: basta para el sentido contrario.
  Seguir hasta New Street (07:51) añade el andén corto, que también interesa.

```powershell
uv run python -m nexus5.lab.escenario $valle --lab
uv run python -m nexus5.lab.captura --nota "sentido contrario, 2P11"     # Ctrl+C al acabar
```

**Qué hacer:**
1. Para con el tren entero en el andén y espera a que cierren las puertas en todas las paradas.
2. En **una** parada, al arrancar, deja la palanca en «Off» unos segundos con el tren rodando.
   Mejor una vez subiendo y otra bajando (signo del gradiente, R-04).
3. **New Street 08A:** su marcador mide 51 m y el tren 144 m. Para donde te pida el juego y apunta si
   acepta la parada.

**Qué se comprueba:** la distancia por la vía en el otro sentido y dónde acepta el juego la parada
(ADR 0004); qué regla vale cuando el tren no cabe en el andén.

## Prueba 2 — Otro tren (Washington–Baltimore, Acela)

- **Escenario:** «1. A Typical Day» (Acela Express #2158, sale de Washington a las 08:58). Sin nieve
  ni tormenta, al revés que los otros dos del Acela.
- **Cuánto:** unos 36 minutos. Dos paradas: BWI Airport (andén de 324 m) y Baltimore Penn (323 m).

```powershell
uv run python -m nexus5.lab.escenario $acela --lab
uv run python -m nexus5.lab.captura --nota "Acela, 2158"                 # Ctrl+C al acabar
```

**Qué hacer:**
1. En **BWI**, entra despacio y para primero con la punta justo en el final del andén. Mira desde
   fuera cuánto queda y apúntalo: da la distancia del punto del plugin a la punta del tren.
2. Frena solo con `VirtualBrake` a 0,2 y 0,4. **No pases de 0,4 a 0,6**: suelta el freno (R-07). 0,8 es
   «Handle Off», que ni frena ni recarga. Para volver a frenar, pon 0 hasta que la tubería llegue a
   72,5 psi.
3. Lejos de las paradas, una vez: de 0 directo a 0,6 durante 10 segundos, y otra vez a 0.
4. «CP Avenue» y «South Limits Landover» **no son paradas**: se pasan en marcha.

**Qué se comprueba:** δ, longitud y margen con otro tren; la tesela en una ruta donde es ambigua;
qué muesca hace qué; si los puntos con `MinSpeed` son de paso.

## Al terminar

```powershell
powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo v4
uv run python -m nexus5.lab.itinerario $valle --captura datos\lab\<captura>.jsonl
uv run python -m nexus5.lab.itinerario $acela --captura datos\lab\<captura>.jsonl
```

Después, copiar las capturas a `Z:` ([mantenimiento](../docs/mantenimiento.md) § 2).

Los cambios de plugin valen al cargar un escenario nuevo. Las capturas quedan en `datos\lab\`.

## Si algo falla

- **No se crea `NexusLab_ciclo.txt`:** mira que la app del RailDriver esté abierta, y vuelve a cargar
  el escenario.
- **La palanca no responde:** repite `-Modo lab`, que borra las órdenes viejas de V4.
