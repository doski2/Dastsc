# Documentación de V5

Qué documentos tiene y tendrá V5 y qué se aprovecha de `docs/` (V4).

## Documentos de V5 (`V5/docs/`)

| Documento | Contenido | Estado |
| --- | --- | --- |
| [estructura.md](../../docs/estructura.md) | Árbol, carpeta por tren y por ruta, capas de configuración, esquemas | Aprobado (Fase 1) |
| [contrato-plugin.md](../../docs/contrato-plugin.md) | Contrato 5.0 con el plugin Lua | Aprobado (Fase 1) |
| [arquitectura.md](../../docs/arquitectura.md) | Capas, una vuelta del bucle, tipos, árbitro, mando, simulador | Aprobado (Fase 1) |
| [mantenimiento.md](../../docs/mantenimiento.md) | CI, sesiones con juego, copias, límites de lo que crece, dependencias | Vivo |
| [comparacion-tsw6.md](../../docs/comparacion-tsw6.md) | V5 frente a TSW6 V3: qué puede aprender cada uno | Vivo |
| `uso.md` | Arrancar, parar (`PARAR`, Ctrl+C), panel, informe, dónde están los logs | Fase 4; hoy lo cubre el [README de V5](../../README.md) |
| `tren-nuevo.md` | Cómo se mete un tren, paso a paso | Fase 5 |

## Qué se aprovecha de `docs/` de V4

| Documento V4 | Qué se aprovecha | Destino |
| --- | --- | --- |
| `GUIA_TECNICA_IPC.md` § 3.1–3.3 | Fallos de `SendCommand`, qué no tocar en el Lua | `contrato-plugin.md` § fallos |
| `COMPARATIVA_LUA_RAILDRIVER.md` | Qué da cada canal | `contrato-plugin.md`, R-03 |
| `METRICAS_TELEMETRIA_V3.md` § 3 | Campos del Lua y sus unidades | `campos.json` + esquema |
| `TIPOS_DE_FRENOS.md` | Tipos de freno y trenes de ejemplo | `estructura.md` (familias de mando) |
| `NEXUS_V4_ARQUITECTURA.md` § 4.4–4.5, 8 | Prioridades, gradiente, perfiles | Contexto de los ADR; no se copia |
| `PENDIENTES_V4.md` P1.x | Casos reales (cadenas, estación + cartel, consist doble) | Episodios y tests |
| `ANALISIS_FALLOS_Y_MEJORAS.md` | F1–F25 | `LO_QUE_SABEMOS` § 2.2 (ya resumido) |
| `ETCS/INVESTIGACION_ETCS.md` | DMI y curvas | Ideas (Fase 7+) |
| `debug/` | Método semanal | Se sustituye por `SESIONES.md` |

Lo de V4 se queda donde está hasta la Fase 6; entonces se mueve a `docs/historico/`.
