# Base de datos

Base de datos de ChibchaWeb para el proyecto de Bases de Datos Avanzadas (rama `base-datos`). El detalle de cada tabla y columna, y qué objeto implementa cada regla, está en el [diccionario de datos](bd/diccionario-datos.md). Las reglas que cambian respecto al prototipo de FIS están en [`bd/adaptacion-bd.md`](bd/adaptacion-bd.md).

## Motor y scripts

- **Motor:** PostgreSQL 16, con la extensión `pgcrypto`.
- **Fuente de verdad del esquema:** la carpeta `database/`. Los archivos de `docs/historico/` son del prototipo de FIS y ya no se usan.

| Script | Contenido | ¿Se puede repetir? |
|---|---|---|
| `00_reset.sql` | Aplica `01`, `02`, `03` y `05` en orden con `\ir` (psql). Vuelve a crear la BD desde cero. | Sí |
| `01_create.sql` | Extensión `pgcrypto`, 21 tablas, PK, FK, UNIQUE, CHECK, 10 índices y los `COMMENT ON` del diccionario. Empieza con `DROP TABLE ... CASCADE`. | Sí (borra los datos) |
| `02_datos.sql` | Datos de prueba con fecha de referencia 2026-11-02: 19 usuarios (distribuidores 1–5, empleados 6–11, clientes 12–19), 10 suscripciones, 26 pagos y tarjetas cifradas. | Solo después de `01` |
| `03_procedimientos_triggers.sql` | 9 funciones de trigger (RN-11 a RN-19, 13 triggers), la función `fn_monto_periodo`, 4 procedimientos (`pr_contratar_hosting`, `pr_registrar_renovacion`, `pr_calcular_comisiones`, `pr_escalar_ticket`), 3 vistas (`v_comision_detalle`, `v_bandeja_tickets`, `v_suscripciones_por_vencer`) y la vista materializada `mv_resumen_mensual`. | Sí (`CREATE OR REPLACE`) |
| `04_pruebas.sql` | Demostración manual de restricciones, procedimientos y triggers. Se corre sentencia por sentencia; las marcadas "DEBE FALLAR" fallan a propósito. | No (cambia datos) |
| `pruebas.sql` | Batería automática: cada caso corre en una subtransacción que se deshace y al final muestra cuántos pasaron y cuántos fallaron. | Sí (no deja cambios) |
| `probar.sh` | Crea una BD temporal, aplica `00_reset.sql`, corre `pruebas.sql` y borra la BD. Sale con error si falla algún caso. | Sí |
| `05_roles.sql` | 5 roles `NOLOGIN` (`rol_cliente`, `rol_distribuidor`, `rol_administrativo`, `rol_soporte`, `rol_tareas`) y sus `GRANT` sobre tablas, procedimientos y vistas (RNF-03). | Sí |
| `generar_diccionario.sql` | Consulta de solo lectura que genera la sección 1 del diccionario de datos desde el catálogo. | Sí |
| `06_datos_volumen.sql` | Datos de volumen para medir rendimiento: unos 2 000 clientes, 5 000 suscripciones, 61 000 pagos, 3 000 tickets y 127 comisiones. Semilla fija. No se monta en initdb. | Solo una vez después de `00_reset.sql` |
| `rendimiento_consultas.sql` | `EXPLAIN (ANALYZE, BUFFERS)` de 16 consultas críticas, 6 de ellas sobre las vistas de T05. Solo lee. El análisis está en [`bd/rendimiento.md`](bd/rendimiento.md). | Sí |

Orden de aplicación: `01` → `02` → `03` → `05`. Los `.sql` van en UTF-8 con finales de línea LF (`.gitattributes`).

## Cómo levantar y reiniciar la BD

```bash
# Desde cero (borra el volumen datos_bd y vuelve a ejecutar los scripts)
docker compose down -v
docker compose up -d db

# Pruebas automáticas (en una BD temporal; no toca chibchaweb)
docker compose exec db bash /database/probar.sh

# Reiniciar los datos sin borrar el volumen
docker compose exec db psql -U chibcha -d chibchaweb -f /database/00_reset.sql

# Datos de volumen y planes de ejecución (T04)
docker compose exec db psql -U chibcha -d chibchaweb -v ON_ERROR_STOP=1 -f /database/06_datos_volumen.sql
docker compose exec db psql -U chibcha -d chibchaweb -f /database/rendimiento_consultas.sql

# Conexión desde el equipo (psql, DBeaver, pgAdmin)
psql -h localhost -p 5433 -U chibcha -d chibchaweb      # clave: chibcha123
```

El servicio `db` de `docker-compose.yml` monta `01`, `02`, `03` y `05` en `/docker-entrypoint-initdb.d/`, que PostgreSQL ejecuta **solo cuando el volumen está vacío**. Por eso un cambio en los scripts no se ve hasta que se reinicia la BD con alguno de los dos primeros comandos. La carpeta `database/` completa también queda montada en `/database`.

Para ejecutar los scripts desde DBeaver, ver [`bd/ejecutar-scripts-dbeaver.md`](bd/ejecutar-scripts-dbeaver.md).

> `docker compose down -v` borra **todos** los volúmenes del proyecto, también `node_modules_front`. Si solo se quiere reiniciar la BD, es mejor usar `00_reset.sql`.

## Modelo relacional

| Área | Tablas |
|---|---|
| Catálogos | `rol`, `rol_operacion`, `franquicia`, `paquete_hosting`, `plan_pago`, `nivel_servicio` |
| Cuentas y perfiles | `usuario`, `distribuidor`, `empleado`, `cuenta_acceso`, `direccion`, `medio_pago`, `tarjeta_credito`, `cliente` |
| Hospedaje | `sitio_web`, `suscripcion` |
| Facturación y comisiones | `comision`, `pago`, `cheque` |
| Soporte técnico | `ticket`, `movimiento_ticket` |

Las tablas `solicitud_dominio`, `proceso_migracion` y `entrada_log` del prototipo de FIS **no existen** en esta BD.

## Patrones de mapeo relacional

| Patrón | Dónde |
|---|---|
| Llave primaria sustituta | `id SERIAL` en cada tabla raíz. `rol_operacion` usa una PK compuesta `(id_rol, operacion)`. |
| Herencia por tabla de clase | `usuario` → `cliente` / `empleado` / `distribuidor` (discriminador `usuario.tipo`); `medio_pago` → `tarjeta_credito` (discriminador `medio_pago.tipo = 'TARJETA'`). La subclase usa como PK y FK el mismo `id` de la superclase. |
| Relación 1:N | FK en el hijo, por ejemplo `suscripcion.id_titular`, `pago.id_suscripcion`, `movimiento_ticket.id_ticket`. |
| Relación 1:1 (composición) | FK con `UNIQUE`: `cliente.id_residencia`, `cliente.id_facturacion`, `cliente.id_medio_pago`, `suscripcion.id_sitio`, `cheque.id_comision`, `cuenta_acceso.id_titular`. |
| Valor dependiente | `rol_operacion` guarda las operaciones de cada rol. |
| Enumeraciones | `VARCHAR` con `CHECK ... IN (...)` y los literales exactos (`plataforma`, `estado`, `categoria`, ...). Los catálogos con valores fijados por las reglas (franquicias, paquetes, planes y niveles) son tablas con `CHECK`. |
| Bajas lógicas | `usuario.activo` y `suscripcion.activa`. Ninguna FK tiene `ON DELETE CASCADE`: todas son `ON DELETE RESTRICT`. |
| Vistas | `v_comision_detalle`, `v_bandeja_tickets` y `v_suscripciones_por_vencer` juntan las consultas de RF-09/RF-10/RF-11, RF-13 y RF-08. `mv_resumen_mensual` guarda los ingresos por mes, paquete y plan y se actualiza con `REFRESH MATERIALIZED VIEW CONCURRENTLY mv_resumen_mensual;`. |
| Reglas en la BD | `CHECK` de RN-01 a RN-10, triggers de RN-11 a RN-19 y procedimientos de RF-07, RF-08, RF-09 y RF-14. Los errores de negocio se lanzan con `RAISE EXCEPTION` (SQLSTATE `P0001`) y un mensaje en español. |

## Tarjeta de crédito (RNF-02)

- El número se cifra en la BD con `pgcrypto`:
  - escritura: `encode(pgp_sym_encrypt(<numero>, <clave>, 'cipher-algo=aes256'), 'base64')` en `tarjeta_credito.numero_cifrado`, con `algoritmo_cifrado = 'AES-256'` y `ultimos_digitos` con los 4 últimos;
  - lectura: `pgp_sym_decrypt(decode(numero_cifrado, 'base64'), <clave>)`.
- La clave de desarrollo es la variable `CLAVE_PGP` (por defecto `chibcha-demo-2026`). No se guarda en la BD.
- El código de seguridad **no tiene columna**: solo se usa para validar el cobro y nunca se guarda.

## Seguridad (RNF-03)

`05_roles.sql` parte de `REVOKE ALL ... FROM PUBLIC` y da a cada rol solo las tablas y procedimientos de su actor. Se comprueba desde psql:

```sql
SET ROLE rol_soporte;
SELECT * FROM ticket;            -- funciona
SELECT * FROM tarjeta_credito;   -- ERROR: permission denied
RESET ROLE;
```

La matriz de permisos por rol está en el [diccionario de datos](bd/diccionario-datos.md#24-roles-rnf-03).
