# Casos de uso (25)

Fuente: especificación funcional corregida (sección 5) y sus diagramas de actividad. Cada CU indica las operaciones de servicio del modelo (DC-SRV-01), el endpoint (`api.md`) y la pantalla (`ui.md`). Las **fachadas** (AUTH-01, CLI-01, EMP-01, DIS-01) son menús de la interfaz: no generan operaciones de servicio.

Actores: **Usuario** (abstracto: cualquier persona autenticada), **Cliente**, **Distribuidor** (no inicia sesión), **Empleado de gestión**, **Empleado de soporte**, **Administrador**, **Programador de tareas** (no humano) y los sistemas externos (proveedor OAuth, validador y procesador de pagos, registrador de dominios, sistema legado, correo).

## Resumen

| CU | Nombre | Actor | Operaciones de servicio | Endpoint | Pantalla |
|---|---|---|---|---|---|
| CU-AUTH-01 | Seleccionar forma de acceso (fachada) | Usuario | — | `GET /auth/oauth/inicio` | M-01 |
| CU-AUTH-02 | Iniciar sesión | Usuario | `ServicioAcceso.iniciarSesion`, `determinarRol` | `POST /auth/oauth/callback` | M-01 → inicio del rol |
| CU-AUTH-03 | Registrarse | Cliente | `ServicioAcceso.validarRegistro`, `validarDatosPago`, `verificarCodigoDistribuidor`, `registrarse` (+ `consultarPaquetes`, `consultarPlanes`) | `/auth/registro/*` | M-02, M-03, M-04 |
| CU-CLI-01 | Gestionar perfil (fachada) | Cliente | — (M-06 usa `consultarPerfil`) | `GET /clientes/me` | M-05, M-06 |
| CU-CLI-02 | Eliminar perfil | Cliente | `ServicioClientes.verificarCorreo`, `eliminarPerfil` | `POST /clientes/me/verificacion-correo`, `DELETE /clientes/me` | M-08 |
| CU-CLI-03 | Modificar perfil | Cliente | `ServicioClientes.consultarPerfil`, `validarDatosPerfil`, `validarDatosPago`, `guardarCambios` | `GET/PATCH /clientes/me` | M-07 |
| CU-EMP-01 | Gestionar empleado (fachada) | Gestión | — (listado con CON-01) | `GET /consultas/EMPLEADO` | M-12 |
| CU-EMP-02 | Crear empleado | Gestión | `ServicioEmpleados.validarEmpleado`, `crearEmpleado` (+ `consultarRoles`) | `POST /empleados` | M-13 |
| CU-EMP-03 | Modificar empleado | Gestión | incluye CON-02; `validarEmpleado`, `modificarEmpleado` | `PUT /empleados/{id}` | M-14 → M-13 |
| CU-EMP-04 | Eliminar empleado | Gestión | incluye CON-02; `eliminarEmpleado` | `DELETE /empleados/{id}` | M-14 + confirmación |
| CU-DIS-01 | Gestionar distribuidor (fachada) | Gestión | — (listado con CON-01) | `GET /consultas/DISTRIBUIDOR` | M-15 |
| CU-DIS-02 | Crear distribuidor | Gestión | `ServicioDistribuidores.validarDistribuidor`, `crearDistribuidor` | `POST /distribuidores` | M-13 (modo distribuidor) |
| CU-DIS-03 | Modificar distribuidor | Gestión | incluye CON-02; `validarDistribuidor`, `modificarDistribuidor` | `PUT /distribuidores/{id}` | M-14 → M-13 |
| CU-DIS-04 | Eliminar distribuidor | Gestión | incluye CON-02; `eliminarDistribuidor` | `DELETE /distribuidores/{id}` | M-14 + confirmación |
| CU-CON-01 | Consultar listado | Administrador (y lo incluyen EMP/DIS) | `ServicioConsultas.consultarListado(tipoEntidad)` | `GET /consultas/{tipoEntidad}` | M-16, M-12, M-15 |
| CU-CON-02 | Consultar detalle | Administrador (y lo incluyen EMP/DIS) | `ServicioConsultas.consultarDetalle(tipoEntidad, id)` | `GET /consultas/{tipoEntidad}/{id}` | M-16 (panel), M-14 |
| CU-FAC-01 | Cargar pago | Programador de tareas | `ServicioFacturacion.cargarPago(fecha)` | comando `cargar_pagos` | — |
| CU-DOM-01 | Registrar solicitud de dominio | Cliente | `ServicioDominios.validarSolicitud`, `registrarSolicitudDominio` | `POST /dominios/solicitudes` | M-09 |
| CU-DOM-02 | Generar y enviar solicitud XML | Cliente (incluido en DOM-01) | `ServicioDominios.generarYEnviarSolicitudXML` | dentro de `registrarSolicitudDominio` | M-09 |
| CU-COM-01 | Calcular comisión | Programador de tareas | `ServicioComisiones.calcularComision(fecha)` | comando `liquidar_comisiones` | — |
| CU-COM-02 | Generar cheque | Programador de tareas (incluido en COM-01) | `ServicioComisiones.generarCheque(liquidacion)` | dentro de `calcularComision` | — |
| CU-SOP-01 | Registrar ticket | Usuario | `ServicioSoporte.validarTicket`, `registrarTicket` | `POST /tickets` | M-10 |
| CU-SOP-02 | Consultar tickets diario | Soporte | `ServicioSoporte.consultarTicketsDiario(fecha)` | `GET /tickets/diarios?fecha=` | M-17 |
| CU-SOP-03 | Enrutar por nivel de servicio | Soporte | `ServicioSoporte.marcarResuelto`, `escalarTicket` | `POST /tickets/{id}/resolver`, `/escalar` | M-17 (detalle) |
| CU-MIG-01 | Migrar registros legados | Administrador | `ServicioMigracion.simularMigracion`, `generarLogSimulacion`, `ejecutarMigracion`, `generarReporteFinal`, `cancelarMigracion` | `/migraciones/*` | M-19 |

| RT | Qué | Dónde |
|---|---|---|
| RT01–RT03 | Calidad, nombrado y patrones (capas, Strategy ×2, Adapter, Builder, Factory Method; además Service Layer + DTO, Data Mapper + Layer Supertype + Repository) | `revisor-arquitectura`, `lint-imports` |
| RT04 | Contingencia: respaldo cifrado en archivo plano con algoritmo escogido al azar por el sistema y sincronización automática (D-26) | `ServicioContingencia` (`cambiarAlgoritmoCifrado`, `sincronizarRespaldo`), `GestorContingencia`, `Mapeador.respaldar` (sin pantalla) |

---

## Flujos

**Pre** precondición · **FP** flujo principal · **FA** alternos · **Post** resultado. Toda escritura que falle por BD sigue la regla de contingencia (arquitectura §7): el actor recibe "solicitud recibida" (`enContingencia=true`).

### CU-AUTH-01 Seleccionar forma de acceso
- **FP:** M-01 ofrece *Iniciar sesión* y *Crear una cuenta*. Ambas piden `GET /auth/oauth/inicio` y redirigen al proveedor (crear cuenta también autentica primero).
- **FA:** con sesión válida (`GET /auth/sesion` = 200) se va al inicio del rol.

### CU-AUTH-02 Iniciar sesión
- **FP:** callback → `iniciarSesion(codigo)`: `proveedor.autorizar(codigo)` → `IdentidadExterna`; `buscarPorIdentificadorExterno(sub)`; si existe y está activo, `cuenta.registrarAcceso()` y `ResultadoConsultaUsuario(registrado=true, idUsuario, tipoUsuario, rol, operaciones)`; `determinarRol(idUsuario)` fija el menú. Cliente → M-05, Gestión → M-11, Soporte → M-17, Administrador → M-18.
- **FA1 (RN-02):** no se encuentra por `sub` y el correo está verificado → `buscarPorCorreo` → `vincularCuenta`.
- **FA2:** no registrado → `registrado=false` con `datosAutenticados`; el frontend ofrece registrarse (M-02 con datos llenos).
- **FA3:** autorización fallida → suma un intento en la sesión; al tercero, bloqueo (RN-04). Usuario inactivo → 403 `USUARIO_INACTIVO`.

### CU-AUTH-03 Registrarse
- **Pre:** identidad pendiente en la sesión.
- **FP:** M-02 (teléfono, residencia, sitio y plataforma) → `validarRegistro` → M-03 (paquete y plan, con el monto en vivo) → M-04 (facturación, tarjeta, código de distribuidor opcional) → `validarDatosPago` → `verificarCodigoDistribuidor` (si se ingresó) → *Crear cuenta* → `registrarse(registro)`: crea direcciones, tarjeta, cliente, sitio y suscripción; asocia el distribuidor si el código es válido (RN-11); inserta; `vincularCuenta`. Devuelve `ResultadoOperacion(idGenerado)`. El backend abre la sesión y va a M-05.
- **FA:** `ResultadoValidacion(valido=false, errores)` → se muestran en el paso del campo. Código inválido → aviso y el registro sigue sin asociación. Cancelar → se borra la identidad pendiente y vuelve a M-01.

### CU-CLI-01 Gestionar perfil
- **FP:** M-05 / M-06 muestran los datos (vía `consultarPerfil`) y las opciones *Modificar* (CLI-03) y *Eliminar* (CLI-02).

### CU-CLI-02 Eliminar perfil
- **FP:** M-08 pide escribir el correo registrado → `verificarCorreo(idCliente, correo)` → confirmar → `eliminarPerfil(idCliente)`: `inactivar()` + `cancelarSuscripcion` de cada una (RN-15). Se cierra la sesión y vuelve a M-01.
- **FA:** correo distinto → mensaje y no se elimina. Cancelar → sin cambios.

### CU-CLI-03 Modificar perfil
- **FP:** `consultarPerfil(idCliente)` → `CambiosPerfil` actual. M-07 con tres pestañas: datos personales y sitio (`validarDatosPerfil`), paquete y plan, dirección y tarjeta (`validarDatosPago`). *Guardar* manda `guardarCambios(idCliente, cambios)` con **solo** la parte de la pestaña activa (RN-14).
- **FA:** validación fallida → errores por campo. Cancelar → sin cambios.

### CU-EMP-02..04 / CU-DIS-02..04
- **Crear:** M-13 → `validarX` → `crearX` → `ResultadoOperacion(idGenerado)`. Empleado: cargo de `consultarRoles`. Distribuidor: se genera el código (RN-13), sin categoría.
- **Modificar / eliminar:** se llega desde el detalle (CON-02). Modificar: M-13 en modo edición → `validarX` → `modificarX(id, cambios)`. Eliminar: diálogo de confirmación → `eliminarX(id)` (baja lógica).
- **Reglas:** correo y documento únicos (`exito=false` con mensaje). El empleado entra luego con su cuenta externa (RN-02). El distribuidor no inicia sesión.

### CU-CON-01 Consultar listado · CU-CON-02 Consultar detalle
- **FP:** el tipo de entidad lo fija el CU que incluye la consulta o el selector de M-16 (administrador): `CLIENTE`, `EMPLEADO`, `DISTRIBUIDOR`. `consultarListado(tipo)` → `ResultadoConsulta.registros` (una línea por registro). Al seleccionar uno, `consultarDetalle(tipo, id)` → `ResultadoConsulta.detalleRegistro`.
- **FA:** lectura fallida → `exito=false` con mensaje ("no pudo obtenerse").
- La búsqueda por texto se hace en el frontend sobre el listado (el modelo no tiene filtro en la operación).

### CU-FAC-01 Cargar pago
- **Disparo:** `python manage.py cargar_pagos [--fecha]`, diario a las 02:00.
- **FP:** `cargarPago(fecha)` → `buscarPorCobrar(fecha)` → para cada una `requiereCobro(fecha)` y `cobrar(pasarela)` (RN-17, RN-18) → `actualizar`. Si quedó `SUSPENDIDA`, `notificador.notificar(correoCliente, …)`. Devuelve cuántas procesó.

### CU-DOM-01 Registrar solicitud · CU-DOM-02 Generar y enviar XML
- **FP (orden del DA-DOM-01):** M-09: nombre + extensión → `validarSolicitud` → `generarYEnviarSolicitudXML(datos)`: `generarDocumento(ConstructorXML())` → `enviar(registrador, documento)` → `ResultadoEnvio{exito, causa, xmlGenerado}` → `registrarSolicitudDominio(solicitud)` guarda la solicitud `ENVIADA` o `PENDIENTE_REENVIO` (RN-23). Mensaje: "registrada" o "quedó registrada y se reenviará".
- **FA:** formato inválido → errores, no se guarda. Cancelar → nada. BD caída al registrar → contingencia.
- **Resultado del envío (D-27, reemplaza D-19):** el servicio recuerda en memoria el resultado de `generarYEnviarSolicitudXML` y `registrarSolicitudDominio` lo usa para fijar el estado. La solicitud se guarda en una sola escritura; si la BD falla al escribir, queda en contingencia (202). El cliente sale del Identity Map (D-27 (3)): ningún paso lee la BD, así que con la BD caída desde antes la solicitud queda en contingencia (202).

### CU-COM-01 Calcular comisión · CU-COM-02 Generar cheque
- **Disparo:** `python manage.py liquidar_comisiones [--fecha]`, diario a las 03:00.
- **FP:** `calcularComision(fecha)` → `buscarDistribuidoresPorLiquidar(fecha)` → para cada uno `liquidar(fechaCorte)` (RN-26); si hay comisión, se inserta y se llama `generarCheque(LiquidacionComision)` (RN-28). Devuelve cuántos liquidó.
- **FA:** fallo → `registrarIntentoFallido()`; al tercero, `Notificador` avisa al administrador (RN-27). Cheque con BD caída → se respalda.

### CU-SOP-01 Registrar ticket
- **FP:** M-10 (desde el menú de cualquier rol): categoría y descripción → `validarTicket` → `registrarTicket(datosTicket)` → `ABIERTO` en el nivel 1. Se muestra el número del ticket.

### CU-SOP-02 Consultar tickets diario
- **FP:** M-17 con fecha (hoy por defecto) → `consultarTicketsDiario(fecha)` (RN-31) → seleccionar → detalle (movimientos).

### CU-SOP-03 Enrutar por nivel de servicio
- **FP:** en el detalle: observación + *Marcar resuelto* (`marcarResuelto`) o *Escalar de nivel* (`escalarTicket`) (RN-30). Se confirma el nuevo estado.
- **FA:** último nivel o ya resuelto → `exito=false` con mensaje.

### CU-MIG-01 Migrar registros legados
- **Fase 1:** M-19 *Ejecutar simulación* → `simularMigracion(idEjecutor)` → `ResultadoSimulacion(idProceso)` → `generarLogSimulacion(idProceso)` → `LogSimulacion` (válidos, inválidos, entradas).
- **Punto de control manual:** el administrador revisa el log.
- **Fase 2:** *Ejecutar migración real* → `ejecutarMigracion(idProceso)` → `ResultadoMigracion` (`EJECUTADA` o `REVERTIDA`, RN-34) → `generarReporteFinal(idProceso)` → `ReporteMigracion`.
- **Cancelar:** `cancelarMigracion(idProceso)` → `CANCELADA`.

### RT04 Contingencia
- **Actor:** el sistema; no hay pantalla ni intervención del administrador (D-26).
- **FP:** una escritura falla porque la BD no responde → `Mapeador.respaldar` → `GestorContingencia.respaldar` cifra el evento con el algoritmo activo y lo escribe en `ArchivoPlano`; el actor recibe 202 *solicitud recibida*. Después de cada evento respaldado el sistema escoge en memoria otro algoritmo al azar → `cambiarAlgoritmoCifrado(nombre)` (el gestor vuelve a cifrar los pendientes con él).
- **Sincronización automática:** cada minuto, si hay pendientes, el backend llama `sincronizarRespaldo()`. Si la BD sigue caída no hace nada y lo intenta en el siguiente ciclo; si responde, reinserta en orden y vacía el respaldo (RN-37).
