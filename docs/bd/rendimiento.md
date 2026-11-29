# Rendimiento: volumen de datos, índices y planes de ejecución (T04)

Este informe muestra cómo se comportan las consultas críticas de ChibchaWeb con un volumen de datos realista, qué índices se agregaron y por qué, y cuáles se descartaron. La decisión queda anotada como D-42 en `docs/decisiones.md`.

## 1. Cómo se reproduce

```bash
# 1. BD desde cero y datos de volumen (unos 7 s; no se monta en initdb)
docker compose exec db psql -U chibcha -d chibchaweb -f /database/00_reset.sql
docker compose exec db psql -U chibcha -d chibchaweb -v ON_ERROR_STOP=1 -f /database/06_datos_volumen.sql

# 2. Estadísticas al día y planes de las 16 consultas
docker compose exec db psql -U chibcha -d chibchaweb -c "VACUUM ANALYZE"
docker compose exec db psql -U chibcha -d chibchaweb -f /database/rendimiento_consultas.sql
```

`06_datos_volumen.sql` usa `setseed(0.2026)`, así que los datos salen iguales en cada corrida. Para ver el "antes", se borran los cuatro índices nuevos (`DROP INDEX idx_pago_por_comisionar, idx_pago_comision, idx_suscripcion_titular, idx_movimiento_ticket;`), se corre `ANALYZE` y se repite el paso 2.

Cada tiempo de la tabla es la **mediana de 7 ejecuciones** de `EXPLAIN (ANALYZE, BUFFERS)` (PostgreSQL 16, caché caliente). Los buffers son las páginas de 8 KB leídas (`shared hit + read`). Los tiempos absolutos cambian de un equipo a otro. Lo que importa es la comparación y el tipo de scan.

## 2. Datos de volumen (`database/06_datos_volumen.sql`)

| Tabla | Filas | Cómo se generan |
|---|---:|---|
| `usuario` | 2 019 | 2 000 clientes nuevos más los 19 de `02_datos.sql`. Cada cliente tiene 2 direcciones, un medio de pago y una tarjeta cifrada con `pgp_sym_encrypt` (vence el 2030-12-31). |
| `cliente` por distribuidor | — | 40 % del distribuidor 1, 20 % del 2, 1 % del 3, 10 % del 4, 5 % del 5 y el resto sin distribuidor. |
| `suscripcion` y `sitio_web` | 5 010 | De 1 a 4 por cliente. El 70 % tiene plan mensual. Inician entre julio de 2024 y junio de 2026, y el 92 % sigue activa. |
| `pago` | 61 145 | Uno por periodo hasta el 2026-10-31. El 3 % es FALLIDO. |
| `ticket` / `movimiento_ticket` | 3 008 / 3 102 | El 40 % se escala al nivel 2, el 20 % al nivel 3 y el 45 % se resuelve. |
| `comision` / `cheque` | 127 / 116 | `pr_calcular_comisiones` liquida de julio de 2024 a julio de 2026 los meses que no trae `02_datos.sql`. Los cheques se emiten para los meses anteriores a junio de 2026. **Octubre de 2026 queda sin liquidar** para poder medir el procedimiento. |

Con estos datos, RN-11 da las dos categorías: **96 comisiones PREMIUM** (distribuidores 1, 2 y 4, con 114 a 792 referidos) y **31 BASICO** (distribuidores 3 y 5, con 1 a 19 referidos).

## 3. Antes y después

| Consulta | Qué hace | ms antes | ms después | Buffers antes | Buffers después | Scan antes | Scan después |
|---|---|---:|---:|---:|---:|---|---|
| C1 | Bandeja de soporte del nivel 1 (RF-13) | 1.142 | 1.189 | 59 | 59 | Index Scan `idx_ticket_estado` | igual |
| C2 | Suscripciones activas por renovar (RF-08) | 0.590 | 0.574 | 43 | 43 | Bitmap `idx_suscripcion_corte` | igual |
| C3 | Pagos del mes de un distribuidor sin comisionar (`pr_calcular_comisiones`) | 7.070 | **3.957** | 1 047 | **697** | Seq Scan `pago` | Bitmap `idx_pago_por_comisionar` |
| C4 | Listado de comisiones con su base y su cheque (RF-09, RF-10) | 45.838 | **34.198** | 1 040 | **417** | Seq Scan `pago`, `usuario`, `comision`, `cheque` | Index Scan `idx_pago_comision` y `usuario_pkey` |
| C5 | Base de una comisión (`trg_validar_cheque`, RN-18) | 4.918 | **0.080** | 995 | **3** | Seq Scan `pago` | Index Scan `idx_pago_comision` |
| C6 | Búsqueda exacta por nombre, `lower(nombre) =` (RF-06) | 0.025 | 0.032 | 2 | 2 | Index Scan `idx_usuario_nombre` | igual |
| C7 | Búsqueda por parte del nombre, `ILIKE '%…%'` (RF-06) | 1.027 | 1.209 | 32 | 32 | Seq Scan `usuario` | igual |
| C8 | Suscripciones activas de los referidos (`fn_categoria_comision`, RN-11) | 0.934 | 0.919 | 49 | 49 | Seq Scan `suscripcion` + Bitmap `idx_cliente_distribuidor` | igual |
| C9 | Sitios de un cliente (`GET /clientes/me/sitios`) | 0.304 | **0.076** | 43 | **9** | Seq Scan `suscripcion` | Index Scan `idx_suscripcion_titular` |
| C10 | Historial de un ticket | 0.224 | **0.117** | 34 | **7** | Seq Scan `movimiento_ticket` | Bitmap `idx_movimiento_ticket` |

Las diferencias de menos de 0.2 ms en C1, C2, C6, C7 y C8 son ruido de medición: el plan y los buffers son los mismos.

## 4. Índices agregados (en `01_create.sql`)

| Índice | Definición | Tamaño | Por qué |
|---|---|---:|---|
| `idx_pago_por_comisionar` | `pago (fecha) WHERE estado = 'EXITOSO' AND NOT comisionado` (parcial) | 1.7 MB | Es el filtro exacto de `pr_calcular_comisiones` (C3). Al ser parcial, solo guarda los pagos pendientes de comisionar. C3 lee un tercio menos de páginas. |
| `idx_pago_comision` | `pago (id_comision) WHERE id_comision IS NOT NULL` (parcial) | 288 kB | `id_comision` es una FK sin índice. La base de una comisión (C5) pasa de recorrer las 995 páginas de `pago` a leer 3, y eso lo hace `trg_validar_cheque` por cada cheque. También acelera el listado C4. Se deja fuera el 42 % de filas con `id_comision` nulo. |
| `idx_suscripcion_titular` | `suscripcion (id_titular)` | 96 kB | `id_titular` es una FK sin índice y es la consulta de cada cliente que entra a ver sus sitios (C9). |
| `idx_movimiento_ticket` | `movimiento_ticket (id_ticket, fecha)` | 160 kB | `id_ticket` es una FK sin índice. El índice además entrega el historial ya ordenado por fecha (C10). |

Los cuatro suman unos 2.2 MB frente a los 14 MB de `pago`. Su costo es que cada `INSERT` o `UPDATE` en `pago` mantiene dos índices más. Al medir `pr_calcular_comisiones('2026-10-01')` completo (que marca unos 2 000 pagos), el tiempo quedó entre 90 y 155 ms con y sin los índices: lo que se gana al buscar se gasta al actualizar, y el procedimiento sigue siendo rápido.

## 5. Índices evaluados y descartados

- **`ticket (id_nivel_actual, fecha_creacion) WHERE estado <> 'RESUELTO'`** (candidato de TAREAS.md). Se probó dentro de una transacción y no mejora C1: con estos datos el 45 % de los tickets está abierto en el nivel 1, así que el índice no filtra casi nada. PostgreSQL prefiere un Seq Scan de las 73 páginas de `ticket` o el `idx_ticket_estado` que ya existe. Si en producción la mayoría de los tickets estuviera resuelta, este índice sí ayudaría; queda como opción.
- **`pg_trgm` para C7** (`ILIKE '%…%'`). Un índice B-tree no sirve para un patrón que empieza con `%`. La extensión `pg_trgm` con un índice GIN sí, pero `usuario` ocupa 32 páginas y el Seq Scan tarda alrededor de 1 ms. No vale la pena agregar una extensión para eso.
- **Índice para `fn_categoria_comision`** (C8). Ver la sección 7.
- **`idx_ticket_fecha`** (ya existía). En estas mediciones no se usó (`pg_stat_user_indexes.idx_scan = 0`): la bandeja filtra primero por estado y ordena después en memoria (quicksort, unos 130 kB). Se conserva porque sirve para listar los tickets por fecha sin filtro de estado.
- **`cliente (id_distribuidor)`** (ya existía). TAREAS.md pedía verificar que se usara, y sí se usa: aparece en C3 y C8 como Bitmap Index Scan, con 256 lecturas en `pg_stat_user_indexes`.

## 6. VACUUM ANALYZE y estadísticas

`VACUUM ANALYZE` hace dos cosas. `VACUUM` marca como reutilizable el espacio de las filas muertas que dejan los `UPDATE` (por ejemplo, cuando `pr_calcular_comisiones` marca los pagos como comisionados) y actualiza el mapa de visibilidad, lo que permite Index Only Scans. `ANALYZE` toma una muestra de cada tabla y guarda en `pg_statistic` (visible en `pg_stats`) lo que el planificador necesita para estimar cuántas filas devuelve cada filtro. Sin `ANALYZE`, justo después de cargar el volumen, el planificador cree que las tablas siguen casi vacías y elige mal los planes. El autovacuum lo hace solo, pero con retraso, por eso se corre a mano antes de medir.

Lo que dicen las estadísticas de `pago` y cómo se usan:

| Columna | Estadística (`pg_stats`) | Efecto en el plan |
|---|---|---|
| `estado` | 2 valores: EXITOSO 97.1 %, FALLIDO 2.9 % | Filtrar por `EXITOSO` casi no descarta filas, así que un índice sobre `estado` solo no serviría. Por eso el índice de C3 va por `fecha` con `estado` en la condición parcial. |
| `comisionado` | `t` 58 %, `f` 42 % | Con el índice parcial, PostgreSQL solo indexa las 23 757 filas pendientes. |
| `id_comision` | `null_frac` = 0.42, 124 valores distintos | El planificador estima 13 filas para `id_comision = 50` (en realidad son 16) y elige un Index Scan. |
| `fecha` | `n_distinct` = −0.88 (el 88 % de los valores son distintos), `correlation` = −0.09 | Los pagos no están guardados en el disco en orden de fecha (se generan por suscripción). Por eso C3 usa un **Bitmap** Heap Scan, que lee cada página una sola vez, en lugar de un Index Scan que saltaría de página en página. |

`pg_class.reltuples` y `relpages` (por ejemplo, 61 145 filas en 995 páginas para `pago`, o 5 010 en 37 para `suscripcion`) explican por qué en tablas pequeñas el planificador prefiere un Seq Scan aunque haya índice: leer 37 páginas seguidas cuesta menos que ir y venir por un índice.

## 7. `fn_categoria_comision` (RN-11)

El trigger hace dos `count(*)` por cada comisión que se inserta:

1. Las suscripciones activas de los referidos (C8): `suscripcion JOIN cliente WHERE c.id_distribuidor = ? AND s.activa`.
2. Los clientes activos referidos: `cliente JOIN usuario WHERE c.id_distribuidor = ? AND u.activo`.

Con el volumen de prueba, la primera tarda entre 0.9 ms (distribuidor 3, 19 clientes) y 1.8 ms (distribuidor 1, 792 clientes). El plan usa `idx_cliente_distribuidor` para los clientes y un Hash Join con un Seq Scan de `suscripcion` (37 páginas). Aunque ahora existe `idx_suscripcion_titular`, PostgreSQL sigue eligiendo el Seq Scan, porque cuesta menos que buscar en el índice las suscripciones de cientos de clientes. La segunda consulta usa el mismo índice de cliente y la PK de `usuario`.

El trigger se ejecuta una vez por distribuidor y mes (5 veces al mes), así que no necesita ni índice ni reescritura. Se descartó guardar un contador de suscripciones activas por distribuidor, porque habría que mantenerlo con más triggers en `suscripcion` y `cliente` para ahorrar unos 2 ms al mes.

## 8. Archivos

- `database/06_datos_volumen.sql`: datos de volumen (no se monta en initdb).
- `database/rendimiento_consultas.sql`: los `EXPLAIN (ANALYZE, BUFFERS)` de C1 a C16 (solo lee). C11 a C16 son las vistas de T05.
- `database/01_create.sql`: los cuatro índices nuevos, en la sección "Índices".
- `database/pruebas.sql`: el grupo "T04 índices" comprueba que los cuatro índices existen y que el planificador los puede usar (`probar.sh` da 79 de 79).

## 9. Vistas y función de consulta (T05)

Las vistas de T05 se comprobaron con los datos de volumen de la sección 2. Cada una se comparó con la consulta original usando `EXCEPT` en los dos sentidos, y ninguna tuvo diferencias:

| Objeto | Filas comparadas | Diferencias |
|---|---:|---:|
| `v_comision_detalle` (base, monto y si está pagada) | 127 comisiones | 0 |
| `v_bandeja_tickets` (nivel 1) | 1 366 tickets | 0 |
| `v_suscripciones_por_vencer` (corte hasta el 2026-11-10, monto de renovación) | 1 019 suscripciones | 0 |
| `mv_resumen_mensual` (suma de ingresos contra `pago` EXITOSO) | 332 filas | 0 |

Los planes (consultas C11 a C16 de `rendimiento_consultas.sql`, mediana de 7 ejecuciones):

| Consulta | Qué hace | ms | Buffers | Plan |
|---|---|---:|---:|---|
| C11 | Comisiones de un mes desde `v_comision_detalle` | 0.96 | 64 | Index Scan `idx_pago_comision` por cada comisión del mes |
| C12 | Todas las comisiones desde `v_comision_detalle` | 8.54 | 786 | igual. Es la misma información que C4 (34 ms): sumar con `LATERAL` por comisión usando el índice sale más barato que el `GROUP BY` de C4 |
| C13 | Bandeja del nivel 1 desde `v_bandeja_tickets` | 6.83 | 133 | Index Scan `idx_ticket_estado` y Hash Join con `usuario` y `sitio_web`. Cuesta más que C1 (1.2 ms) porque además trae el reportante y el sitio |
| C14 | Suscripciones por renovar desde `v_suscripciones_por_vencer` | 13.25 | 2 422 | Bitmap `idx_suscripcion_corte`. Unos 5 ms son los joins (titular, sitio, tarjeta) y unos 8 ms son las 1 019 llamadas a `fn_monto_periodo`, de unos 8 µs cada una, que leen los catálogos |
| C15 | Ingresos de 2026 desde `mv_resumen_mensual` | 0.18 | 7 | Seq Scan de la vista materializada (332 filas) |
| C16 | Lo mismo calculado sobre `pago` | 15.89 | 998 | Seq Scan de `pago`. La vista materializada lo hace unas 90 veces más rápido, a cambio de tener que refrescarla |

Decisiones:

- **`fn_monto_periodo` es `STABLE`, no `IMMUTABLE`.** Lee `paquete_hosting` y `plan_pago`, y una tarifa puede cambiar. Si se marcara `IMMUTABLE`, PostgreSQL podría guardar un resultado viejo dentro de un plan. Su costo en C14 (8 ms para mil suscripciones) es aceptable para una tarea que corre una vez al día. Si se volviera un problema, la vista podría calcular el monto con un join a los catálogos, pero eso repetiría la fórmula, y quitar esa repetición era justamente el objetivo de T05.
- **Las vistas no tienen `ORDER BY`.** El orden lo pone quien las consulta. Así el planificador puede usar los índices según el filtro (`orden_nivel`, `fecha_corte`, `mes`).
- **`mv_resumen_mensual` se refresca a mano** con `REFRESH MATERIALIZED VIEW CONCURRENTLY mv_resumen_mensual;`. `CONCURRENTLY` permite seguir leyéndola mientras se actualiza, y para eso necesita el índice único `idx_mv_resumen_mensual (mes, id_paquete, id_plan)`. `06_datos_volumen.sql` la refresca al final.
