# Mantenimiento de V5

**Estado:** vivo. Escrito en la Fase L (2026-12-12) a partir del de TSW6 V3; § 2 y § 5, al día con V5 en el juego
(2026-12-18).

Dice qué se revisa, cuándo y con qué. Los comandos son de PowerShell, desde `V5/`. Lo pendiente de
arreglar está en [plan/deuda.md](../plan/deuda.md).

## 1. En cada cambio

La CI (`.github/workflows/v5.yml`) pasa estas comprobaciones en Linux y Windows con cada push que
toque `V5/`. Conviene pasarlas también a mano antes de cada commit:

```powershell
uv run ruff check . ; uv run ruff format --check . ; uv run pyright -p pyproject.toml ; uv run lint-imports ; uv run pytest -q
```

`lint-imports` comprueba que cada capa solo usa las que le tocan ([estructura](estructura.md) § 7).
Pyright necesita `-p pyproject.toml`: sin él revisa todo el repo con otra configuración.

- La CI no comprueba el Lua con `luac.exe`, que es del juego: ese test se salta allí y solo corre en
  el PC con el juego. Si cambia el plugin, hay que pasar pytest en local.
- Un fallo encontrado en el juego o en un ensayo lleva su test. Ningún test se borra ni se relaja
  para que pase.
- Si cambia algo de `nexus5.via`, `nexus5.adaptadores.juego` o `nexus5.lab.tren_en_via`, se vuelven a pasar las capturas reales
  con `itinerario --captura`. El resultado tiene que ser el mismo, o explicarse.
- En `trenes/<id>/`, `tren.json`, `campos.json` y `muescas.json` salen de la herramienta y no se tocan a mano; lo que falte o
  esté mal va a `ajustes.json`, con su motivo (§ 4).

## 2. En cada sesión con juego

Hay dos clases de sesión:

- **Con V5** (lo normal en la Fase 4): el usuario arranca `Iniciar_Nexus_V5.bat` y conduce. Cada sesión deja su carpeta en
  `datos/sesiones/`. Al acabar se le pasa el informe (`uv run python -m nexus5.herramientas.informe`) y se copia (paso 3).
- **De laboratorio** (NexusLab, para los flecos de las investigaciones): con el
  [guion](../plan/GUION_SESION_JUEGO.md), como sigue.

1. **Antes:** preparar el guion y pasar `nexus5.lab.ensayo` al escenario.
   **En cabina, antes de conducir:** la consola de la captura tiene que dar unos 10 ciclos/s. Si avisa de
   que el plugin está callado sin estar en pausa, ver § 3b.
2. **Al acabar:** volver a V4 y comprobarlo.

   ```powershell
   powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo v4
   powershell -ExecutionPolicy Bypass -File herramientas\lab_instalar.ps1 -Modo estado
   ```

3. **Copiar las capturas y las sesiones a otro disco o a la nube** (las dos clases de sesión). No están en git y solo se
   recuperan jugando otra vez.

   ```powershell
   $copia = "Z:\Nexus-V5-capturas"
   robocopy datos\sesiones "$copia\sesiones" /E /COPY:DT /DCOPY:D /R:2 /W:2
   robocopy datos\lab "$copia\lab" /E /COPY:DT /DCOPY:D /R:2 /W:2
   robocopy datos\catalogos "$copia\catalogos" /E /COPY:DT /DCOPY:D /R:2 /W:2
   robocopy datos\humo "$copia\humo" /E /COPY:DT /DCOPY:D /R:2 /W:2
   ```

   `robocopy` con `/E` añade y actualiza, pero no borra nada de la copia. `Z:` es una carpeta de red
   que no deja cambiar atributos: sin `/COPY:DT /DCOPY:D` falla con «Acceso denegado» y no copia.
4. **Anotar en [SESIONES](../plan/SESIONES.md)** qué se hizo, qué salió y por dónde seguir.

## 3. Cuando se actualiza el juego o la app del RailDriver

Es el riesgo principal ([0005](../plan/decisiones/0005-app-del-raildriver.md)). El plugin solo corre
en los trenes que la app ha parcheado, y una actualización del juego puede devolver los scripts
originales sin avisar.

| Qué | Versión con la que funciona (2026-12-12) |
| --- | --- |
| Train Simulator Classic | build de Steam `22053671` |
| TSClassic Raildriver and Joystick Interface | V3.3.0.9 |
| Scripts de locomotora parcheados | 206 |

Para ver las del momento:

```powershell
$steam = "C:\Program Files (x86)\Steam\steamapps"
Select-String '"buildid"' "$steam\appmanifest_24010.acf"
(Get-ChildItem "$steam\common\RailWorks\Assets" -Recurse -Filter *.rdbak).Count
```

El recuento cuenta las copias `.rdbak` que deja la app. Si el juego repone un script, la copia puede
seguir ahí: la prueba buena es la del paso 2.

Pasos, por este orden:

1. Comparar las versiones con la tabla.
2. **Que el plugin escriba:** con la 323 en un escenario y una captura corta, tiene que aparecer
   `plugins\NexusLab_ciclo.txt`. Si no, volver a parchear el tren con la app.
3. **Que los mandos sean los mismos:** repetir `nexus5.herramientas.tren` con `--ver` y compararlo
   con `trenes/<id>/`. Antes hay que borrar `datos\serz`: guarda la conversión vieja.
4. **Si se ha actualizado la app:** su carpeta lleva la versión en el nombre. Cambiar `CARPETA_APP`
   en `src/nexus5/herramientas/fichas_app.py` y repetir `nexus5.herramientas.fichas_app --todas`.
5. Una parada en un andén conocido y `itinerario --captura`, para ver que las distancias cuadran.
6. Actualizar la tabla y escribir una línea en SESIONES.

## 3b. Si el plugin calla

Con la P42DC no escribió nada en una conducción entera (2026-12-12, R-02): el script de la locomotora
fallaba y cortaba la llamada al plugin. Desde la build `20261212g` eso ya no lo calla. La captura lo avisa y pasa a
leer la DLL tras 2 segundos, así que la prueba no se pierde: hay mandos, velocidad y presiones, pero
no posición, carteles ni señales.

1. ¿El juego está en pausa o en un menú? Entonces es normal.
2. ¿El tren está parcheado? Tiene que haber un `.rdbak` junto a su script (§ 3).
3. `plugins\NexusLab_error.txt`: un fallo de Lua. Va a un test.
4. En los ciclos, `script_err` es un fallo del script de la locomotora. No calla al plugin, pero puede
   dejar parados algunos indicadores de la cabina.
5. Los cambios del plugin solo valen al cargar otra vez el escenario, y los de la captura, al
   volver a lanzarla.

## 4. Al añadir un tren o una ruta

Tren:

- [ ] El tren tiene el script parcheado por la app.
- [ ] `nexus5.herramientas.tren <loco> --id <id>`.
- [ ] Comprobar que el plugin escribe con él (§ 3b).
- [ ] Lo que falte o esté mal, en `ajustes.json`, con su motivo y su fuente. Los otros tres no se tocan.
- [ ] `uv run pytest tests/config`: carga todos los trenes y dice fichero, clave y motivo si algo no vale.
- [ ] Medir en el juego lo que salga en `por_medir`. Basta con conducir con V5: sin `fisica.json` graba y no toca el freno.
  - **Freno:** una frenada de la velocidad más alta a 0 con cada muesca, sin moverla, en llano o en una cuesta de menos de un 0,75 %.
  - **Resistencia:** unos segundos en neutro, deprisa y despacio. **Cuesta:** alguna de más de un 1 %.
  - **Centro a punta:** sale de los cambios de pendiente, sin parar en ningún andén (J54).
  - **Freno interno:** si no marca lo mismo que la palanca, `interno_normal` ([arquitectura](arquitectura.md) § 6).
- [ ] Antes de que V5 mande, los andenes y la línea de `simulador.bateria` con ese tren.
- [ ] Primer viaje con V5 al freno, sin pasar de la velocidad medida.
- [ ] Si el freno es «por tiempo», parar: necesita otra familia de mando (R-03).

Ruta:

- [ ] `nexus5.lab.vias <ruta> --guardar`.
- [ ] `nexus5.lab.ensayo` con cada escenario que se vaya a jugar.

## 5. Lo que crece

| Qué | Aviso | Máximo | Al pasar el aviso |
| --- | --- | --- | --- |
| Módulo Python (`src/`) | 400 líneas | 600 | partirlo |
| Test Python | 400 líneas | 800 | partir por tema |
| Fichero Lua del plugin | 400 líneas | 800 | partir el módulo |
| `plan/SESIONES.md` | 300 líneas | 600 | archivar lo antiguo en `plan/sesiones/AAAA-MM.md` |
| Otros `.md` | 400 líneas | 800 | archivar lo cerrado o partir |

Un límite se puede subir, aquí y con el motivo. Lo que lo pasa hoy está en la deuda. Para mirarlo:

```powershell
Get-ChildItem src,tests,plugin,plan,docs -Recurse -Include *.py,*.lua,*.md |
  ForEach-Object { [pscustomobject]@{ Lineas = [IO.File]::ReadAllLines($_.FullName).Count; Fichero = $_.Name } } |
  Where-Object Lineas -gt 300 | Sort-Object Lineas -Descending
```

Datos locales (`V5/datos/`, fuera de git):

| Carpeta | Tamaño (2026-12-18) | Regla |
| --- | --- | --- |
| `sesiones/` | 28 MB | **No se borran.** Las sesiones de V5 (los dos logs). Copia tras cada sesión (§ 2) |
| `lab/`, `catalogos/`, `humo/` | 175 MB | **No se borran.** Copia tras cada sesión (§ 2) |
| `serz/` | 1,6 GB | Se puede borrar: las herramientas la vuelven a crear |
| `ensayos/`, `rutas/` | 8 MB | Se pueden borrar: se repiten con `ensayo` y `vias --guardar` |
| `plugin_respaldo/` | 250 KB | Copias del plugin que había antes de cada cambio; conservar |

## 6. Dependencias

- `uv.lock` fija las versiones. Se actualizan al cerrar cada fase con `uv lock --upgrade`, y después
  se pasa todo lo de § 1.
- Las de ejecución son `jsonschema` (los esquemas) y `pywebview` (la ventana del panel). Una nueva se apunta en SESIONES con el motivo.

## 7. Revisión al cerrar cada fase

1. Repasar [la deuda](../plan/deuda.md): ¿algo ya se puede pagar?
2. Mirar los tamaños (§ 5) y las versiones (§ 3).
3. Actualizar dependencias (§ 6).
4. Revisar los ADR que sigan en `Propuesta`.
5. Comprobar que la copia de las capturas existe y se puede abrir.
6. Escribir una línea en SESIONES con el resultado.
