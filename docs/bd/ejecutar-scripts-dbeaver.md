# Cómo ejecutar los scripts de la BD desde DBeaver

Esta guía explica, paso a paso, cómo crear, reiniciar, cargar y probar la base de datos de ChibchaWeb desde **DBeaver** (Community 24 o más reciente), usando el PostgreSQL 16 que levanta `docker-compose.yml`. Los scripts están en la carpeta `database/` del repositorio. Lo que hace cada uno está en [`../base-de-datos.md`](../base-de-datos.md).

> **Lo más importante.** DBeaver no es `psql`, así que **no entiende los comandos que empiezan con `\`** (`\ir`, `\set`, `\echo`, `\pset`). Por eso:
> - `00_reset.sql` **no** se corre en DBeaver: se reemplaza por los scripts `01`, `02`, `03` y `05`, en ese orden (sección 5).
> - `rendimiento_consultas.sql` y `generar_diccionario.sql` usan comandos de `psql`: la sección 7 explica qué hacer con ellos.
> - Los demás (`01`, `02`, `03`, `05`, `06_datos_volumen.sql` y `pruebas.sql`) no tienen comandos de `psql` y se ejecutan completos con **Alt+X**.

## 1. Requisitos

1. Docker Desktop encendido.
2. La base de datos arriba. Desde la carpeta del repositorio:
   ```bash
   docker compose up -d db
   ```
   La primera vez, con el volumen vacío, PostgreSQL ejecuta solo `01`, `02`, `03` y `05`, y la BD queda lista con los datos de prueba. Para comprobar que está arriba: `docker compose ps` debe mostrar el servicio `db` como `running` (o `healthy`).
3. DBeaver instalado. La primera vez que se conecta a PostgreSQL, DBeaver ofrece descargar el driver: hay que aceptar.

## 2. Configurar DBeaver una sola vez

Estos ajustes evitan los problemas más comunes con scripts largos que tienen funciones y triggers. Se hacen en **Window → Preferences** (en español, **Ventana → Preferencias**).

| Dónde | Qué poner | Por qué |
|---|---|---|
| **General → Workspace → Text file encoding** | **Other: UTF-8** | Los scripts están en UTF-8. En Windows, DBeaver usa por defecto Cp1252, y entonces "Méndez" se lee como "MÃ©ndez" y se guarda mal en la BD. |
| **Editors → SQL Editor → SQL Processing → Delimiters → Blank line is statement delimiter** | **Never** | Todas las sentencias de los scripts terminan en `;`. Con "Smart" o "Always", DBeaver puede cortar un `CREATE FUNCTION` en una línea en blanco. |
| **Editors → SQL Editor → SQL Processing → Error handling** | **Stop + rollback** (o "Show error dialog") | Si una sentencia falla, el script se detiene en ese punto y no sigue con la BD a medias. |
| **Editors → SQL Editor → SQL Processing → Parameters → Enable parameters processing** | Desactivado | Así DBeaver no confunde un texto con `:` dentro de un script con un parámetro, ni abre la ventana "Bind parameters". |

Además, la conexión tiene que estar en **auto-commit**. Es lo que viene por defecto: en la barra de herramientas, el botón de transacción muestra **Auto**. Si dice **Manual** (o **Smart**), haga clic y elija *Auto-Commit*. En modo manual, lo que crean los scripts no se guarda hasta hacer *Commit*.

## 3. Crear la conexión

1. **Database → New Database Connection** (o el enchufe con un "+" en la barra) → **PostgreSQL** → *Next*.
2. Pestaña **Main**:

   | Campo | Valor |
   |---|---|
   | Connect by | Host |
   | Host | `localhost` |
   | Port | `5433` (el puerto publicado por `docker-compose.yml`; se cambia con la variable `POSTGRES_PORT`) |
   | Database | `chibchaweb` |
   | Authentication | Database Native |
   | Username | `chibcha` |
   | Password | `chibcha123` (marcar *Save password* si se quiere) |

3. Pestaña **PostgreSQL**: marcar **Show all databases**. Así se ve también la BD de pruebas de la sección 6.
4. **Test Connection…** debe decir *Connected*. Después, **Finish**.
5. (Opcional) Clic derecho sobre la conexión → **Rename** → `ChibchaWeb (Docker)`.

> `chibcha` es el superusuario de la BD de Docker. Se necesita para que `05_roles.sql` pueda crear los roles y para que `01_create.sql` pueda crear la extensión `pgcrypto`.

## 4. Cómo se abre y se ejecuta un script

1. **File → Open File…** y elija el `.sql` en `<carpeta del repositorio>\database\`.
2. Asocie el editor a la conexión: en la barra del editor, el selector **Active datasource** (o **Ctrl+9**) → `ChibchaWeb (Docker)`. Revise que la base activa (selector de al lado, **Ctrl+0**) sea `chibchaweb`.
3. Ejecute el script completo con **Alt+X** (*Execute SQL Script*). No use Ctrl+Enter, que ejecuta solo la sentencia donde está el cursor.
4. Mire el resultado:
   - Abajo, el panel **Statistics** dice cuántas sentencias se ejecutaron y si hubo errores.
   - Cada `SELECT` del script abre su propia pestaña de resultados.
   - Los mensajes `NOTICE` de los procedimientos (por ejemplo "Suscripción 1: cobro de 10.00 USD aprobado") salen en la pestaña **Output**. Se abre con **Ctrl+Shift+O** o con el botón *Show server output*.

## 5. Crear o reiniciar la BD desde cero

Equivale a `00_reset.sql`. Borra **todas** las tablas y los datos y los vuelve a crear con los datos de prueba (fecha de referencia 2026-11-02).

1. Cierre las pestañas que tengan abiertas tablas de `chibchaweb` (el editor de datos de DBeaver puede bloquear una tabla y hacer que el `DROP` se quede esperando). Si el backend está corriendo, deténgalo: `docker compose stop backend`.
2. Ejecute con **Alt+X**, **en este orden** y cada uno en la BD `chibchaweb`:

   | Paso | Script | Qué hace | Resultado esperado |
   |---|---|---|---|
   | 1 | `01_create.sql` | Borra y crea la extensión `pgcrypto`, las 21 tablas, los índices y los comentarios del diccionario | Sin errores. Los avisos `NOTICE: table ... does not exist, skipping` (la primera vez) o `drop cascades to view ...` son normales. |
   | 2 | `02_datos.sql` | Datos de prueba: 19 usuarios, 10 suscripciones, 26 pagos, tarjetas cifradas | Sin errores |
   | 3 | `03_procedimientos_triggers.sql` | Funciones de trigger, 13 triggers, `fn_monto_periodo`, 4 procedimientos, 3 vistas y la vista materializada | Sin errores |
   | 4 | `05_roles.sql` | Los 5 roles `rol_*` y sus permisos | Sin errores |

   El orden importa: `02` necesita las tablas de `01`; `03` crea la vista materializada con los datos de `02`; y `05` da permisos sobre las vistas de `03`. `04_pruebas.sql` **no** va en esta secuencia (ver la sección 7).

3. Compruebe en un editor nuevo (**SQL Editor → New SQL script**, o **Ctrl+]**):
   ```sql
   SELECT (SELECT count(*) FROM usuario)                AS usuarios,      -- 19
          (SELECT count(*) FROM suscripcion)            AS suscripciones, -- 10
          (SELECT count(*) FROM pg_trigger WHERE tgname LIKE 'trg\_%') AS triggers,  -- 13
          (SELECT count(*) FROM pg_roles WHERE rolname LIKE 'rol\_%')  AS roles;     -- 5
   ```
4. Para ver las tablas, vistas y funciones nuevas en el navegador de la izquierda, haga clic derecho sobre la conexión → **Refresh** (F5).

**Alternativa sin DBeaver** (equivalente y más rápida): `docker compose exec db psql -U chibcha -d chibchaweb -f /database/00_reset.sql`. Y para empezar con el volumen vacío, como en el primer arranque: `docker compose down -v` y luego `docker compose up -d db` (ojo: `down -v` borra todos los volúmenes del proyecto).

## 6. Ejecutar las pruebas automáticas (`pruebas.sql`)

`pruebas.sql` corre 97 casos. Cada uno se ejecuta en una subtransacción que se deshace, y todo el archivo está dentro de `BEGIN … ROLLBACK`, así que **no deja cambios**. Pero los casos esperan exactamente los datos de `02_datos.sql`. Si la BD tiene los datos de volumen de `06` o cambios hechos a mano, algunos casos van a fallar aunque la BD esté bien. Por eso conviene correrlo en una BD aparte:

1. En un editor sobre la conexión (cualquier base), ejecute con **Ctrl+Enter**:
   ```sql
   DROP DATABASE IF EXISTS chibchaweb_pruebas;
   CREATE DATABASE chibchaweb_pruebas;
   ```
   (Si `DROP DATABASE` dice que la base está en uso, cierre los editores que apunten a `chibchaweb_pruebas` y repita.)
2. Refresque la conexión (F5). Ahora aparece `chibchaweb_pruebas` (por eso se marcó *Show all databases*).
3. Repita la sección 5, paso 2 (`01` → `02` → `03` → `05`), pero con la base activa **`chibchaweb_pruebas`** (selector **Ctrl+0**).
4. Abra `pruebas.sql`, con `chibchaweb_pruebas` como base activa, y ejecútelo con **Alt+X**. Tarda unos segundos.
5. Lea el resultado en las tres últimas pestañas de resultados, que son, en este orden:
   - los casos que fallaron (`grupo, caso, detalle`): debe estar vacía;
   - el resumen por grupo (`grupo, pasaron, fallaron`): Restricciones, RF-07…, RN-11…RN-19, RNF-03 roles, T04 índices, T05…;
   - el total (`total, pasaron, fallaron`): `97 | 97 | 0`.
6. Si algún caso falla, la última sentencia antes del `ROLLBACK` lanza el error `N caso(s) de prueba fallaron`, y DBeaver detiene el script. La pestaña de casos fallados dice cuál falló y por qué (columna `detalle`). Para cerrar la transacción que quedó abierta, ejecute `ROLLBACK;` con **Ctrl+Enter**.
7. Al terminar puede borrar la BD de pruebas desde otra base: `DROP DATABASE chibchaweb_pruebas;`.

**Alternativa sin DBeaver** (hace los pasos 1 a 7 solo, en una BD temporal): `docker compose exec db bash /database/probar.sh`.

## 7. Los demás scripts

| Script | ¿Alt+X en DBeaver? | Cómo usarlo |
|---|---|---|
| `06_datos_volumen.sql` | **Sí** | Carga unos 2 000 clientes, 5 000 suscripciones, 61 000 pagos y 3 000 tickets (T04). Se corre **una sola vez**, justo después de la sección 5, en `chibchaweb`. Tarda de 10 a 30 segundos. Al final muestra una pestaña con las filas por tabla: `usuario 2019`, `suscripcion 5010`, `pago 61145`, `ticket 3008`, `movimiento_ticket 3102`, `comision 127`, `cheque 116`. Si se corre dos veces sin reiniciar, falla por datos repetidos: reinicie con la sección 5. Después de cargarlo, ejecute `VACUUM ANALYZE;` con **Ctrl+Enter** (con auto-commit, porque `VACUUM` no corre dentro de una transacción). |
| `rendimiento_consultas.sql` | No (tiene `\echo`) | Ponga el cursor en cada `EXPLAIN (ANALYZE, BUFFERS) …` y ejecútelo con **Ctrl+Enter**: el plan sale como texto en la pestaña de resultados. También puede seleccionar solo el `SELECT` y usar **Ctrl+Shift+E** (*Explain execution plan*), que lo dibuja como árbol. Tiene sentido después de cargar `06`. El análisis está en [`rendimiento.md`](rendimiento.md). |
| `04_pruebas.sql` | No | Es una demostración manual: se ejecuta **sentencia por sentencia** con **Ctrl+Enter**. Las sentencias marcadas `DEBE FALLAR` muestran un error a propósito (es la regla funcionando). Cambia datos: al terminar, reinicie con la sección 5. |
| `generar_diccionario.sql` | No | Genera la sección 1 del diccionario de datos en Markdown y necesita `psql`: `docker compose exec db psql -U chibcha -d chibchaweb -At -f /database/generar_diccionario.sql`. |
| `00_reset.sql` | No (usa `\ir`) | Ver la sección 5. |
| `probar.sh` | No (es bash) | `docker compose exec db bash /database/probar.sh` (ver la sección 6). |

## 8. Consultas para comprobar que todo funciona

Se ejecutan en `chibchaweb` con **Ctrl+Enter**, una por una.

```sql
-- Vistas de T05
SELECT * FROM v_comision_detalle WHERE mes = '2026-09' ORDER BY distribuidor;
SELECT * FROM v_bandeja_tickets WHERE orden_nivel = 1 ORDER BY fecha_creacion;
SELECT * FROM v_suscripciones_por_vencer WHERE fecha_corte <= DATE '2026-11-10' ORDER BY fecha_corte;
SELECT fn_monto_periodo(2, 3);        -- Chibcha-Oro (paquete 2), plan Semestral (plan 3)

-- Vista materializada: se actualiza a mano
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_resumen_mensual;
SELECT * FROM mv_resumen_mensual ORDER BY mes DESC, paquete, plan;

-- Un procedimiento (RF-08). El cuarto parámetro es INOUT: se pasa NULL y
-- DBeaver muestra el resultado (EXITOSO, FALLIDO o TARJETA_VENCIDA) en la grilla.
CALL pr_registrar_renovacion(1, 'VISA-AUT-DEMO', DATE '2026-11-10', NULL);

-- Un trigger que debe fallar (RN-16: las bajas son lógicas)
DELETE FROM usuario WHERE id = 12;    -- ERROR: ... las bajas son lógicas ...
```

`CALL` y las sentencias que cambian datos se guardan de inmediato si la conexión está en auto-commit. Para dejar la BD como estaba, reinicie con la sección 5.

### Probar los roles (RNF-03)

Los roles son `NOLOGIN`: no se usan para conectarse, sino que se "toman" con `SET ROLE` dentro de la misma conexión. Ejecute, una por una:

```sql
SET ROLE rol_soporte;
SELECT count(*) FROM v_bandeja_tickets;   -- funciona
SELECT * FROM tarjeta_credito;            -- ERROR: permission denied for table tarjeta_credito
RESET ROLE;                               -- volver a chibcha
```

Si deja la conexión con un `SET ROLE` sin `RESET ROLE`, los scripts siguientes fallan por permisos. En ese caso ejecute `RESET ROLE;` o desconecte y vuelva a conectar (botón *Disconnect* / *Connect*, o *Invalidate/Reconnect*).

## 9. Problemas comunes

| Síntoma | Causa | Solución |
|---|---|---|
| `syntax error at or near "\"` | Se ejecutó en DBeaver un script con comandos de `psql` (`00_reset.sql`, `rendimiento_consultas.sql`, `generar_diccionario.sql`) | Ver la tabla de la sección 7 |
| `unterminated dollar-quoted string` o un `CREATE FUNCTION` cortado | DBeaver partió el script en una línea en blanco | Poner *Blank line is statement delimiter* en **Never** (sección 2) |
| Aparece la ventana *Bind parameters* | DBeaver tomó un `:` como parámetro | Desactivar *Enable parameters processing* (sección 2) o pulsar *Ignore* |
| Tildes y eñes raras (`MÃ©ndez`) | El archivo se abrió como Cp1252 | Poner la codificación del workspace en UTF-8 (sección 2), cerrar el editor, abrir el archivo de nuevo y reiniciar la BD |
| `01_create.sql` se queda "ejecutando" sin terminar | Otra sesión tiene bloqueada una tabla (pestaña de datos abierta, backend, otro editor con una transacción abierta) | Cerrar esas pestañas, ejecutar `ROLLBACK;` en los otros editores, detener el backend; o desde otra base: `SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'chibchaweb' AND pid <> pg_backend_pid();` |
| `current transaction is aborted, commands ignored until end of transaction block` | Una sentencia falló dentro de un `BEGIN` (por ejemplo en `pruebas.sql` o `06_datos_volumen.sql`) | Ejecutar `ROLLBACK;` con Ctrl+Enter y corregir antes de repetir |
| Los cambios no aparecen en otra conexión o en el backend | La conexión está en modo de transacción manual | Pulsar *Commit* o pasar a *Auto-Commit* (sección 2) |
| `permission denied` en un script que antes funcionaba | Quedó activo un `SET ROLE` | `RESET ROLE;` |
| `Connection refused` en `localhost:5433` | El contenedor no está arriba o usa otro puerto | `docker compose up -d db` y revisar `docker compose ps`; si se definió `POSTGRES_PORT`, usar ese puerto |
| `relation "v_comision_detalle" does not exist` | La BD se creó con scripts anteriores a T05 | Reiniciar con la sección 5 |
| `06_datos_volumen.sql` falla con `duplicate key` | Ya se habían cargado los datos de volumen | Reiniciar con la sección 5 y volver a cargarlo |

## 10. Si se usa un PostgreSQL instalado en el equipo (sin Docker)

Los pasos son los mismos. Cambian los datos de la conexión: host `localhost`, el puerto de esa instalación (normalmente `5432`), y un usuario con permisos para crear extensiones y roles (por ejemplo `postgres`). Primero hay que crear la base vacía: `CREATE DATABASE chibchaweb ENCODING 'UTF8';`. La extensión `pgcrypto` viene con PostgreSQL, y `01_create.sql` la crea sola.
