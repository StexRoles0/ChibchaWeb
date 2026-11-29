# Diccionario de datos — ChibchaWeb (Bases de Datos Avanzadas)

Este documento describe la base de datos de la rama `base-datos`, tal como la crean los scripts de `database/` (PostgreSQL 16). Tiene tres partes:

1. [Tablas y columnas](#1-tablas-y-columnas): una tabla por cada tabla de la BD, con tipo, nulidad, valor por defecto, restricciones, regla y descripción.
2. [Procedimientos, funciones de trigger y roles](#2-procedimientos-funciones-de-trigger-y-roles), con los índices y las vistas de consulta (2.5).
3. [Matriz regla → objeto de BD](#3-matriz-regla--objeto-de-bd): qué restricción, trigger, procedimiento o rol implementa cada regla.

**Cómo se mantiene.** Las descripciones salen de los `COMMENT ON TABLE/COLUMN` del final de `database/01_create.sql`. La sección 1 se regenera con:

```bash
psql -h localhost -p 5433 -U chibcha -d chibchaweb -At -f database/generar_diccionario.sql
```

y se pega en lugar de la sección 1 actual. Si se agrega o cambia una columna, primero se actualiza su `COMMENT ON COLUMN` en `01_create.sql` y después se regenera. Las secciones 2 y 3 se mantienen a mano.

**Convenciones.**

- Nombres en `snake_case` y en español. Cada tabla raíz tiene `id SERIAL` como llave primaria.
- **Herencia por tabla de clase:** `cliente`, `empleado` y `distribuidor` usan como PK el mismo `id` de `usuario` (discriminador `usuario.tipo`); `tarjeta_credito` usa el mismo `id` de `medio_pago` (discriminador `medio_pago.tipo`).
- Las llaves foráneas se llaman `id_<rol>` y todas son `ON DELETE RESTRICT`: las bajas son lógicas (`usuario.activo`, `suscripcion.activa`), nunca físicas.
- Las enumeraciones son `VARCHAR` con un `CHECK ... IN (...)` que lista los literales exactos.
- El dinero es `NUMERIC` en USD. Las fechas y horas son `TIMESTAMP` sin zona.
- "Regla" lista los códigos RN/RF/RNF de la Entrega 1 que aparecen en la descripción de la columna. La [matriz](#3-matriz-regla--objeto-de-bd) da el detalle.

**Resumen por área (21 tablas).**

| Área | Tablas |
|---|---|
| Catálogos | `rol`, `rol_operacion`, `franquicia`, `paquete_hosting`, `plan_pago`, `nivel_servicio` |
| Cuentas y perfiles | `usuario`, `distribuidor`, `empleado`, `cuenta_acceso`, `direccion`, `medio_pago`, `tarjeta_credito`, `cliente` |
| Hospedaje | `sitio_web`, `suscripcion` |
| Facturación y comisiones | `comision`, `pago`, `cheque` |
| Soporte técnico | `ticket`, `movimiento_ticket` |

## 1. Tablas y columnas

<!-- Desde aquí hasta la sección 2 se genera con database/generar_diccionario.sql -->

### rol

Catálogo de roles de empleado (Administrador, Gestión, Soporte, Facturación, Comercial).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('rol_id_seq')` | PK |  | Identificador del rol. |
| `nombre` | character varying(40) | No |  | UNIQUE |  | Nombre del rol; único. |

### rol_operacion

Operaciones que habilita cada rol de empleado (relación 1:N con rol).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id_rol` | integer | No |  | FK → rol ON DELETE RESTRICT |  | Rol al que pertenece la operación. |
| `operacion` | character varying(60) | No |  |  |  | Código de la operación, por ejemplo CALCULAR_COMISIONES o ATENDER_TICKETS. |

Restricciones de tabla: `rol_operacion_pkey` PRIMARY KEY (id_rol, operacion)

### franquicia

Catálogo de franquicias de tarjeta aceptadas (RN-07).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('franquicia_id_seq')` | PK |  | Identificador de la franquicia. |
| `nombre` | character varying(20) | No |  | UNIQUE<br>CHECK (nombre IN ('VISA', 'MASTERCARD', 'DINERS')) | RN-07 | VISA, MASTERCARD o DINERS (RN-07). |
| `patron_numero` | character varying(100) | No |  |  |  | Expresión regular que valida el número de tarjeta de la franquicia. |

### paquete_hosting

Catálogo de paquetes de hosting (RN-03).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('paquete_hosting_id_seq')` | PK |  | Identificador del paquete. |
| `nombre` | character varying(40) | No |  | UNIQUE<br>CHECK (nombre IN ('Chibcha-Platino', 'Chibcha-Plata', 'Chibcha-Oro')) | RN-03 | Chibcha-Platino, Chibcha-Plata o Chibcha-Oro (RN-03). |
| `tarifa_mensual` | numeric(10,2) | No |  | CHECK (tarifa_mensual > 0) |  | Tarifa mensual en USD; mayor que cero. |
| `descripcion` | text | Sí |  |  |  | Descripción comercial del paquete. |

### plan_pago

Catálogo de planes de pago (RN-06).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('plan_pago_id_seq')` | PK |  | Identificador del plan. |
| `nombre` | character varying(20) | No |  | UNIQUE |  | Mensual, Trimestral, Semestral o Anual. |
| `meses` | smallint | No |  | CHECK (meses IN (1, 3, 6, 12)) | RN-06 | Duración del periodo: 1, 3, 6 o 12 meses (RN-06). |
| `descuento` | numeric(4,2) | No |  | CHECK ((descuento >= 0) AND (descuento <= 1)) |  | Descuento del plan como fracción entre 0 y 1 (0.15 = 15 %). |

### nivel_servicio

Catálogo de los tres niveles de soporte técnico (RN-10).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('nivel_servicio_id_seq')` | PK |  | Identificador del nivel. |
| `nombre` | character varying(40) | No |  | UNIQUE |  | Nombre del nivel: Soporte, Gestión o Desarrollo. |
| `orden` | smallint | No |  | UNIQUE<br>CHECK ((orden >= 1) AND (orden <= 3)) | RN-10 | Posición del nivel, de 1 a 3; única (RN-10). |
| `es_ultimo` | boolean | No | `false` |  |  | Verdadero en el último nivel: desde allí no se escala. |

### usuario

Datos comunes de todo usuario. Superclase de cliente, empleado y distribuidor (herencia por tabla de clase).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('usuario_id_seq')` | PK |  | Identificador del usuario; lo comparten cliente, empleado o distribuidor. |
| `tipo` | character varying(15) | No |  | CHECK (tipo IN ('CLIENTE', 'EMPLEADO', 'DISTRIBUIDOR')) |  | Discriminador de la herencia: CLIENTE, EMPLEADO o DISTRIBUIDOR. |
| `nombre` | character varying(120) | No |  |  |  | Nombre completo o razón social. |
| `correo` | character varying(120) | No |  | UNIQUE | RN-01 | Correo electrónico; único entre todos los usuarios (RN-01). |
| `telefono` | character varying(20) | Sí |  |  |  | Teléfono de contacto (opcional). |
| `activo` | boolean | No | `true` |  |  | Baja lógica: falso cuando el usuario se da de baja. Nunca se borra la fila. |
| `fecha_registro` | timestamp without time zone | No | `CURRENT_TIMESTAMP` |  |  | Fecha y hora de creación del registro. |
| `fecha_modificacion` | timestamp without time zone | No | `CURRENT_TIMESTAMP` |  |  | Fecha y hora de la última modificación. |
Índices adicionales: `idx_usuario_nombre` (lower(nombre))
Triggers: `trg_baja_logica_usuario` → `fn_impedir_borrado()`; `trg_fecha_modificacion` → `fn_fecha_modificacion()`

### distribuidor

Subclase de usuario: distribuidor que refiere clientes y recibe comisiones.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No |  | PK<br>FK → usuario ON DELETE RESTRICT |  | Mismo id del usuario (herencia por tabla de clase). |
| `documento` | character varying(20) | No |  | UNIQUE |  | NIT o documento del distribuidor; único. |
| `codigo` | character varying(20) | No |  | UNIQUE | RN-02 | Código de referido que usan sus clientes al registrarse; obligatorio y único (RN-02). |
Triggers: `trg_baja_logica_distribuidor` → `fn_impedir_borrado()`

### empleado

Subclase de usuario: empleado de ChibchaWeb con un rol.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No |  | PK<br>FK → usuario ON DELETE RESTRICT |  | Mismo id del usuario (herencia por tabla de clase). |
| `documento` | character varying(20) | No |  | UNIQUE |  | Documento de identidad del empleado; único. |
| `id_rol` | integer | No |  | FK → rol ON DELETE RESTRICT |  | Rol del empleado, que define sus operaciones. |
Triggers: `trg_baja_logica_empleado` → `fn_impedir_borrado()`

### cuenta_acceso

Vínculo 1:1 entre un usuario y su identidad en el proveedor externo de autenticación.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('cuenta_acceso_id_seq')` | PK |  | Identificador de la cuenta. |
| `id_titular` | integer | No |  | UNIQUE<br>FK → usuario ON DELETE RESTRICT |  | Usuario dueño de la cuenta; único (una cuenta por usuario). |
| `identificador_externo` | character varying(255) | No |  |  |  | Identificador del usuario en el proveedor (sub); único junto con el proveedor. |
| `proveedor` | character varying(50) | No |  |  |  | Proveedor de identidad, por ejemplo google. |
| `fecha_vinculacion` | timestamp without time zone | No | `CURRENT_TIMESTAMP` |  |  | Fecha y hora en que se vinculó la cuenta. |
| `ultimo_acceso` | timestamp without time zone | Sí |  |  |  | Fecha y hora del último inicio de sesión. |

Restricciones de tabla: `cuenta_acceso_proveedor_identificador_externo_key` UNIQUE (proveedor, identificador_externo)

### direccion

Dirección postal. Cada cliente tiene una de residencia y otra de facturación.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('direccion_id_seq')` | PK |  | Identificador de la dirección. |
| `linea` | character varying(150) | No |  |  |  | Calle, número y complemento. |
| `ciudad` | character varying(80) | No |  |  |  | Ciudad. |
| `codigo_postal` | character varying(10) | No |  |  |  | Código postal. |
| `pais` | character varying(60) | No |  |  |  | País. |

### medio_pago

Medio de pago del cliente. Superclase de tarjeta_credito (herencia por tabla de clase).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('medio_pago_id_seq')` | PK |  | Identificador del medio de pago; lo comparte tarjeta_credito. |
| `tipo` | character varying(15) | No |  | CHECK (tipo = 'TARJETA') |  | Discriminador de la herencia; hoy solo TARJETA. |

### tarjeta_credito

Subclase de medio_pago: tarjeta de crédito con el número cifrado (RNF-02). El código de seguridad no se guarda.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No |  | PK<br>FK → medio_pago ON DELETE RESTRICT |  | Mismo id del medio de pago (herencia por tabla de clase). |
| `numero_cifrado` | text | No |  |  | RNF-02 | Número cifrado con pgcrypto: base64(pgp_sym_encrypt(numero, clave, 'cipher-algo=aes256')) (RNF-02). |
| `algoritmo_cifrado` | character varying(20) | No |  |  |  | Algoritmo con que se cifró el número, por ejemplo AES-256. |
| `ultimos_digitos` | character(4) | No |  | CHECK (ultimos_digitos ~ '^[0-9]{4}$') |  | Últimos 4 dígitos en claro, para mostrar la tarjeta enmascarada. |
| `vencimiento` | date | No |  |  | RN-12 | Fecha de vencimiento; no se registran pagos posteriores a ella (RN-12). |
| `id_franquicia` | integer | No |  | FK → franquicia ON DELETE RESTRICT | RN-07 | Franquicia de la tarjeta (RN-07). |

### cliente

Subclase de usuario: cliente que contrata hosting.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No |  | PK<br>FK → usuario ON DELETE RESTRICT |  | Mismo id del usuario (herencia por tabla de clase). |
| `id_residencia` | integer | No |  | UNIQUE<br>FK → direccion ON DELETE RESTRICT |  | Dirección de residencia (composición 1:1); distinta de la de facturación. |
| `id_facturacion` | integer | No |  | UNIQUE<br>FK → direccion ON DELETE RESTRICT |  | Dirección de facturación (composición 1:1); distinta de la de residencia. |
| `id_medio_pago` | integer | No |  | UNIQUE<br>FK → medio_pago ON DELETE RESTRICT |  | Medio de pago del cliente (composición 1:1). |
| `id_distribuidor` | integer | Sí |  | FK → distribuidor ON DELETE RESTRICT | RN-11 | Distribuidor que lo refirió (opcional). Es la base de las comisiones (RN-11). |

Restricciones de tabla: `cliente_check` CHECK (id_residencia <> id_facturacion)
Índices adicionales: `idx_cliente_distribuidor` (id_distribuidor)
Triggers: `trg_baja_logica_cliente` → `fn_impedir_borrado()`

### sitio_web

Sitio web alojado en ChibchaWeb.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('sitio_web_id_seq')` | PK |  | Identificador del sitio. |
| `subdominio` | character varying(120) | No |  | UNIQUE |  | Subdominio completo asignado, <sitio>.chibchaweb.co; único y en minúsculas. |
| `dominio_propio` | character varying(255) | Sí |  | UNIQUE |  | Dominio propio del cliente (opcional); único. |
| `plataforma` | character varying(10) | No |  | CHECK (plataforma IN ('WINDOWS', 'UNIX')) | RN-04 | Plataforma del servidor: WINDOWS o UNIX (RN-04). |

### suscripcion

Contrato de hosting de un cliente para un sitio, con su paquete y su plan (RN-08).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('suscripcion_id_seq')` | PK |  | Identificador de la suscripción. |
| `id_titular` | integer | No |  | FK → cliente ON DELETE RESTRICT | RN-08 | Cliente titular de la suscripción (RN-08). |
| `id_sitio` | integer | No |  | UNIQUE<br>FK → sitio_web ON DELETE RESTRICT | RN-08 | Sitio contratado; único: un sitio tiene una sola suscripción (RN-08). |
| `id_paquete` | integer | No |  | FK → paquete_hosting ON DELETE RESTRICT |  | Paquete de hosting contratado. |
| `id_plan` | integer | No |  | FK → plan_pago ON DELETE RESTRICT |  | Plan de pago contratado. |
| `fecha_inicio` | date | No |  |  |  | Fecha de inicio de la suscripción. |
| `fecha_corte` | date | No |  |  |  | Próxima fecha de cobro; no puede ser anterior a fecha_inicio. |
| `activa` | boolean | No | `true` |  | RN-05 | Baja lógica: falso si se canceló o no se pudo renovar (RN-05). |

Restricciones de tabla: `suscripcion_check` CHECK (fecha_corte >= fecha_inicio)
Índices adicionales: `idx_suscripcion_corte` (fecha_corte) WHERE activa; `idx_suscripcion_titular` (id_titular)
Triggers: `trg_baja_logica_suscripcion` → `fn_impedir_borrado()`

### comision

Comisión mensual de un distribuidor; una por distribuidor y mes (RN-09). Categoría y porcentaje los asigna el trigger RN-11.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('comision_id_seq')` | PK |  | Identificador de la comisión. |
| `id_beneficiario` | integer | No |  | FK → distribuidor ON DELETE RESTRICT |  | Distribuidor que recibe la comisión. |
| `fecha_inicio` | date | No |  | CHECK (EXTRACT(day FROM fecha_inicio) = 1) | RN-09 | Primer día del mes liquidado (RN-09). |
| `fecha_fin` | date | No |  |  |  | Último día del mes liquidado. |
| `clientes_referidos` | integer | No |  | CHECK (clientes_referidos >= 0) | RN-11 | Clientes activos referidos por el distribuidor al liquidar (trigger RN-11). |
| `nombre_categoria` | character varying(20) | No |  | CHECK (nombre_categoria IN ('BASICO', 'PREMIUM')) | RN-11 | BASICO o PREMIUM, según las suscripciones activas de sus referidos (trigger RN-11). |
| `porcentaje` | numeric(4,2) | No |  | CHECK ((porcentaje >= 0) AND (porcentaje <= 1)) | RN-11 | Porcentaje de comisión como fracción: 0.10 BASICO o 0.15 PREMIUM (trigger RN-11). |

Restricciones de tabla: `comision_check` CHECK (fecha_fin >= fecha_inicio); `comision_id_beneficiario_fecha_inicio_key` UNIQUE (id_beneficiario, fecha_inicio)
Triggers: `trg_categoria_comision` → `fn_categoria_comision()`

### pago

Cobro de un periodo de una suscripción, exitoso o fallido. Es la tabla de mayor movimiento.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('pago_id_seq')` | PK |  | Identificador del pago. |
| `id_suscripcion` | integer | No |  | FK → suscripcion ON DELETE RESTRICT |  | Suscripción cobrada. |
| `monto` | numeric(10,2) | No |  | CHECK (monto > 0) |  | Monto en USD: round(tarifa_mensual × meses × (1 − descuento), 2); mayor que cero. |
| `fecha` | timestamp without time zone | No | `CURRENT_TIMESTAMP` |  | RN-12 | Fecha y hora del cobro; no puede ser posterior al vencimiento de la tarjeta (RN-12). |
| `estado` | character varying(10) | No |  | CHECK (estado IN ('EXITOSO', 'FALLIDO')) |  | Resultado del cobro: EXITOSO o FALLIDO. |
| `referencia_franquicia` | character varying(100) | Sí |  |  |  | Autorización de la franquicia; solo en pagos EXITOSO. |
| `comisionado` | boolean | No | `false` |  |  | Verdadero cuando el pago ya se incluyó en una comisión. |
| `id_comision` | integer | Sí |  | FK → comision ON DELETE RESTRICT |  | Comisión que incluyó el pago; solo en pagos EXITOSO y comisionados. |

Restricciones de tabla: `pago_check` CHECK ((id_comision IS NULL) OR ((estado = 'EXITOSO') AND comisionado)); `pago_check1` CHECK ((estado = 'EXITOSO') OR (referencia_franquicia IS NULL))
Índices adicionales: `idx_pago_comision` (id_comision) WHERE (id_comision IS NOT NULL); `idx_pago_por_comisionar` (fecha) WHERE ((estado = 'EXITOSO') AND (NOT comisionado)); `idx_pago_suscripcion_estado` (id_suscripcion, estado)
Triggers: `trg_proteger_pago_comisionado` → `fn_proteger_pago_comisionado()`; `trg_validar_tarjeta_pago` → `fn_validar_tarjeta_pago()`

### cheque

Cheque con que se paga una comisión (RF-10); uno por comisión.

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('cheque_id_seq')` | PK |  | Identificador del cheque. |
| `id_comision` | integer | No |  | UNIQUE<br>FK → comision ON DELETE RESTRICT |  | Comisión pagada; única (un cheque por comisión). |
| `numero` | character varying(30) | No |  | UNIQUE |  | Número del cheque; único. |
| `beneficiario` | character varying(120) | No |  |  |  | Nombre del distribuidor a cuyo nombre se gira. |
| `monto` | numeric(12,2) | No |  | CHECK (monto > 0) |  | Monto en USD: round(base × porcentaje, 2) de la comisión; mayor que cero. |
| `fecha_emision` | date | No |  |  |  | Fecha de emisión del cheque. |
Triggers: `trg_validar_cheque` → `fn_validar_cheque()`

### ticket

Novedad o problema reportado por un usuario (RF-12). Nivel y estado solo cambian con un movimiento (RN-14).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('ticket_id_seq')` | PK |  | Identificador del ticket. |
| `id_reportante` | integer | No |  | FK → usuario ON DELETE RESTRICT |  | Usuario (cliente o empleado) que reportó el ticket. |
| `id_sitio_afectado` | integer | Sí |  | FK → sitio_web ON DELETE RESTRICT |  | Sitio afectado (opcional). |
| `id_nivel_actual` | integer | No |  | FK → nivel_servicio ON DELETE RESTRICT | RN-13, RN-14 | Nivel de servicio actual; lo actualiza el trigger RN-14 y nunca baja (RN-13). |
| `descripcion` | text | No |  |  |  | Descripción del problema. |
| `fecha_creacion` | timestamp without time zone | No | `CURRENT_TIMESTAMP` |  | RF-13 | Fecha y hora de creación; ordena la bandeja (RF-13). |
| `categoria` | character varying(15) | No |  | CHECK (categoria IN ('RENDIMIENTO', 'CORREO', 'BASE_DATOS', 'DOMINIO', 'OTRA')) |  | RENDIMIENTO, CORREO, BASE_DATOS, DOMINIO u OTRA. |
| `estado` | character varying(10) | No | `'ABIERTO'` | CHECK (estado IN ('ABIERTO', 'ESCALADO', 'RESUELTO')) | RN-14 | ABIERTO, ESCALADO o RESUELTO; lo actualiza el trigger RN-14. |
Índices adicionales: `idx_ticket_estado` (estado); `idx_ticket_fecha` (fecha_creacion)
Triggers: `trg_proteger_ticket` → `fn_proteger_ticket()`

### movimiento_ticket

Historial de atención de un ticket: cada escalamiento o resolución (RF-14, RF-15).

| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |
|---|---|---|---|---|---|---|
| `id` | integer | No | `nextval('movimiento_ticket_id_seq')` | PK |  | Identificador del movimiento. |
| `id_ticket` | integer | No |  | FK → ticket ON DELETE RESTRICT |  | Ticket al que pertenece el movimiento. |
| `id_responsable` | integer | No |  | FK → empleado ON DELETE RESTRICT |  | Empleado que registró el movimiento. |
| `id_nivel_resultante` | integer | No |  | FK → nivel_servicio ON DELETE RESTRICT | RN-13 | Nivel en que queda el ticket; no puede ser menor que el actual (RN-13). |
| `fecha` | timestamp without time zone | No | `CURRENT_TIMESTAMP` |  |  | Fecha y hora del movimiento. |
| `observacion` | text | Sí |  |  |  | Motivo del escalamiento o solución aplicada. |
| `estado_resultante` | character varying(10) | No |  | CHECK (estado_resultante IN ('ABIERTO', 'ESCALADO', 'RESUELTO')) |  | Estado en que queda el ticket: ABIERTO, ESCALADO o RESUELTO. |
Índices adicionales: `idx_movimiento_ticket` (id_ticket, fecha)
Triggers: `trg_actualizar_ticket` → `fn_actualizar_ticket()`; `trg_validar_nivel_ticket` → `fn_validar_nivel_ticket()`

<!-- Fin de la parte generada -->

## 2. Procedimientos, funciones de trigger y roles

Todos están en `database/03_procedimientos_triggers.sql` y `database/05_roles.sql`. Las pruebas automáticas de todos están en `database/pruebas.sql`. Los errores de negocio se lanzan con `RAISE EXCEPTION` (SQLSTATE `P0001`) y un mensaje en español. Todos corren como `SECURITY INVOKER`.

### 2.1 Procedimientos almacenados

| Procedimiento | Parámetros | Requerimiento | Qué hace | Tablas que escribe | Bloqueos |
|---|---|---|---|---|---|
| `pr_contratar_hosting` | `p_cliente INTEGER, p_subdominio VARCHAR, p_plataforma VARCHAR, p_paquete INTEGER, p_plan INTEGER, p_referencia VARCHAR` | RF-07 | Valida cliente activo, tarjeta vigente, paquete, plan, plataforma y subdominio libre; crea el sitio, la suscripción (`fecha_corte = hoy + meses`) y el primer pago `EXITOSO`. `p_referencia` NULL = cobro rechazado: aborta todo. | `sitio_web`, `suscripcion`, `pago` | `FOR UPDATE OF cliente` |
| `pr_registrar_renovacion` | `p_suscripcion INTEGER, p_referencia VARCHAR, p_fecha DATE DEFAULT current_date, INOUT p_resultado VARCHAR` | RF-08 | Cobra una suscripción cuyo corte llegó. Devuelve `EXITOSO` (pago y corte + meses), `FALLIDO` (pago fallido y suscripción inactiva) o `TARJETA_VENCIDA` (sin pago y suscripción inactiva). | `pago`, `suscripcion` | `FOR UPDATE OF suscripcion` |
| `pr_calcular_comisiones` | `p_mes DATE` (día 1 del mes) | RF-09 | Valida que el mes terminó y que no está liquidado; por cada distribuidor activo con pagos exitosos sin comisionar en el mes, inserta la comisión (el trigger RN-11 pone categoría y porcentaje) y marca los pagos. | `comision`, `pago` | `FOR UPDATE` de distribuidores activos (en orden de id) y de sus pagos del mes |
| `pr_escalar_ticket` | `p_ticket INTEGER, p_empleado INTEGER, p_motivo TEXT` | RF-14 | Valida motivo, empleado activo de Soporte, ticket no resuelto y que no esté en el último nivel; inserta un `movimiento_ticket` `ESCALADO` al nivel siguiente (los triggers RN-13 y RN-14 hacen el resto). | `movimiento_ticket` (y `ticket` vía trigger) | `FOR UPDATE OF ticket` |

La fórmula del monto de un periodo, `round(tarifa_mensual × meses × (1 − descuento), 2)`, vive en la función `fn_monto_periodo` (T05), que usan `pr_contratar_hosting` y `pr_registrar_renovacion`.

### 2.2 Triggers

| Trigger | Momento y evento | Tabla | Función | Regla | Qué hace |
|---|---|---|---|---|---|
| `trg_categoria_comision` | `BEFORE INSERT`, por fila | `comision` | `fn_categoria_comision()` | RN-11 | Cuenta las suscripciones activas y los clientes activos referidos por el distribuidor. Pone `PREMIUM` y `0.15` si las suscripciones activas pasan de 100; si no, `BASICO` y `0.10`. Sobrescribe lo que venga en el `INSERT`. |
| `trg_validar_tarjeta_pago` | `BEFORE INSERT`, por fila | `pago` | `fn_validar_tarjeta_pago()` | RN-12 | Rechaza el pago si su fecha es posterior al vencimiento de la tarjeta del titular de la suscripción. |
| `trg_validar_nivel_ticket` | `BEFORE INSERT`, por fila | `movimiento_ticket` | `fn_validar_nivel_ticket()` | RN-13 | Rechaza el movimiento si el nivel resultante tiene un `orden` menor que el nivel actual del ticket. |
| `trg_actualizar_ticket` | `AFTER INSERT`, por fila | `movimiento_ticket` | `fn_actualizar_ticket()` | RN-14 | Copia `id_nivel_resultante` y `estado_resultante` del movimiento a `ticket.id_nivel_actual` y `ticket.estado`. Antes pone la marca de sesión `chibcha.movimiento_ticket` y después la borra. |
| `trg_proteger_ticket` | `BEFORE UPDATE OF id_nivel_actual, estado`, por fila | `ticket` | `fn_proteger_ticket()` | RN-15 | Rechaza el cambio de nivel o estado si no lleva la marca de sesión de `fn_actualizar_ticket`. |
| `trg_baja_logica_usuario`, `trg_baja_logica_cliente`, `trg_baja_logica_empleado`, `trg_baja_logica_distribuidor`, `trg_baja_logica_suscripcion` | `BEFORE DELETE`, por fila | `usuario`, `cliente`, `empleado`, `distribuidor`, `suscripcion` | `fn_impedir_borrado()` | RN-16 | Rechaza el borrado y pide usar `activo = false` (o `activa = false`). |
| `trg_fecha_modificacion` | `BEFORE UPDATE`, por fila | `usuario` | `fn_fecha_modificacion()` | RN-17 | Si la fila cambia y la sentencia no trae `fecha_modificacion` nueva, la pone en la hora actual (nunca antes de `fecha_registro`). |
| `trg_validar_cheque` | `BEFORE INSERT OR UPDATE`, por fila | `cheque` | `fn_validar_cheque()` | RN-18 | Exige `fecha_emision >= comision.fecha_fin`, `monto = round(sum(pago.monto) × porcentaje, 2)` y `beneficiario` = nombre del distribuidor. |
| `trg_proteger_pago_comisionado` | `BEFORE UPDATE OR DELETE`, por fila | `pago` | `fn_proteger_pago_comisionado()` | RN-19 | Un pago con `id_comision` no cambia de monto, estado, suscripción ni comisión, y no se borra. |

### 2.3 Índices que no vienen de una PK o un UNIQUE

| Índice | Tabla y columnas | Para qué |
|---|---|---|
| `idx_suscripcion_corte` | `suscripcion (fecha_corte) WHERE activa` (parcial) | Buscar las suscripciones activas que vencen (RF-08). |
| `idx_pago_suscripcion_estado` | `pago (id_suscripcion, estado)` | Pagos de una suscripción por estado. |
| `idx_ticket_estado` | `ticket (estado)` | Tickets abiertos o escalados. |
| `idx_ticket_fecha` | `ticket (fecha_creacion)` | Orden de la bandeja y tickets del día. |
| `idx_cliente_distribuidor` | `cliente (id_distribuidor)` | Referidos de un distribuidor (RN-11, RF-09). |
| `idx_usuario_nombre` | `usuario (lower(nombre))` (de expresión) | Búsqueda por nombre sin distinguir mayúsculas (RF-06). |
| `idx_pago_por_comisionar` | `pago (fecha) WHERE estado = 'EXITOSO' AND NOT comisionado` (parcial) | Pagos del mes pendientes de comisionar en `pr_calcular_comisiones` (RF-09). T04. |
| `idx_pago_comision` | `pago (id_comision) WHERE id_comision IS NOT NULL` (parcial) | Base de una comisión: `trg_validar_cheque` (RN-18) y listado de comisiones (RF-09, RF-10). T04. |
| `idx_suscripcion_titular` | `suscripcion (id_titular)` | Suscripciones y sitios de un cliente. T04. |
| `idx_movimiento_ticket` | `movimiento_ticket (id_ticket, fecha)` | Historial de un ticket en orden. T04. |

Los planes de ejecución antes y después de los índices de T04, y los índices que se descartaron, están en [rendimiento.md](rendimiento.md).

### 2.4 Roles (RNF-03)

Los cinco son roles de grupo `NOLOGIN` creados por `05_roles.sql`. Parten de `REVOKE ALL ... FROM PUBLIC` y todos leen los catálogos.

| Rol | Actor | Permisos principales | Procedimiento que puede ejecutar |
|---|---|---|---|
| `rol_cliente` | Cliente | `SELECT, INSERT, UPDATE` en `usuario`, `cliente`, `direccion`, `medio_pago`, `tarjeta_credito`, `cuenta_acceso`; `SELECT, INSERT` en `sitio_web`, `suscripcion`, `pago`, `ticket`; `SELECT` en `distribuidor`, `movimiento_ticket` | `pr_contratar_hosting` |
| `rol_distribuidor` | Distribuidor | `SELECT` en `usuario`, `distribuidor`, `cliente`, `suscripcion`, `comision`, `pago`, `cheque` | — |
| `rol_administrativo` | Empleado administrativo | `SELECT, INSERT, UPDATE` en `usuario`, `empleado`, `distribuidor`, `cuenta_acceso`; `SELECT, INSERT` en `comision`, `cheque`; `SELECT, UPDATE` en `pago`; `SELECT` en `cliente`, `direccion`, `sitio_web`, `suscripcion` | `pr_calcular_comisiones` |
| `rol_soporte` | Empleado de soporte | `SELECT, UPDATE` en `ticket`; `SELECT, INSERT` en `movimiento_ticket`; `SELECT` en `usuario`, `empleado`, `sitio_web`. **Nada** sobre `tarjeta_credito` ni `pago`. | `pr_escalar_ticket` |
| `rol_tareas` | Tarea programada | `SELECT` en `cliente`, `tarjeta_credito`; `SELECT, UPDATE` en `suscripcion`; `SELECT, INSERT` en `pago` | `pr_registrar_renovacion` |

Permisos sobre las vistas y la función de T05: `v_comision_detalle` para `rol_administrativo` y `rol_distribuidor`; `v_bandeja_tickets` para `rol_soporte`; `v_suscripciones_por_vencer` para `rol_tareas` y `rol_administrativo`; `mv_resumen_mensual` para `rol_administrativo`; `EXECUTE` de `fn_monto_periodo` para `rol_cliente`, `rol_administrativo` y `rol_tareas`. Una vista se consulta con los permisos de su propietario, así que el rol no necesita permisos sobre las tablas que la forman. Por ahora `rol_distribuidor` ve las comisiones de todos los distribuidores; filtrar por el distribuidor de la sesión (RLS) le toca a T07.

T07 cambia esta tabla (RLS, permisos por columna y usuarios con `LOGIN`).

### 2.5 Función y vistas de consulta (T05)

Están al final de `03_procedimientos_triggers.sql`. Ninguna vista tiene `ORDER BY`: el orden lo pone la consulta que la usa. Los planes de ejecución con los datos de volumen están en [rendimiento.md](rendimiento.md#9-vistas-y-función-de-consulta-t05).

| Objeto | Tipo | Requerimiento | Qué devuelve | Uso típico |
|---|---|---|---|---|
| `fn_monto_periodo(p_paquete INTEGER, p_plan INTEGER)` | Función `STABLE`, `RETURNS NUMERIC(10,2)` | RF-07, RF-08 | `round(tarifa_mensual × meses × (1 − descuento), 2)`. Lanza un error si el paquete o el plan no existen. Es la única copia de la fórmula: la usan `pr_contratar_hosting`, `pr_registrar_renovacion` y `v_suscripciones_por_vencer`. | `SELECT fn_monto_periodo(2, 3);` |
| `v_comision_detalle` | Vista | RF-09, RF-10, RF-11 | Una fila por comisión con la forma de `ComisionBD`: `id`, `id_distribuidor`, `distribuidor`, `codigo`, `mes` (AAAA-MM), `fecha_inicio`, `fecha_fin`, `clientes_referidos`, `categoria`, `porcentaje`, `base` (suma de sus pagos), `monto` (`round(base × porcentaje, 2)`), `pagada`, `cheque_numero`, `cheque_fecha_emision`, `cheque_monto`. | `SELECT * FROM v_comision_detalle WHERE mes = '2026-10' ORDER BY distribuidor;` |
| `v_bandeja_tickets` | Vista | RF-13 | Tickets `ABIERTO` o `ESCALADO` con `id`, `descripcion`, `categoria`, `estado`, `fecha_creacion`, `id_nivel_actual`, `nivel`, `orden_nivel`, `id_reportante`, `reportante`, `tipo_reportante`, `id_sitio_afectado` y `sitio`. | `SELECT * FROM v_bandeja_tickets WHERE orden_nivel = 1 ORDER BY fecha_creacion;` |
| `v_suscripciones_por_vencer` | Vista | RF-08 | Suscripciones activas con `id`, `id_titular`, `titular`, `sitio`, `paquete`, `plan`, `meses`, `fecha_corte`, `dias_para_corte`, `monto_renovacion`, `ultimos_digitos`, `vencimiento_tarjeta` y `tarjeta_vencida_al_corte`. No trae el número de la tarjeta. | `SELECT * FROM v_suscripciones_por_vencer WHERE fecha_corte <= current_date;` |
| `mv_resumen_mensual` | Vista materializada, con el índice único `idx_mv_resumen_mensual (mes, id_paquete, id_plan)` | Reportes | Ingresos de los pagos `EXITOSO` por `mes`, `id_paquete`, `paquete`, `id_plan` y `plan`, con `pagos` (cantidad) e `ingresos` (suma). | `REFRESH MATERIALIZED VIEW CONCURRENTLY mv_resumen_mensual;` y después `SELECT * FROM mv_resumen_mensual ORDER BY mes;` |

## 3. Matriz regla → objeto de BD

Los enunciados de RN-01…RN-14 están resumidos a partir de lo que hacen los scripts y de los comentarios `-- RN-xx`; el texto oficial es el de la Entrega 1. RN-15…RN-19 son las reglas nuevas de T02. La columna "Prueba" indica el grupo de `database/pruebas.sql` (batería automática, `probar.sh`) que la ejercita.

### 3.1 Reglas de negocio

| Regla | Enunciado (resumen) | Tipo de objeto | Objeto(s) de BD | Prueba en `pruebas.sql` | Pendiente |
|---|---|---|---|---|---|
| RN-01 | El correo de un usuario es único en todo el sistema. | UNIQUE | `usuario_correo_key` en `usuario.correo` | Restricciones | — |
| RN-02 | Todo distribuidor tiene un código de referido, obligatorio y único. | NOT NULL + UNIQUE | `distribuidor.codigo NOT NULL`, `distribuidor_codigo_key` | Restricciones (código nulo y repetido) | — |
| RN-03 | Solo existen los paquetes Chibcha-Platino, Chibcha-Plata y Chibcha-Oro. | CHECK + UNIQUE | `paquete_hosting_nombre_check`, `paquete_hosting_nombre_key` | Restricciones | — |
| RN-04 | La plataforma de un sitio es WINDOWS o UNIX. | CHECK | `sitio_web_plataforma_check`; además `pr_contratar_hosting` valida y normaliza la plataforma | Restricciones | — |
| RN-05 | Una suscripción nace activa y su baja es lógica (`activa = false`), nunca se borra. | DEFAULT + FK RESTRICT + procedimiento | `suscripcion.activa DEFAULT TRUE`; FK `ON DELETE RESTRICT` hacia `suscripcion` desde `pago`; `pr_registrar_renovacion` la inactiva si el cobro falla o la tarjeta venció | RF-08 renovación; RN-16 bajas lógicas | — |
| RN-06 | Los planes de pago duran 1, 3, 6 o 12 meses. | CHECK | `plan_pago_meses_check` | Restricciones | — |
| RN-07 | Las franquicias aceptadas son VISA, MASTERCARD y DINERS. | CHECK + UNIQUE + FK | `franquicia_nombre_check`, `franquicia_nombre_key`, FK `tarjeta_credito.id_franquicia` | Restricciones | — |
| RN-08 | Cada suscripción pertenece a un cliente y a un solo sitio; un sitio tiene una sola suscripción; no se borra un cliente con suscripciones. | FK + UNIQUE | FK `suscripcion.id_titular` → `cliente` `ON DELETE RESTRICT`; `suscripcion_id_sitio_key` | Restricciones | — |
| RN-09 | La comisión es mensual: empieza el día 1 y hay una sola por distribuidor y mes; solo se liquida un mes terminado. | CHECK + UNIQUE + procedimiento | `comision_fecha_inicio_check` (día 1), `comision_check` (`fecha_fin >= fecha_inicio`), `comision_id_beneficiario_fecha_inicio_key`; `pr_calcular_comisiones` valida el mes y que no esté liquidado | Restricciones; RF-09 comisiones | — |
| RN-10 | Hay tres niveles de servicio (orden 1 a 3) y cada ticket y movimiento apunta a uno. | CHECK + UNIQUE + FK | `nivel_servicio_orden_check`, `nivel_servicio_orden_key`, FK `ticket.id_nivel_actual` y `movimiento_ticket.id_nivel_resultante` | Restricciones | — |
| RN-11 | La categoría y el porcentaje de la comisión se calculan solos: PREMIUM (15 %) si los referidos suman más de 100 suscripciones activas, BASICO (10 %) si no. | Trigger | `trg_categoria_comision` → `fn_categoria_comision()` (`BEFORE INSERT ON comision`); CHECK `comision_nombre_categoria_check` y `comision_porcentaje_check` | RN-11 categoría (BASICO y PREMIUM) | — |
| RN-12 | No se registra un pago con una tarjeta vencida antes de la fecha del pago. | Trigger | `trg_validar_tarjeta_pago` → `fn_validar_tarjeta_pago()` (`BEFORE INSERT ON pago`); `pr_contratar_hosting` y `pr_registrar_renovacion` lo comprueban antes | RN-12 tarjeta | — |
| RN-13 | El nivel de un ticket solo sube; nunca baja. | Trigger | `trg_validar_nivel_ticket` → `fn_validar_nivel_ticket()` (`BEFORE INSERT ON movimiento_ticket`) | RN-13 nivel | — |
| RN-14 | Cada movimiento de un ticket actualiza su nivel y su estado; nunca se hace `UPDATE` directo de nivel o estado. | Trigger | `trg_actualizar_ticket` → `fn_actualizar_ticket()` (`AFTER INSERT ON movimiento_ticket`); RN-15 impide el `UPDATE` directo | RN-14 movimiento; RF-14 escalar ticket | — |
| RN-15 | El nivel y el estado de un ticket solo cambian registrando un movimiento. | Trigger | `trg_proteger_ticket` → `fn_proteger_ticket()` (`BEFORE UPDATE OF id_nivel_actual, estado ON ticket`); marca de sesión `chibcha.movimiento_ticket` | RN-15 ticket | T07 (quitar el `UPDATE` sobre `ticket` a los roles) |
| RN-16 | Las bajas son lógicas: no se borran usuarios, clientes, empleados, distribuidores ni suscripciones. | Trigger | `trg_baja_logica_usuario`, `_cliente`, `_empleado`, `_distribuidor`, `_suscripcion` → `fn_impedir_borrado()` (`BEFORE DELETE`) | RN-16 bajas lógicas | — |
| RN-17 | `usuario.fecha_modificacion` registra la última modificación. | Trigger | `trg_fecha_modificacion` → `fn_fecha_modificacion()` (`BEFORE UPDATE ON usuario`) | RN-17 fecha_modificacion | — |
| RN-18 | El cheque se emite después del mes liquidado, por el monto exacto de la comisión y a nombre del distribuidor (RF-10). | Trigger + UNIQUE | `trg_validar_cheque` → `fn_validar_cheque()` (`BEFORE INSERT OR UPDATE ON cheque`); `cheque_id_comision_key`, `cheque_numero_key` | RN-18 cheque | — |
| RN-19 | Un pago que ya entró en una comisión no se modifica ni se borra. | Trigger + CHECK | `trg_proteger_pago_comisionado` → `fn_proteger_pago_comisionado()` (`BEFORE UPDATE OR DELETE ON pago`); `pago_check` | RN-19 pago comisionado | — |

### 3.2 Requerimientos funcionales con lógica en la BD

| Requerimiento | Objeto(s) de BD | Rol que lo ejecuta |
|---|---|---|
| RF-07 Contratar hosting | `pr_contratar_hosting`; `fn_monto_periodo`; triggers RN-12 | `rol_cliente` |
| RF-08 Cobrar renovaciones | `pr_registrar_renovacion`; `fn_monto_periodo`; vista `v_suscripciones_por_vencer`; índice `idx_suscripcion_corte`; trigger RN-12 | `rol_tareas` |
| RF-09 Calcular comisiones | `pr_calcular_comisiones`; trigger RN-11; vista `v_comision_detalle`; índices `idx_cliente_distribuidor` e `idx_pago_por_comisionar` | `rol_administrativo` |
| RF-10 Registrar cheque | tabla `cheque` (`cheque_id_comision_key`, `cheque_numero_key`, `cheque_monto_check`); trigger RN-18; vista `v_comision_detalle` (monto a pagar) | `rol_administrativo` |
| RF-11 Comisiones del distribuidor | tablas `comision` y `cheque`; vista `v_comision_detalle` | `rol_distribuidor` |
| RF-12 Registrar ticket | tabla `ticket` (`ticket_categoria_check`, `estado DEFAULT 'ABIERTO'`) | `rol_cliente` (y empleados) |
| RF-13 Bandeja por nivel | vista `v_bandeja_tickets`; índices `idx_ticket_estado` e `idx_ticket_fecha` | `rol_soporte` |
| RF-14 Escalar ticket | `pr_escalar_ticket`; triggers RN-13 y RN-14 | `rol_soporte` |
| RF-15 Resolver ticket | `INSERT` en `movimiento_ticket` con `estado_resultante = 'RESUELTO'`; trigger RN-14 | `rol_soporte` |

### 3.3 Requerimientos no funcionales

| Requerimiento | Objeto(s) de BD | Pendiente |
|---|---|---|
| RNF-01 Integridad referencial | Todas las FK, con `ON DELETE RESTRICT`; CHECK de coherencia (`cliente_check`, `suscripcion_check`, `pago_check`, `pago_check1`) | — |
| RNF-02 Tarjeta cifrada | Extensión `pgcrypto`; `tarjeta_credito.numero_cifrado` (`base64(pgp_sym_encrypt(…, 'cipher-algo=aes256'))`), `algoritmo_cifrado`, `ultimos_digitos_check`; sin columna para el código de seguridad | T08 (rotación de clave, CHECK del algoritmo) |
| RNF-03 Mínimo privilegio | Roles `rol_cliente`, `rol_distribuidor`, `rol_administrativo`, `rol_soporte`, `rol_tareas` y sus `GRANT` (`05_roles.sql`); probados en el grupo RNF-03 roles de `pruebas.sql` | T07 (RLS, permisos por columna, usuarios con LOGIN) |

### 3.4 Reglas que agregan otras tareas

Las reglas nuevas de otras tareas (por ejemplo, la auditoría de T11) se agregan a la tabla 3.1 como RN-20 en adelante.
