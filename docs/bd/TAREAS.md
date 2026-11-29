# Tareas de Bases de Datos Avanzadas — ChibchaWeb (rama `base-datos`)

Fecha: 2026-11-29. **Alcance: solo la base de datos** (scripts SQL, objetos de PostgreSQL, su modelo en EA y su documentación). No incluye backend ni frontend. Este plan parte de lo que hay hoy en `docs/bd/adaptacion-bd.md`, `database/*.sql` y el modelo de Enterprise Architect (`modelado/enterprise-architect/ChibchaWEB.qea`). Cada tarea grande está pensada para cerrarse en **un commit** (con el mensaje sugerido) y se divide en subtareas.

## 1. Estado actual (diagnóstico)

### 1.1 Base de datos (`database/`)

| Componente | Qué hay | Observaciones |
|---|---|---|
| `01_create.sql` | 21 tablas, `pgcrypto`, herencia por tabla de clase (`usuario` → `cliente`/`empleado`/`distribuidor`, `medio_pago` → `tarjeta_credito`), FK `ON DELETE RESTRICT`, CHECK de RN-01…RN-10, 6 índices | No hay vistas, ni auditoría, ni particionamiento, ni trigger para `usuario.fecha_modificacion`. Tampoco hay índices para la bandeja por nivel (RF-13) ni para `pago.id_comision` / `pago.fecha`, que usa `pr_calcular_comisiones`. |
| `02_datos.sql` | Datos con fecha de referencia 2026-11-02: 19 usuarios, 10 suscripciones y tarjetas ya cifradas en base64 | Ningún distribuidor pasa de 100 suscripciones activas, así que **la rama PREMIUM de RN-11 nunca se ejecuta** con estos datos. |
| `03_procedimientos_triggers.sql` | 4 funciones de trigger (RN-11, RN-12, RN-13, RN-14) y 4 procedimientos (`pr_contratar_hosting`, `pr_registrar_renovacion`, `pr_calcular_comisiones`, `pr_escalar_ticket`) con `FOR UPDATE` y `RAISE EXCEPTION` | La fórmula `round(tarifa × meses × (1 − descuento), 2)` está repetida en dos procedimientos. Nada impide hacer `UPDATE ticket SET estado…` a mano, lo que rompe RN-14. Todo corre como `SECURITY INVOKER`. |
| `04_pruebas.sql` | Pruebas manuales, sentencia por sentencia (CHECK, FK, UNIQUE, NOT NULL, RF-07, RF-09, RF-14, RN-12, RN-13) | No es automático ni reproducible. **No prueba RF-08** (`pr_registrar_renovacion`), ni la rama PREMIUM de RN-11, ni los roles de RNF-03. |
| `05_roles.sql` | 5 roles `NOLOGIN` con GRANT por tabla | Los permisos son por tabla completa: `rol_cliente` lee todos los usuarios y todas las tarjetas, y `rol_distribuidor` ve las comisiones de todos. No hay RLS, ni permisos por columna, ni usuarios con LOGIN. |
| `ER-PER-01_chibchaweb.sql` | **Es idéntico a `docs/schema.sql`**, el esquema viejo de FIS de 24 tablas con `solicitud_dominio`, `proceso_migracion` y `entrada_log` | Está desactualizado y confunde. Lo mismo pasa con `docs/base-de-datos.md`, que sigue hablando de 24 tablas, de `schema.sql` y de `CLAVE_CIFRADO`. |

### 1.2 Modelo en Enterprise Architect (`ChibchaWEB.qea`, última modificación 2026-11-01)

- Paquetes: `01_Requerimientos` (solo RF01–RF08 y RNF01–RNF04 de FIS), `02_Casos de uso` (AUTH, CLI, EMP, CON, FAC, DOM, COM, SOP, MIG) y `03_Modelado estructural` (Dominio, Servicio, Persistencia y Adaptadores).
- **No hay modelo de datos físico:** ninguna tabla «table», ni columnas, PK, FK, índices, procedimientos o triggers. El DC-PER-01 modela los mapeadores, no las tablas.
- Las tablas `solicitud_dominio`, `proceso_migracion` y `entrada_log` siguen apareciendo en el esquema viejo (`ER-PER-01`), pero ya no existen en la BD de esta rama.

## 2. Reparto

| # | Tarea | Responsable | Importancia |
|---|---|---|---|
| T01 | Modelo de datos físico en EA — **cancelada** (no se modifica el .qea) | **Ana** | Alta |
| T02 | Reglas de integridad que faltan (triggers y CHECK) | **Ana** | Alta |
| T03 | Pruebas automatizadas de la BD | **Ana** | Alta |
| T04 | Volumen de datos, índices y rendimiento | **Ana** | Alta |
| T05 | Vistas y funciones de consulta | **Ana** | Media |
| T06 | Limpieza de scripts y documentación de la BD | **Ana** | Media |
| T07 | Seguridad: RLS, permisos por columna y usuarios con LOGIN | **Óscar** | Alta |
| T08 | Cifrado y gestión de la clave de tarjetas (RNF-02) | **Óscar** | Alta |
| T09 | Concurrencia, bloqueos y niveles de aislamiento | **Óscar** | Alta |
| T10 | Respaldo, restauración y recuperación | **Óscar** | Alta |
| T11 | Auditoría de cambios | **Óscar** | Media |
| T12 | Particionamiento y mantenimiento de tablas históricas | **Óscar** | Media |

Cada uno tiene 6 tareas: 4 de importancia alta y 2 de importancia media.

**Reglas que aplican a todas las tareas** (de `adaptacion-bd.md`):

- Todo en español: objetos, comentarios y mensajes.
- Las bajas son lógicas.
- La tarjeta nunca va en claro.
- Los errores de negocio se lanzan con `RAISE EXCEPTION` (P0001) y un mensaje en español.
- Los cambios de esquema se hacen en los scripts de `database/` y se anotan en `docs/decisiones.md`.
- No se cambian los nombres, firmas ni columnas que ya existen, para no romper lo que ya los usa.

## 3. Orden sugerido y dependencias

```
T06 (limpieza) ─┬─▶ T01 (EA físico)
                ├─▶ T02 (integridad) ─┬─▶ T03 (pruebas)
                │                     └─▶ T11 (auditoría) ─▶ T12 (particionamiento)
                ├─▶ T05 (vistas) ─▶ T07 (seguridad / RLS)
                ├─▶ T04 (volumen) ─┬─▶ T09 (concurrencia)
                │                  └─▶ T12 (particionamiento)
                └─▶ T08 (cifrado) ─▶ T10 (respaldo)
```

T06 va primero porque deja un solo esquema de referencia. T03 se actualiza cada vez que otra tarea agrega un objeto a la BD.

---

## Tareas de Ana

### T01 · Modelo de datos físico en Enterprise Architect — Alta
> **Cancelada el 2026-11-29.** El líder del proyecto pidió no modificar el `.qea` ni nada del modelo de EA. El esquema queda documentado en `database/01_create.sql` (con sus `COMMENT ON`) y en `docs/bd/diccionario-datos.md`. Lo que sigue se conserva solo como referencia.

**Objetivo:** que EA tenga el modelo relacional real de la Entrega 2, alineado con `01_create.sql`.

1. Crear el paquete `03_Modelado estructural/05_Modelo de datos` con PostgreSQL como DBMS por defecto.
2. Importar `01_create.sql` por ingeniería inversa (Database Builder o importación de DDL), o modelar a mano las 21 tablas con el estereotipo «table».
3. Revisar en cada tabla los tipos, NOT NULL, DEFAULT, PK, FK con `ON DELETE RESTRICT`, UNIQUE y CHECK, y anotar la regla RN-xx que implementa cada restricción.
4. Modelar los índices, incluidos el parcial `idx_suscripcion_corte` y el de expresión `idx_usuario_nombre`.
5. Agregar los 4 procedimientos («procedure») y las 4 funciones de trigger («trigger») con sus parámetros, asociados a las tablas que tocan.
6. Hacer el diagrama `ER-PER-02-modelo-fisico` agrupado por área (catálogos, cuentas, hospedaje, facturación y soporte) y exportarlo a `docs/diagramas_estructural/ER-PER-02-modelo-fisico.svg`.
7. Generar el DDL desde EA y compararlo con `01_create.sql`. Las diferencias se corrigen o se anotan en `docs/pendientes-modelo.md`.

**Terminado cuando:** el DDL generado por EA coincide con `01_create.sql` y el diagrama está exportado.
**Commit:** `feat(modelado): se agrega el modelo de datos físico de la BD en EA`

### T02 · Reglas de integridad que faltan (triggers y restricciones) — Alta
**Objetivo:** que la BD haga cumplir por sí misma las reglas que hoy solo están escritas o que se validan fuera de ella.

1. **RN-14 blindada:** agregar un trigger `BEFORE UPDATE OF id_nivel_actual, estado ON ticket` que rechace el cambio si no viene de `fn_actualizar_ticket`. Se puede marcar el origen con `pg_trigger_depth() > 1` o con una variable de sesión.
2. **Bajas lógicas:** agregar triggers `BEFORE DELETE` en `usuario`, `cliente`, `empleado`, `distribuidor` y `suscripcion` que lancen un error en español indicando que se use `activo = false`.
3. **`fecha_modificacion`:** agregar un trigger `BEFORE UPDATE ON usuario` que la actualice.
4. **Cheque (RF-10):** agregar un trigger `BEFORE INSERT ON cheque` que valide que `fecha_emision >= comision.fecha_fin`, que `monto` sea igual a `round(sum(pago.monto) × porcentaje, 2)` y que `beneficiario` sea el nombre del distribuidor. Así la regla queda garantizada en la BD.
5. **Pagos ya comisionados:** impedir que cambien `monto`, `estado` o `id_suscripcion` de un pago que tiene `id_comision`.
6. Registrar las reglas nuevas (RN-15 en adelante, o como subreglas) en `adaptacion-bd.md` y en `docs/decisiones.md`.

**Terminado cuando:** cada trigger nuevo tiene un caso que debe funcionar y otro que debe fallar en T03, y los scripts `01`→`05` se siguen aplicando sin errores.
**Commit:** `feat(bd): se agregan triggers de integridad para tickets, bajas lógicas y cheques`

### T03 · Pruebas automatizadas de la BD — Alta
**Objetivo:** convertir `04_pruebas.sql` en una batería reproducible que diga cuántas pruebas pasaron y cuántas fallaron.

1. Elegir la herramienta: **pgTAP** (`throws_ok`, `lives_ok`, `results_eq`) o un script de `psql` con bloques `DO` que capturen `SQLSTATE` y mensaje. Dejar la decisión en `docs/decisiones.md`.
2. Pasar las pruebas actuales (CHECK, FK, UNIQUE, NOT NULL, RF-07, RF-09, RF-14, RN-12 y RN-13) envueltas en `BEGIN … ROLLBACK`, para que no ensucien los datos.
3. Agregar lo que falta:
   - RF-08, `pr_registrar_renovacion`, con sus tres resultados: `EXITOSO` (avanza el corte), `FALLIDO` (suspende) y `TARJETA_VENCIDA` (no registra el pago);
   - RN-11 PREMIUM, con datos de T04;
   - RN-14, comprobando el estado y el nivel del ticket después del movimiento;
   - los triggers de T02.
4. Agregar pruebas de RNF-03: `SET ROLE rol_soporte` no puede leer `tarjeta_credito`, `rol_cliente` no puede ejecutar `pr_calcular_comisiones`, etc. Coordinar con T07.
5. Agregar el script `database/probar.sh`, que crea una BD temporal, aplica `01`→`05` y corre las pruebas, y un servicio o comando en `docker-compose.yml`.
6. (Opcional) Agregar un job de CI que lo ejecute.

**Terminado cuando:** un solo comando ejecuta todas las pruebas sobre una BD limpia y reporta todo en verde.
**Commit:** `test(bd): se automatizan las pruebas de restricciones, procedimientos y triggers`

### T04 · Volumen de datos, índices y rendimiento — Alta
**Objetivo:** demostrar con datos de volumen que las consultas y los procedimientos escalan, y ejercitar RN-11 PREMIUM.

1. Crear `database/06_datos_volumen.sql` con `generate_series`: por ejemplo, unos 2 000 clientes, unas 5 000 suscripciones, más de 50 000 pagos y unos 3 000 tickets. Al menos un distribuidor debe superar las 100 suscripciones activas, para que RN-11 dé PREMIUM. Las tarjetas se cifran con `pgp_sym_encrypt`.
2. Sacar el `EXPLAIN (ANALYZE, BUFFERS)` de las consultas críticas:
   - la bandeja por nivel (RF-13, `ticket` por `id_nivel_actual` + `estado` ordenado por `fecha_creacion`);
   - la búsqueda de suscripciones vencidas (RF-08);
   - los pagos del mes por distribuidor dentro de `pr_calcular_comisiones`;
   - el listado de comisiones con su base y su cheque;
   - la búsqueda por nombre (`lower(nombre)`).
3. Proponer y crear los índices que falten. Candidatos:
   - `ticket (id_nivel_actual, fecha_creacion) WHERE estado <> 'RESUELTO'`;
   - `pago (id_comision)`;
   - `pago (fecha) WHERE estado = 'EXITOSO' AND NOT comisionado`;
   - `cliente (id_distribuidor)` ya existe, así que hay que verificar que se use.
4. Repetir los planes y dejar una tabla antes/después (tiempo, tipo de scan y buffers) en `docs/bd/rendimiento.md`.
5. Hacer un `VACUUM ANALYZE` y explicar las estadísticas. Revisar si `fn_categoria_comision` (dos `count(*)` por distribuidor) necesita un índice o una reescritura.

**Terminado cuando:** está el informe con los planes antes y después, y los índices nuevos quedan en `01_create.sql`.
**Commit:** `perf(bd): se agregan datos de volumen, índices y análisis de planes de ejecución`

### T05 · Vistas y funciones de consulta — Media
**Objetivo:** dejar las consultas complejas como objetos de la BD y quitar la fórmula duplicada de los procedimientos.

1. Crear la función `fn_monto_periodo(p_paquete, p_plan) RETURNS NUMERIC` (IMMUTABLE o STABLE) y usarla en `pr_contratar_hosting` y `pr_registrar_renovacion`, que hoy repiten la fórmula.
2. Crear la vista `v_comision_detalle` con id, distribuidor, código, mes, fechas, referidos, categoría, porcentaje, base, monto, pagada y los datos del cheque. Es la forma de `ComisionBD` en `adaptacion-bd.md` §3.2.
3. Crear la vista `v_bandeja_tickets` con los tickets ABIERTO o ESCALADO, el orden del nivel, el reportante y el sitio (RF-13).
4. Crear la vista `v_suscripciones_por_vencer`, usada por la tarea programada de RF-08.
5. (Opcional) Crear una vista materializada `mv_resumen_mensual` con ingresos por paquete, plan y mes, y un `REFRESH … CONCURRENTLY`. Necesita un índice único.
6. Dar a cada rol el GRANT sobre sus vistas (coordinar con T07) y agregar `COMMENT ON VIEW` / `COMMENT ON FUNCTION` a cada objeto.
7. Comprobar con los datos de volumen de T04 que las vistas devuelven lo mismo que las consultas originales y revisar su plan de ejecución.

**Terminado cuando:** las vistas y la función existen, los procedimientos usan `fn_monto_periodo` y las pruebas de T03 pasan.
**Commit:** `feat(bd): se agregan vistas de comisiones y tickets y la función de monto por periodo`

### T06 · Limpieza de scripts y documentación de la BD — Media
**Objetivo:** que haya una sola fuente de verdad del esquema y que la documentación diga lo que hay hoy.

1. Quitar `database/ER-PER-01_chibchaweb.sql`, que es copia del esquema viejo de FIS, o regenerarlo desde EA en T01. Marcar `docs/schema.sql` y `docs/seed_dev.sql` como históricos o moverlos a `docs/historico/`.
2. Reescribir `docs/base-de-datos.md` solo con la parte de BD: las 21 tablas, los scripts `database/01…05`, los patrones de mapeo relacional (herencia por tabla de clase, FK, enumeraciones con CHECK) y pgcrypto.
3. Escribir el diccionario de datos `docs/bd/diccionario-datos.md`: tabla, columna, tipo, nulo, restricción y regla. Puede generarse con una consulta a `information_schema` y `pg_constraint`. Agregar `COMMENT ON TABLE/COLUMN` en `01_create.sql` con el mismo texto.
4. Agregar al diccionario la matriz regla → objeto de BD: cada RN-01…RN-14 (y las de T02) con la restricción, trigger, procedimiento, vista o rol que la implementa.
5. Normalizar los finales de línea (LF) y la codificación (UTF-8) de los `.sql` y agregar un `.gitattributes` para `*.sql`.
6. Revisar la idempotencia de los scripts. `01` hace `DROP … CASCADE`, pero `03` y `05` deben poder volver a ejecutarse. Agregar `database/00_reset.sql` o un `Makefile`/`probar.sh` que aplique todo en orden.
7. Comprobar que `docker compose down -v && docker compose up -d db` levanta la BD sin errores.

**Terminado cuando:** no quedan referencias al esquema viejo fuera de `docs/historico/` y la BD se levanta desde cero con un comando.
**Commit:** `docs(bd): se unifica el esquema de referencia y se agrega el diccionario de datos`

---

## Tareas de Óscar

### T07 · Seguridad: RLS, permisos por columna y usuarios con LOGIN (RNF-03) — Alta
**Objetivo:** pasar de permisos por tabla completa a mínimo privilegio real.

1. Quitar a `rol_cliente` el `SELECT` sobre `tarjeta_credito.numero_cifrado` y darle permiso solo sobre `id`, `ultimos_digitos`, `vencimiento` e `id_franquicia`. Revisar también el `UPDATE`.
2. Activar **Row-Level Security**:
   - `usuario`, `cliente`, `suscripcion`, `pago` y `ticket` con políticas del tipo `id_titular = current_setting('chibcha.id_usuario')::int` para `rol_cliente`;
   - `comision`, `cheque` y `pago` para `rol_distribuidor`, que solo debe ver lo suyo (RF-11).
3. Pasar a `SECURITY DEFINER` los procedimientos que lo justifiquen (`pr_contratar_hosting`, `pr_escalar_ticket`), con `SET search_path = public, pg_temp`, y quitar los GRANT de tabla que solo existían por `SECURITY INVOKER`. Por ejemplo, `UPDATE` sobre `ticket` para `rol_soporte`.
4. Crear usuarios de conexión con `LOGIN` (`app_cliente`, `app_soporte`, …) miembros de cada rol, con `CONNECTION LIMIT`, y configurar `pg_hba.conf` con `scram-sha-256`.
5. Hacer una matriz rol × objeto × privilegio en `docs/bd/seguridad.md` con la comprobación desde `psql`.
6. Agregar las pruebas negativas y positivas en T03.

**Terminado cuando:** cada rol ve solo sus filas y columnas, y la matriz está probada.
**Commit:** `feat(bd): se aplican RLS, permisos por columna y procedimientos SECURITY DEFINER`

### T08 · Cifrado y gestión de la clave de tarjetas (RNF-02) — Alta
**Objetivo:** que el cifrado con pgcrypto sea seguro de punta a punta y que la clave se pueda rotar.

1. Revisar dónde viaja la clave (`CLAVE_PGP`) y evitar que quede en el registro de PostgreSQL. Configurar `log_statement`, `log_min_error_statement` y `pg_stat_statements` para que la clave no se guarde en claro.
2. Crear `pr_rotar_clave_tarjetas(p_clave_actual, p_clave_nueva)`, que vuelve a cifrar todas las filas en una transacción y valida que todas se descifren antes de confirmar.
3. Agregar un CHECK `algoritmo_cifrado = 'AES-256'` para las filas nuevas (con `NOT VALID` si quedan filas viejas) y una consulta que liste las filas cifradas con otro algoritmo.
4. Crear la función `fn_tarjeta_enmascarada(id) RETURNS TEXT` (`**** **** **** 1234`) para las consultas de soporte y administración.
5. Validar que `codigo_seguridad` no exista en ninguna tabla ni registro (ya no tiene columna), y documentar por qué.
6. Escribir `docs/bd/cifrado.md` con el algoritmo, el formato (`base64(pgp_sym_encrypt(…, 'cipher-algo=aes256'))`), la gestión de la clave y el procedimiento de rotación, más las pruebas en T03.

**Terminado cuando:** la rotación funciona sobre los datos de volumen y ninguna tarjeta queda ilegible.
**Commit:** `feat(bd): se agrega rotación de clave y migración de cifrado de tarjetas`

### T09 · Concurrencia, bloqueos y niveles de aislamiento — Alta
**Objetivo:** demostrar que los `FOR UPDATE` de los procedimientos evitan cobros y comisiones duplicados.

1. Escribir los guiones con dos sesiones de `psql` (o `pgbench` con scripts propios) para:
   - dos `pr_calcular_comisiones('2026-10-01')` a la vez: la segunda espera y luego falla con "ya fueron calculadas";
   - dos `pr_registrar_renovacion` sobre la misma suscripción: solo un pago;
   - dos `pr_contratar_hosting` con el mismo subdominio: hay que probar si el `EXISTS` previo tiene una condición de carrera y si `UNIQUE` la cubre;
   - `pr_escalar_ticket` y una resolución en paralelo sobre el mismo ticket.
2. Analizar el orden de bloqueo y el riesgo de deadlock, por ejemplo entre `pr_calcular_comisiones`, que bloquea distribuidores y luego pagos, y una renovación que inserta pagos al mismo tiempo.
3. Comparar `READ COMMITTED` con `REPEATABLE READ` y `SERIALIZABLE` en el cálculo de comisiones, y decidir cuál usar. Con `SERIALIZABLE` hay que documentar el error `40001` y cómo reintentar.
4. Revisar `pg_locks` y `pg_stat_activity` durante las pruebas y documentar lo observado.
5. Escribir `docs/bd/concurrencia.md` con los escenarios, los resultados y la decisión, y llevar a `03_procedimientos_triggers.sql` las correcciones necesarias.

**Terminado cuando:** cada escenario tiene un guion reproducible y un resultado documentado sin duplicados.
**Commit:** `test(bd): se documentan y prueban escenarios de concurrencia en procedimientos`

### T10 · Respaldo, restauración y recuperación — Alta
**Objetivo:** tener una estrategia de copias probada y relacionarla con la contingencia de RNF.

1. Crear el script `database/respaldo.sh` con `pg_dump -Fc`, nombre con fecha y retención de N copias. Se puede programar con el `crontab` del contenedor `tareas`.
2. Crear el script `database/restaurar.sh` con `pg_restore` sobre una BD nueva, y comprobar que conserva los roles (`pg_dumpall --roles-only`), las funciones, los triggers, las RLS y la extensión pgcrypto.
3. Configurar el archivado de WAL (`archive_mode`, `archive_command`) en el `docker-compose.yml` de desarrollo y hacer una prueba de **recuperación a un punto en el tiempo** (PITR): borrar datos por error y volver al minuto anterior.
4. Definir el RPO y el RTO objetivo y medir cuánto se tarda en restaurar con los datos de volumen de T04.
5. Verificar que las tarjetas se siguen descifrando después de restaurar con la misma `CLAVE_PGP` (coordinar con T08).
6. Escribir `docs/bd/respaldo.md` con la estrategia, los comandos y la evidencia de la prueba.

**Terminado cuando:** una restauración completa y una PITR se hicieron y quedaron documentadas.
**Commit:** `feat(bd): se agregan scripts de respaldo, restauración y prueba de PITR`

### T11 · Auditoría de cambios — Media
**Objetivo:** dejar un rastro de quién cambió qué en las tablas sensibles.

1. Crear la tabla `auditoria` (id, tabla, operación, id_registro, usuario_bd, `current_setting('chibcha.id_usuario', true)`, fecha, `datos_antes JSONB`, `datos_despues JSONB`). Es un cambio de esquema, así que va a `docs/decisiones.md`.
2. Crear la función de trigger genérica `fn_auditar()`, `AFTER INSERT OR UPDATE OR DELETE`, y aplicarla a `usuario`, `empleado`, `distribuidor`, `suscripcion`, `pago`, `comision` y `cheque`.
3. En `tarjeta_credito`, auditar solo el hecho y los últimos dígitos. **Nunca** se guardan `numero_cifrado` ni la clave (`to_jsonb(NEW) - 'numero_cifrado'`).
4. Proteger `auditoria`: nadie hace `UPDATE` ni `DELETE`, y solo `rol_administrativo` la lee.
5. Escribir las consultas de ejemplo (historial de una suscripción, quién registró un cheque) y medir el impacto en rendimiento con T04.
6. Agregar las pruebas en T03 y actualizar `test_bd.py`.

**Terminado cuando:** cada operación sobre las tablas auditadas deja su registro sin datos de tarjeta.
**Commit:** `feat(bd): se agrega auditoría de cambios con trigger genérico`

### T12 · Particionamiento y mantenimiento de tablas históricas — Media
**Objetivo:** preparar para el volumen real las tablas que más crecen: `pago`, `movimiento_ticket` y la `auditoria` de T11.

1. Medir con los datos de T04 el tamaño y el crecimiento de cada tabla (`pg_total_relation_size`, `pg_stat_user_tables`) y decidir cuáles conviene particionar.
2. Convertir `pago` en una tabla particionada por rango de `fecha` (mensual o anual) en un script nuevo, `database/07_particionamiento.sql`. El script copia los datos y conserva CHECK, índices, FK y el trigger RN-12. Hay que resolver que la PK debe incluir la llave de partición (`(id, fecha)`).
3. Crear `pr_crear_particiones(p_desde DATE, p_meses INT)` y una partición `DEFAULT` para las fechas fuera de rango.
4. Comprobar que `pr_calcular_comisiones` y `pr_registrar_renovacion` siguen funcionando, y que el plan aplica la poda de particiones (*partition pruning*) con `EXPLAIN`.
5. Definir el mantenimiento: autovacuum por tabla, `REINDEX CONCURRENTLY` y el archivado de particiones viejas con `DETACH PARTITION`.
6. Escribir `docs/bd/particionamiento.md` con los planes antes y después, y anotar la decisión en `docs/decisiones.md`.

**Terminado cuando:** `pago` está particionada, las pruebas de T03 pasan y el plan muestra la poda de particiones.
**Commit:** `feat(bd): se particiona la tabla de pagos y se agrega su mantenimiento`

---

## 4. Resumen de la carga

| | Ana | Óscar |
|---|---|---|
| Tareas | 6 (T01–T06) | 6 (T07–T12) |
| Importancia alta | 4: modelo físico EA, integridad, pruebas, rendimiento | 4: seguridad/RLS, cifrado, concurrencia, respaldo |
| Importancia media | 2: vistas, limpieza y documentación | 2: auditoría, particionamiento |

Puntos de coordinación: T03 recoge las pruebas de T02, T07, T08, T11 y T12. T04 entrega los datos que usan T09, T10 y T12. Como la T01 se canceló (no se modifica el modelo de EA), los objetos nuevos de cada tarea se documentan en `docs/bd/diccionario-datos.md`. Todas las tareas tocan solo `database/`, `docs/bd/`, `docs/base-de-datos.md`, `docs/decisiones.md` y el modelo de datos en EA.
