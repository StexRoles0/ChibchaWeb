# Contrato REST (v1)

Base: `/api/v1`. JSON con claves en `camelCase`. Fechas `AAAA-MM-DD`; fechas-hora ISO 8601 con zona. Montos como **string decimal** (`"54.00"`).
Autenticación con la cookie de sesión de Django y CSRF (`X-CSRFToken`; Angular: `withXsrfConfiguration({cookieName:'csrftoken', headerName:'X-CSRFToken'})`).

Este contrato es la frontera entre `backend-dev` y `frontend-dev`. Si cambia, se cambia aquí primero y se anota en `decisiones.md`.

## Respuestas

- Cada endpoint devuelve **el DTO del modelo** que retorna la operación de servicio.
- **200/201** con el DTO, incluso si `exito=false` o `valido=false`: el frontend lee esos campos y muestra `mensaje` o `errores`. Las reglas de negocio no son errores HTTP.
- **202** cuando `enContingencia=true` (la escritura quedó respaldada).
- Errores técnicos o de permisos, con cuerpo `{ "codigo": "...", "mensaje": "..." }`:

| HTTP | `codigo` | Causa |
|---|---|---|
| 400 | `SOLICITUD_INVALIDA` | JSON mal formado o tipos incorrectos (serializer) |
| 401 | `NO_AUTENTICADO` / `AUTORIZACION_FALLIDA` | sin sesión / OAuth falló |
| 403 | `SIN_PERMISO` / `USUARIO_INACTIVO` / `ACCESO_BLOQUEADO` | falta la operación / baja lógica / tres intentos fallidos |
| 404 | `NO_ENCONTRADO` | `NoEncontradoError` |
| 503 | `SERVICIO_NO_DISPONIBLE` | lectura con la BD caída (salvo las que devuelven `ResultadoConsulta`, que responden 200 con `exito=false`: D-24), o respaldo imposible |

## DTO (iguales a DC-SRV-01)

```ts
interface DatosCuenta { identificadorExterno: string; nombre: string; correo: string; }
interface DatosPerfil { nombre: string; correo: string; telefono: string; lineaResidencia: string;
  ciudadResidencia: string; codigoPostalResidencia: string; sitio: string; plataforma: 'WINDOWS'|'UNIX'; }
interface DatosPago { lineaFacturacion: string; ciudadFacturacion: string; codigoPostalFacturacion: string;
  numeroTarjeta: string; vencimiento: string /* AAAA-MM-01 */; codigoSeguridad: string; franquicia: 'VISA'|'MASTERCARD'|'DINERS'; }
interface DatosRegistro { cuenta: DatosCuenta; perfil: DatosPerfil; idPaquete: number; idPlan: number;
  pago: DatosPago; codigoDistribuidor?: string; }
interface CambiosPerfil { datosPersonales?: DatosPerfil; idPaquete?: number; idPlan?: number; datosPago?: DatosPago; }
interface DatosEmpleado { nombre: string; documento: string; correo: string; telefono: string; idCargo: number; }
interface DatosDistribuidor { nombre: string; documento: string; correo: string; telefono: string; }
interface DatosSolicitudDominio { idCliente: number; nombre: string; extension: '.com'|'.co'|'.net'|'.org'; }
interface DatosTicket { idUsuario: number; categoria: 'RENDIMIENTO'|'CORREO'|'BASE_DATOS'|'DOMINIO'|'OTRA'; descripcion: string; }
interface LiquidacionComision { idComision: number; idDistribuidor: number; montoComision: string; }

interface ResultadoConsultaUsuario { registrado: boolean; idUsuario?: number; tipoUsuario?: 'CLIENTE'|'EMPLEADO';
  rol?: 'Gestión'|'Soporte'|'Administrador'; operaciones: string[]; datosAutenticados: DatosCuenta; }
interface ResultadoValidacion { valido: boolean; errores: string[]; }          // cada error: "campo: mensaje"
interface ResultadoVerificacionCodigo { valido: boolean; idDistribuidor?: number; nombreDistribuidor?: string; }
interface ResultadoOperacion { exito: boolean; mensaje: string; idGenerado?: number; enContingencia: boolean; }
interface ResultadoConsulta { exito: boolean; mensaje?: string; registros: string[]; detalleRegistro: string[]; }
interface ResultadoEnvio { solicitud: DatosSolicitudDominio; exito: boolean; causa?: string; xmlGenerado: string; }
interface ResultadoEmision { exito: boolean; numeroCheque?: string; enContingencia: boolean; }
interface ResultadoSimulacion { idProceso: number; exito: boolean; registrosLeidos: number; }
interface LogSimulacion { registrosValidos: number; registrosInvalidos: number; entradas: string[]; } // "NIVEL|tipo|idLegado|mensaje"
interface ResultadoMigracion { exito: boolean; estado: 'EJECUTADA'|'REVERTIDA'|'CANCELADA'; registrosMigrados: number; causa?: string; }
interface ReporteMigracion { idProceso: number; clientesMigrados: number; suscripcionesMigradas: number; pagosMigrados: number; fechaFin: string; }
```

- `DatosRegistro.cuenta` **no** viene del navegador: la vista la toma de la identidad pendiente en la sesión. El frontend envía el resto.
- `DatosTicket.idUsuario`, `DatosSolicitudDominio.idCliente` y los `idCliente` de `/clientes/me` salen de la sesión, nunca del cuerpo.
- `ResultadoValidacion.errores`: `"campo: mensaje"`, donde `campo` es el nombre del atributo del DTO (`numeroTarjeta`, `codigoPostalFacturacion`). El frontend lo pone debajo del campo.
- `consultarPerfil` devuelve `datosPago.numeroTarjeta` **enmascarado** (`•••• 4242`) y `codigoSeguridad` vacío.

### Formato de `ResultadoConsulta`

`registros`: una línea por registro, campos separados por `|`, siempre con el id primero. `detalleRegistro`: una línea por campo, `"clave: valor"`.

| Origen | `registros` | `detalleRegistro` (claves) |
|---|---|---|
| `consultarPaquetes` | `id\|nombre\|tarifaMensual\|descripcion` | — |
| `consultarPlanes` | `id\|nombre\|meses\|descuento` | — |
| `consultarRoles` | `id\|nombre` | — |
| `consultarListado(CLIENTE)` | `id\|nombre\|correo\|activo` | `nombre, correo, telefono, residencia, facturacion, tarjeta, sitio, plataforma, paquete, plan, estadoSuscripcion, fechaCorte, distribuidor, activo` |
| `consultarListado(EMPLEADO)` | `id\|nombre\|documento\|rol\|activo` | `nombre, documento, correo, telefono, idCargo, cargo, activo, fechaRegistro` |
| `consultarListado(DISTRIBUIDOR)` | `id\|nombre\|codigo\|categoria\|referidos\|activo` | `nombre, documento, correo, telefono, codigo, categoria, referidos, fechaProximaLiquidacion, activo` |
| `consultarDetalle(TICKET, id)` | — | `categoria, estado, nivel, reportante, fechaCreacion, descripcion, movimiento` (se repite: `"movimiento: 2026-11-16 10:30\|Ana Ruiz\|ESCALADO\|Gestión\|observación"`) |
| `consultarTicketsDiario` | `id\|categoria\|nivel\|estado\|fechaCreacion` | — |

## Endpoints

Regla: una vista llama **una** operación de servicio. Excepción: el callback de OAuth llama `iniciarSesion` y, si hay usuario, `determinarRol`.

### Acceso: `ServicioAcceso`
| Verbo y ruta | Permiso | Cuerpo → respuesta | Operación |
|---|---|---|---|
| `GET /auth/oauth/inicio[?correo=]` | público | → `{ url }` | — (state + PKCE). Con `SIMULAR_EXTERNOS`, `correo` es obligatorio y la URL es `/auth/callback?code=dev:<correo>&state=…` |
| `POST /auth/oauth/callback` | público | `{ codigo, estado }` → `ResultadoConsultaUsuario` | `iniciarSesion`, `determinarRol` |
| `GET /auth/sesion` | autenticado o pendiente | → `ResultadoConsultaUsuario` (de la sesión) | — |
| `POST /auth/logout` | autenticado | → 204 | — |
| `GET /catalogo/paquetes` | público | → `ResultadoConsulta` | `consultarPaquetes` |
| `GET /catalogo/planes` | público | → `ResultadoConsulta` | `consultarPlanes` |
| `POST /auth/registro/validacion` | identidad pendiente | `DatosRegistro` (sin `pago`) → `ResultadoValidacion` | `validarRegistro` |
| `POST /auth/registro/validacion-pago` | identidad pendiente | `DatosRegistro` → `ResultadoValidacion` | `validarDatosPago` |
| `POST /auth/registro/codigo-distribuidor` | identidad pendiente | `{ codigoDistribuidor }` → `ResultadoVerificacionCodigo` | `verificarCodigoDistribuidor` |
| `POST /auth/registro` | identidad pendiente | `DatosRegistro` → 201 `ResultadoOperacion` (abre la sesión) | `registrarse` |

### Clientes: `ServicioClientes`
| Verbo y ruta | Permiso | Cuerpo → respuesta | Operación |
|---|---|---|---|
| `GET /clientes/me` | `EsCliente` | → `CambiosPerfil` | `consultarPerfil` |
| `POST /clientes/me/validacion-perfil` | `EsCliente` | `DatosPerfil` → `ResultadoValidacion` | `validarDatosPerfil` |
| `POST /clientes/me/validacion-pago` | `EsCliente` | `DatosPago` → `ResultadoValidacion` | `validarDatosPago` |
| `PATCH /clientes/me` | `EsCliente` | `CambiosPerfil` (una sola parte) → `ResultadoOperacion` | `guardarCambios` |
| `POST /clientes/me/verificacion-correo` | `EsCliente` | `{ correoIngresado }` → `ResultadoValidacion` | `verificarCorreo` |
| `DELETE /clientes/me` | `EsCliente` | → `ResultadoOperacion` (cierra la sesión si `exito`) | `eliminarPerfil` |

### Empleados y distribuidores
| Verbo y ruta | Permiso | Cuerpo → respuesta | Operación |
|---|---|---|---|
| `GET /catalogo/roles` | `GESTIONAR_EMPLEADOS` | → `ResultadoConsulta` | `ServicioEmpleados.consultarRoles` |
| `POST /empleados/validacion` | `GESTIONAR_EMPLEADOS` | `DatosEmpleado` → `ResultadoValidacion` | `validarEmpleado` |
| `POST /empleados` | `GESTIONAR_EMPLEADOS` | `DatosEmpleado` → 201 `ResultadoOperacion` | `crearEmpleado` |
| `PUT /empleados/{id}` | `GESTIONAR_EMPLEADOS` | `DatosEmpleado` → `ResultadoOperacion` | `modificarEmpleado` |
| `DELETE /empleados/{id}` | `GESTIONAR_EMPLEADOS` | → `ResultadoOperacion` | `eliminarEmpleado` |
| `POST /distribuidores/validacion`, `POST /distribuidores`, `PUT\|DELETE /distribuidores/{id}` | `GESTIONAR_DISTRIBUIDORES` | igual con `DatosDistribuidor`; `idGenerado` del POST es el id (el código se ve en el detalle) | `ServicioDistribuidores.*` |

### Consultas: `ServicioConsultas`
| Verbo y ruta | Permiso | Respuesta | Operación |
|---|---|---|---|
| `GET /consultas/{tipoEntidad}` | ver abajo | `ResultadoConsulta` (`registros`) | `consultarListado(tipoEntidad)` |
| `GET /consultas/{tipoEntidad}/{id}` | ver abajo | `ResultadoConsulta` (`detalleRegistro`) | `consultarDetalle(tipoEntidad, id)` |

`tipoEntidad` ∈ `CLIENTE | EMPLEADO | DISTRIBUIDOR | TICKET` (texto, como en el modelo). Permisos: `CONSULTAR_REGISTROS` para los tres primeros (Gestión y Administrador); `TICKET` solo detalle, con `ATENDER_TICKETS`. El filtro por texto de los listados se hace en el frontend.

### Dominios: `ServicioDominios`
| Verbo y ruta | Permiso | Cuerpo → respuesta | Operación |
|---|---|---|---|
| `POST /dominios/solicitudes/validacion` | `EsCliente` | `{ nombre, extension }` → `ResultadoValidacion` | `validarSolicitud` |
| `POST /dominios/solicitudes/envio` | `EsCliente` | `{ nombre, extension }` → `ResultadoEnvio` | `generarYEnviarSolicitudXML` |
| `POST /dominios/solicitudes` | `EsCliente` | `{ nombre, extension }` → 201 `ResultadoOperacion` | `registrarSolicitudDominio` (ver P-03) |

### Soporte: `ServicioSoporte`
| Verbo y ruta | Permiso | Cuerpo → respuesta | Operación |
|---|---|---|---|
| `POST /tickets/validacion` | autenticado | `{ categoria, descripcion }` → `ResultadoValidacion` | `validarTicket` |
| `POST /tickets` | autenticado | `{ categoria, descripcion }` → 201 `ResultadoOperacion` (`idGenerado` = número) | `registrarTicket` |
| `GET /tickets/diarios?fecha=` | `ATENDER_TICKETS` | → `ResultadoConsulta` | `consultarTicketsDiario` |
| `POST /tickets/{id}/resolver` | `ATENDER_TICKETS` | `{ observacion }` → `ResultadoOperacion` | `marcarResuelto` |
| `POST /tickets/{id}/escalar` | `ATENDER_TICKETS` | `{ observacion }` → `ResultadoOperacion` | `escalarTicket` |

### Migración: `ServicioMigracion`
| Verbo y ruta | Permiso | Respuesta | Operación |
|---|---|---|---|
| `POST /migraciones/simulacion` | `MIGRAR_DATOS` | 201 `ResultadoSimulacion` | `simularMigracion(idSesion)` |
| `GET /migraciones/{id}/log` | `MIGRAR_DATOS` | `LogSimulacion` | `generarLogSimulacion` |
| `POST /migraciones/{id}/ejecucion` | `MIGRAR_DATOS` | `ResultadoMigracion` | `ejecutarMigracion` |
| `GET /migraciones/{id}/reporte` | `MIGRAR_DATOS` | `ReporteMigracion` | `generarReporteFinal` |
| `POST /migraciones/{id}/cancelacion` | `MIGRAR_DATOS` | `ResultadoOperacion` | `cancelarMigracion` |

### Contingencia: `ServicioContingencia`
| Verbo y ruta | Permiso | Cuerpo → respuesta | Operación |
|---|---|---|---|
| `PUT /contingencia/algoritmo` | `GESTIONAR_CONTINGENCIA` | `{ nombre: 'AES'\|'ChaCha20'\|'Camellia'\|'Twofish' }` → `ResultadoOperacion` | `cambiarAlgoritmoCifrado` |
| `POST /contingencia/sincronizacion` | `GESTIONAR_CONTINGENCIA` | → `ResultadoOperacion` (`mensaje` con cuántos sincronizó) | `sincronizarRespaldo` |

### Tareas programadas (management commands, sin HTTP)
| Comando | Operación | Programación |
|---|---|---|
| `cargar_pagos [--fecha]` | `ServicioFacturacion.cargarPago(fecha)` | diario 02:00 |
| `liquidar_comisiones [--fecha]` | `ServicioComisiones.calcularComision(fecha)` (que llama `generarCheque` por cada liquidación) | diario 03:00 |

## Anexo: XML de solicitud de dominio (Builder)

`SolicitudDominio.generarDocumento(constructor)` llama: `iniciarDocumento()` → `agregarSolicitante(cliente)` → `agregarDominio(nombre, extension)` → `agregarFecha(fechaSolicitud)` → `obtenerResultado()`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<solicitudDominio>
  <solicitante><nombre>Laura Gómez</nombre><correo>laura@correo.co</correo></solicitante>
  <dominio><nombre>tiendalaura</nombre><extension>.co</extension></dominio>
  <fecha>2026-11-16T10:30:00-05:00</fecha>
</solicitudDominio>
```
