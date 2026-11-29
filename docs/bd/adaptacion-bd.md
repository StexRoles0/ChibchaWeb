# Adaptación del prototipo al proyecto de Bases de Datos Avanzadas (rama `base-datos`)

Este documento manda **en esta rama**. El proyecto de BD parte del prototipo de FIS, pero es independiente: aquí no aplica la regla de FIS de no agregar casos de uso ni la comparación del código con el modelo de EA. **Sí aplican** la arquitectura por capas (`lint-imports`), el idioma español, `Decimal` para el dinero, las bajas lógicas y la regla de no guardar datos de tarjeta en claro.

Requerimientos: RF-01 a RF-15, RNF-01 a RNF-06 y RN-01 a RN-14 de la Entrega 1 de BD (resumidos abajo). Si este documento contradice a `docs/api.md`, `docs/reglas-negocio.md` o `docs/casos-de-uso.md`, gana este documento.

## 1. Base de datos

- El esquema y los datos son los de `database/`: `01_create.sql` (21 tablas, con pgcrypto), `02_datos.sql`, `03_procedimientos_triggers.sql` y `05_roles.sql`. Ya no se usan `docs/schema.sql` ni `docs/seed_dev.sql`.
- **No existen** `solicitud_dominio`, `proceso_migracion` ni `entrada_log`: los módulos de dominios (DOM) y de migración (MIG) quedan **fuera** de la aplicación.
- Fecha de referencia de los datos: 2026-11-02. Usuarios: distribuidores 1 a 5, empleados 6 a 11 (6 Administrador, 7 Gestión, 8 a 10 Soporte, 11 Facturación) y clientes 12 a 19. El cliente 14 tiene la tarjeta vencida.
- Roles de empleado y sus operaciones (`rol_operacion`):
  - **Administrador:** `GESTIONAR_EMPLEADOS`, `GESTIONAR_DISTRIBUIDORES`, `CONSULTAR_REGISTROS`.
  - **Gestión:** `CALCULAR_COMISIONES`, `REGISTRAR_CHEQUES`, `CONSULTAR_REGISTROS`.
  - **Soporte:** `ATENDER_TICKETS`, `ESCALAR_TICKETS`.
  - **Facturación:** `CONSULTAR_PAGOS`.
  - **Comercial:** `CONSULTAR_CLIENTES`, `CONSULTAR_REGISTROS`.
  - Nadie tiene `MIGRAR_DATOS` ni `GESTIONAR_CONTINGENCIA`.
- **Triggers** (ya están en la BD; el backend **no** repite su lógica):
  - RN-11: la categoría, el porcentaje y los clientes referidos de una comisión. PREMIUM (15 %) si los referidos suman más de 100 suscripciones activas; si no, BASICO (10 %). Esta regla reemplaza a la RN-19 de FIS.
  - RN-12: no se inserta un `pago` si la tarjeta venció antes de la fecha del pago.
  - RN-13: el nivel de un ticket nunca baja.
  - RN-14: cada `movimiento_ticket` actualiza `ticket.id_nivel_actual` y `ticket.estado`. **Nunca se hace UPDATE de nivel o estado en `ticket`**: se inserta un movimiento.
  - Triggers de integridad (T02, ver D-39):
    - RN-15: `trg_proteger_ticket` rechaza un UPDATE directo de `ticket.id_nivel_actual` o `ticket.estado`; solo cambian al registrar un movimiento.
    - RN-16: `trg_baja_logica_*` rechaza el DELETE en `usuario`, `cliente`, `empleado`, `distribuidor` y `suscripcion`. Las bajas son lógicas (`usuario.activo = false`, `suscripcion.activa = false`).
    - RN-17: `trg_fecha_modificacion` pone `usuario.fecha_modificacion` en cada UPDATE que cambie la fila, si el backend no la envía.
    - RN-18: `trg_validar_cheque` exige que el cheque se emita después del periodo, que su monto sea la base de la comisión por el porcentaje y que el beneficiario sea el nombre del distribuidor.
    - RN-19: `trg_proteger_pago_comisionado` impide cambiar o borrar un pago que ya está en una comisión.
- **Procedimientos.** El backend los llama con `CALL` desde la persistencia y no repite su lógica:
  - `pr_contratar_hosting(p_cliente, p_subdominio, p_plataforma, p_paquete, p_plan, p_referencia)`: RF-07. `p_referencia` NULL significa que la franquicia rechazó el cobro.
  - `pr_registrar_renovacion(p_suscripcion, p_referencia, p_fecha DEFAULT hoy, INOUT p_resultado)`: RF-08. Devuelve `EXITOSO`, `FALLIDO` o `TARJETA_VENCIDA`.
  - `pr_calcular_comisiones(p_mes DATE)`: RF-09. `p_mes` es el día 1 del mes.
  - `pr_escalar_ticket(p_ticket, p_empleado, p_motivo)`: RF-14.
- **Errores de la BD.** Los procedimientos y los triggers terminan con `RAISE EXCEPTION` (SQLSTATE `P0001`) y un mensaje en español. La persistencia lo traduce a `ReglaNegocioError(<mensaje primario de PostgreSQL>)`, y la API responde **422 `REGLA_NEGOCIO`** con ese mensaje tal cual. Para leerlo se usa `exc.__cause__.diag.message_primary` (psycopg 3).
- **Tarjeta (RNF-02).** El número se cifra en la BD con pgcrypto:
  - Escritura: `encode(pgp_sym_encrypt(<numero>, <clave>, 'cipher-algo=aes256'), 'base64')`, con `algoritmo_cifrado = 'AES-256'` y `ultimos_digitos` con los 4 últimos.
  - Lectura: `pgp_sym_decrypt(decode(numero_cifrado, 'base64'), <clave>)`.
  - La clave sale de `settings.CLAVE_PGP` (variable `CLAVE_PGP`, por defecto `chibcha-demo-2026`).
  - Las filas con otro `algoritmo_cifrado` siguen leyéndose con el gestor de cifrado anterior.
- **RNF-03.** `05_roles.sql` crea `rol_cliente`, `rol_distribuidor`, `rol_administrativo`, `rol_soporte` y `rol_tareas` con sus GRANT. Se demuestra desde psql con `SET ROLE rol_soporte; SELECT * FROM tarjeta_credito;`, que falla. Django sigue conectándose como propietario.
- Docker: el servicio `db` carga esos scripts en un volumen nuevo, `datos_bd`, y publica el puerto `${POSTGRES_PORT:-5433}`. Los contenedores `backend` y `tareas` montan `./database` en `/database` (variable `RUTA_BD`).

## 2. Actores y acceso

- **El distribuidor ahora inicia sesión** (portal del distribuidor, RF-11). `Distribuidor.es_autenticable()` devuelve `True`. Su primer ingreso vincula la cuenta por correo verificado, igual que un empleado (RN-07), y entra con `tipoUsuario = 'DISTRIBUIDOR'` y `operaciones = []`.
- En desarrollo (`SIMULAR_EXTERNOS=true`) se entra con `dev:<correo>`. Correos de prueba:
  - `mrincon@chibchaweb.co` (Administrador)
  - `jforero@chibchaweb.co` (Gestión)
  - `pcardenas@chibchaweb.co` (Soporte)
  - `laura.mendez@gmail.com` (cliente)
  - `diego.alarcon@outlook.com` (cliente con la tarjeta vencida)
  - `contacto@hostlatam.co` (distribuidor)

## 3. Contrato REST: cambios sobre `docs/api.md`

Las convenciones de `api.md` se mantienen: base `/api/v1`, `camelCase`, montos como string decimal, cuerpo de error `{codigo, mensaje, campo?}` y rutas sin barra final.

`ResultadoAccesoDTO.tipoUsuario` ahora es `'CLIENTE'|'EMPLEADO'|'DISTRIBUIDOR'|''`, y `rol` también puede valer `'Facturación'` o `'Comercial'`.

### 3.1 Cliente

| Verbo y ruta | Permiso | Cuerpo → respuesta | Qué cambia |
|---|---|---|---|
| `POST /auth/registro` (o la ruta de registro actual) | identidad pendiente | igual que hoy | **RF-01 + RF-07.** Crea usuario, 2 direcciones, medio de pago, tarjeta (cifrada con pgcrypto) y cliente; después contrata el sitio con `pr_contratar_hosting` en **la misma transacción**. Antes de llamar al procedimiento se pide la autorización a la `PasarelaPago` por el monto del primer periodo; si la rechaza o falla, se pasa `NULL` y el procedimiento aborta todo con 422. La suscripción queda con `fecha_corte = hoy + meses del plan` y un pago EXITOSO. `p_subdominio` es el subdominio completo (`<sitio>.chibchaweb.co`). |
| `POST /clientes/me/suscripciones` | `EsCliente` | `{ sitio, plataforma, idPaquete, idPlan }` → 201 `{ subdominio }` | **Nuevo, RF-07:** contratar otro hosting. Mismo flujo: pasarela y luego `pr_contratar_hosting`. Las validaciones del procedimiento (subdominio repetido, tarjeta vencida, cliente inactivo, cobro rechazado) responden 422 `REGLA_NEGOCIO` con el mensaje de la BD. Si `sitio` llega vacío o con caracteres no válidos, 422 `VALIDACION` en el campo `sitio`. |
| `PATCH /clientes/me?categoria=PERSONAL` | `EsCliente` | además de lo actual, acepta `correo` | **RF-03:** el cliente puede cambiar su correo. Si ya existe, 409 `DUPLICADO` con `campo: 'correo'`. El ingreso sigue identificando al usuario por `sub` y proveedor, no por el correo. |
| `GET /clientes/me/sitios` | `EsCliente` | sin cambios | Lista todas sus suscripciones, también las inactivas. |

### 3.2 Comisiones (empleado administrativo y distribuidor)

```ts
interface ComisionBD {
  id: number; idDistribuidor: number; distribuidor: string; codigo: string;
  mes: string;                 // "2026-10"
  fechaInicio: string; fechaFin: string;
  clientesReferidos: number; categoria: 'BASICO'|'PREMIUM'; porcentaje: string; // "0.10"
  base: string;                // suma de pago.monto con ese id_comision, "35.00"
  monto: string;               // round(base × porcentaje, 2), "3.50"
  pagada: boolean;             // tiene cheque
  cheque: { numero: string; fechaEmision: string; monto: string } | null;
}
```

| Verbo y ruta | Permiso | Cuerpo → respuesta | Notas |
|---|---|---|---|
| `GET /comisiones?mes=AAAA-MM` | `CALCULAR_COMISIONES` o `REGISTRAR_CHEQUES` | → `ComisionBD[]` | Sin `mes` devuelve todas. Orden: mes descendente y luego nombre del distribuidor. |
| `POST /comisiones/calculo` | `CALCULAR_COMISIONES` | `{ mes: "AAAA-MM" }` → 201 `{ mes, liquidadas }` | **RF-09:** `CALL pr_calcular_comisiones('<mes>-01')`. `liquidadas` es la cantidad de comisiones de ese mes después de la llamada. Si el mes no terminó o ya está liquidado, 422 `REGLA_NEGOCIO` con el mensaje de la BD. Si el formato del mes es inválido, 422 `VALIDACION` en `mes`. |
| `POST /comisiones/{id}/cheque` | `REGISTRAR_CHEQUES` | `{ numero, fechaEmision }` → 201 | **RF-10.** El beneficiario es el nombre del distribuidor y el monto es el `monto` de la comisión. Errores: 404 si la comisión no existe; 409 `ESTADO_INVALIDO` si ya tiene cheque; 409 `DUPLICADO` en `numero` si el número ya existe; 422 `VALIDACION` si `numero` está vacío o pasa de 30 caracteres, o si `fechaEmision` falta o es anterior a `fechaFin`. |
| `GET /distribuidores/me/comisiones` | sesión de distribuidor | → `ComisionBD[]` (solo las suyas) | **RF-11.** Orden: mes descendente. |

El comando `calcular_comisiones [--mes AAAA-MM]` llama al mismo procedimiento; sin `--mes` liquida el mes anterior. **El comando `generar_cheques` y su línea en el crontab se eliminan**: el cheque se registra a mano (RF-10).

### 3.3 Soporte

| Verbo y ruta | Permiso | Cuerpo → respuesta | Notas |
|---|---|---|---|
| `GET /tickets/bandeja?nivel=1\|2\|3` | `ATENDER_TICKETS` | → `ResumenDTO[]` con la misma forma que `/tickets/diarios` | **RF-13.** Tickets `ABIERTO` o `ESCALADO` cuyo nivel actual tiene ese `orden`, **del más antiguo al más reciente**. Si falta `nivel` o no es válido, 422 `VALIDACION` en `nivel`. El esquema no guarda el nivel de cada empleado, así que la interfaz deja escoger el nivel (por defecto el 1). |
| `POST /tickets/{id}/enrutamiento` | `ATENDER_TICKETS` | igual que hoy: `{ escalar, observacion }` → 204 | **RF-14:** con `escalar = true` se llama `CALL pr_escalar_ticket(id, idSesion, observacion)`; sus errores (último nivel, ticket resuelto, empleado sin el rol Soporte) responden 422 `REGLA_NEGOCIO` con el mensaje de la BD. **RF-15:** con `escalar = false` se inserta un `movimiento_ticket` RESUELTO en el nivel actual, con la observación como solución; el trigger RN-14 actualiza el ticket. Si la observación está vacía, 422 `VALIDACION` en `observacion`. |
| `POST /tickets` | autenticado (cliente o empleado) | sin cambios | RF-12 |

### 3.4 Lo que sale de la aplicación

- Rutas `/dominios/*` y `/migraciones/*`: se quitan de `web/urls.py`, y sus pantallas y entradas del menú se quitan del frontend.
- Contingencia (`/contingencia/*`) queda en el código, pero ningún rol tiene `GESTIONAR_CONTINGENCIA`, así que no aparece.

## 4. Pantallas (frontend)

- **Cliente:**
  - Nueva pantalla "Contratar hosting" (`/cliente/contratar`): campos sitio, plataforma, paquete y plan, y el monto del primer periodo calculado como `tarifa × meses × (1 − descuento)` con los catálogos. Al terminar vuelve al inicio, que lista los sitios.
  - En la edición del perfil (PERSONAL) el correo deja de estar bloqueado.
  - Se quita "Dominios".
- **Gestión** (rol Gestión): nueva pantalla "Comisiones" (`/gestion/comisiones`, visible con `CALCULAR_COMISIONES` o `REGISTRAR_CHEQUES`) que incluye:
  - un selector de mes y el botón "Calcular comisiones" (solo con `CALCULAR_COMISIONES`);
  - una tabla `ComisionBD` con columnas distribuidor, mes, categoría, porcentaje, base, monto y estado (Pagada con el número de cheque, o Pendiente);
  - una acción "Registrar cheque" en las pendientes (solo con `REGISTRAR_CHEQUES`), con número y fecha de emisión.
- **Soporte:** la bandeja pasa a ser **por nivel**, con pestañas o selector Nivel 1, 2 y 3 y orden del más antiguo al más reciente. El detalle del ticket con escalar y cerrar no cambia.
- **Distribuidor** (nuevo portal, `/distribuidor`): "Mis comisiones", una tabla por mes con monto, categoría y estado de pago (número y fecha del cheque si ya se pagó).
- **Administrador:** se quitan "Migración" y "Contingencia". Su inicio lleva a Empleados y Distribuidores.
- Los mensajes de error 422 `REGLA_NEGOCIO` se muestran tal como vienen de la BD.
- Pantalla de acceso: los accesos rápidos o ejemplos usan los correos de la sección 2.
