# Capa de servicio (DC-SRV-01)

Generado desde los diagramas finales de EA (versión corregida tras la revisión RevHAD6). Es la fuente de verdad de nombres, tipos y firmas. Convenciones: «P» = persistente (tiene `id`); `-` privado, `+` público, `#` protegido; sin getters ni setters; las operaciones que pueden fallar por una regla de negocio devuelven `Boolean`. Solo hay interfaces (`ServicioX`) y DTO. La implementación de cada interfaz (`ServicioXImpl` en código) no está en el modelo y recibe repositorios e integraciones por constructor.

## Interfaces de servicio

### ServicioAcceso  `«interface»`

Interfaz de servicio del módulo AUTH: inicio de sesión con el proveedor externo y autorregistro de clientes.

| Método | Descripción |
|---|---|
| `+iniciarSesion(codigoAutorizacion: String): ResultadoConsultaUsuario` | CU-AUTH-02. Cambia el código por la identidad del proveedor y consulta si la persona está registrada. |
| `+determinarRol(idUsuario: Integer): String` | CU-AUTH-02. Devuelve el rol con el que se muestra el menú. |
| `+validarRegistro(registro: DatosRegistro): ResultadoValidacion` | CU-AUTH-03. Valida los campos del formulario. |
| `+validarDatosPago(registro: DatosRegistro): ResultadoValidacion` | CU-AUTH-03. Valida la dirección y la tarjeta con el validador externo. |
| `+verificarCodigoDistribuidor(registro: DatosRegistro): ResultadoVerificacionCodigo` | CU-AUTH-03. Verifica el código de distribuidor ingresado. |
| `+registrarse(registro: DatosRegistro): ResultadoOperacion` | CU-AUTH-03. Crea la cuenta, el perfil y la suscripción del cliente. |
| `+consultarPaquetes(): ResultadoConsulta` | Lista los paquetes para el formulario de registro. |
| `+consultarPlanes(): ResultadoConsulta` | Lista los planes para el formulario de registro. |

### ServicioClientes  `«interface»`

Interfaz de servicio de la autogestión del perfil del cliente (módulo CLI).

| Método | Descripción |
|---|---|
| `+consultarPerfil(idCliente: Integer): CambiosPerfil` | CU-CLI-03. Carga el perfil actual del cliente. |
| `+validarDatosPerfil(datos: DatosPerfil): ResultadoValidacion` | CU-CLI-03. Valida los datos personales y del sitio editados. |
| `+validarDatosPago(datos: DatosPago): ResultadoValidacion` | CU-CLI-03. Valida la dirección y la tarjeta editadas. |
| `+guardarCambios(idCliente: Integer, cambios: CambiosPerfil): ResultadoOperacion` | CU-CLI-03. Guarda los cambios del perfil. |
| `+verificarCorreo(idCliente: Integer, correoIngresado: String): ResultadoValidacion` | CU-CLI-02. Compara el correo ingresado con el registrado. |
| `+eliminarPerfil(idCliente: Integer): ResultadoOperacion` | CU-CLI-02. Inactiva el perfil y cancela sus suscripciones. |

### ServicioEmpleados  `«interface»`

Interfaz de servicio de la administración de empleados (módulo EMP).

| Método | Descripción |
|---|---|
| `+validarEmpleado(datos: DatosEmpleado): ResultadoValidacion` | CU-EMP-02 y 03. Valida los campos del formulario. |
| `+crearEmpleado(datos: DatosEmpleado): ResultadoOperacion` | CU-EMP-02. Registra un empleado con su rol. |
| `+modificarEmpleado(idEmpleado: Integer, cambios: DatosEmpleado): ResultadoOperacion` | CU-EMP-03. Guarda los cambios del empleado. |
| `+eliminarEmpleado(idEmpleado: Integer): ResultadoOperacion` | CU-EMP-04. Inactiva al empleado. |
| `+consultarRoles(): ResultadoConsulta` | Lista los cargos para el formulario. |

### ServicioDistribuidores  `«interface»`

Interfaz de servicio de la administración de distribuidores (módulo DIS).

| Método | Descripción |
|---|---|
| `+validarDistribuidor(datos: DatosDistribuidor): ResultadoValidacion` | CU-DIS-02 y 03. Valida los campos del formulario. |
| `+crearDistribuidor(datos: DatosDistribuidor): ResultadoOperacion` | CU-DIS-02. Registra un distribuidor y genera su código. |
| `+modificarDistribuidor(idDistribuidor: Integer, cambios: DatosDistribuidor): ResultadoOperacion` | CU-DIS-03. Guarda los cambios del distribuidor. |
| `+eliminarDistribuidor(idDistribuidor: Integer): ResultadoOperacion` | CU-DIS-04. Inactiva al distribuidor. |

### ServicioConsultas  `«interface»`

Interfaz de servicio de las consultas de listado y detalle, parametrizadas por tipo de entidad (módulo CON).

| Método | Descripción |
|---|---|
| `+consultarListado(tipoEntidad: String): ResultadoConsulta` | CU-CON-01. Devuelve el listado resumido del tipo de entidad. |
| `+consultarDetalle(tipoEntidad: String, idSeleccionado: Integer): ResultadoConsulta` | CU-CON-02. Devuelve la vista ampliada del registro seleccionado. |

### ServicioFacturacion  `«interface»`

Interfaz de servicio del cobro automático diario (módulo FAC). La invoca el programador de tareas.

| Método | Descripción |
|---|---|
| `+cargarPago(fecha: Date): Integer` | CU-FAC-01. Cobra las suscripciones pendientes de la fecha y devuelve cuántos cobros procesó. |

### ServicioDominios  `«interface»`

Interfaz de servicio de la validación, envío y registro de solicitudes de dominio (módulo DOM).

| Método | Descripción |
|---|---|
| `+validarSolicitud(solicitud: DatosSolicitudDominio): ResultadoValidacion` | CU-DOM-01. Valida el formato del dominio. |
| `+generarYEnviarSolicitudXML(datosSolicitud: DatosSolicitudDominio): ResultadoEnvio` | CU-DOM-02. Construye el XML con el Builder y lo envía al registrador. |
| `+registrarSolicitudDominio(solicitud: DatosSolicitudDominio): ResultadoOperacion` | CU-DOM-01. Registra la solicitud de dominio. |

### ServicioComisiones  `«interface»`

Interfaz de servicio de la liquidación de comisiones y la emisión de cheques (módulo COM). La invoca el programador de tareas.

| Método | Descripción |
|---|---|
| `+calcularComision(fecha: Date): Integer` | CU-COM-01. Liquida a los distribuidores pendientes en la fecha y devuelve cuántos liquidó. |
| `+generarCheque(liquidacion: LiquidacionComision): ResultadoEmision` | CU-COM-02. Emite y registra el cheque de una liquidación. |

### ServicioSoporte  `«interface»`

Interfaz de servicio del registro, consulta y enrutamiento de tickets (módulo SOP).

| Método | Descripción |
|---|---|
| `+validarTicket(datosTicket: DatosTicket): ResultadoValidacion` | CU-SOP-01. Valida los campos del reporte. |
| `+registrarTicket(datosTicket: DatosTicket): ResultadoOperacion` | CU-SOP-01. Crea el ticket en el nivel de servicio inicial. |
| `+consultarTicketsDiario(fecha: Date): ResultadoConsulta` | CU-SOP-02. Lista los tickets de la fecha y los pendientes. |
| `+marcarResuelto(idTicket: Integer, idEmpleado: Integer, observacion: String): ResultadoOperacion` | CU-SOP-03. Marca el ticket como resuelto. |
| `+escalarTicket(idTicket: Integer, idEmpleado: Integer, observacion: String): ResultadoOperacion` | CU-SOP-03. Escala el ticket al siguiente nivel. |

### ServicioMigracion  `«interface»`

Interfaz de servicio de la migración de datos legados en dos fases (módulo MIG).

| Método | Descripción |
|---|---|
| `+simularMigracion(idEjecutor: Integer): ResultadoSimulacion` | CU-MIG-01. Lee, transforma y valida los registros sin escribir. |
| `+generarLogSimulacion(idProceso: Integer): LogSimulacion` | CU-MIG-01. Genera el log de la simulación. |
| `+ejecutarMigracion(idProceso: Integer): ResultadoMigracion` | CU-MIG-01. Vuelve a leer y escribe en una transacción; revierte si falla. |
| `+generarReporteFinal(idProceso: Integer): ReporteMigracion` | CU-MIG-01. Genera el reporte final. |
| `+cancelarMigracion(idProceso: Integer): ResultadoOperacion` | CU-MIG-01. Cancela el proceso y conserva el log. |

### ServicioContingencia  `«interface»`

Interfaz de servicio técnico de RT04: cambia el algoritmo de cifrado y sincroniza el respaldo con la base de datos.

| Método | Descripción |
|---|---|
| `+cambiarAlgoritmoCifrado(nombre: String): ResultadoOperacion` | RT04. Cambia el algoritmo de cifrado activo. |
| `+sincronizarRespaldo(): ResultadoOperacion` | RT04. Reinserta los eventos respaldados y vacía el respaldo. |

## Objetos de transferencia

### DatosCuenta  `«DTO»`

Datos que el proveedor externo autorizó a entregar sobre la persona autenticada.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-identificadorExterno` | `String` | Identificador estable de la persona en el proveedor. | Texto no vacío |
| `-nombre` | `String` | Nombre autorizado por el proveedor. | Texto no vacío |
| `-correo` | `String` | Correo autorizado por el proveedor. | Correo válido |

### ResultadoConsultaUsuario  `«DTO»`

Resultado de buscar a la persona autenticada entre los usuarios registrados.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-registrado` | `Boolean` | Indica si la persona ya tiene cuenta. | true / false |
| `-idUsuario` | `Integer [0..1]` | Usuario encontrado. | Entero o nulo |
| `-tipoUsuario` | `String [0..1]` | Tipo del usuario encontrado. | Cliente o Empleado, o nulo |
| `-rol` | `String [0..1]` | Cargo del empleado. | Nombre de rol o nulo |
| `-operaciones` | `String [0..*]` | Operaciones permitidas al rol. | Cero o más |
| `-datosAutenticados` | `DatosCuenta` | Datos del proveedor para ofrecer el registro (rol datosAutenticados). | Referencia obligatoria |

### DatosPerfil  `«DTO»`

Datos personales y del sitio web del cliente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-nombre` | `String` | Nombre (no editable). | Texto |
| `-correo` | `String` | Correo (no editable). | Correo válido |
| `-telefono` | `String` | Teléfono de contacto. | Dígitos, máx. 20 |
| `-lineaResidencia` | `String` | Dirección de residencia. | Texto no vacío |
| `-ciudadResidencia` | `String` | Ciudad de residencia. | Texto no vacío |
| `-codigoPostalResidencia` | `String` | Código postal de residencia. | Alfanumérico, máx. 10 |
| `-sitio` | `String` | Nombre del sitio web. | Alfanumérico |
| `-plataforma` | `String` | Plataforma deseada. | Windows o Unix |

### DatosPago  `«DTO»`

Dirección de facturación y datos de la tarjeta del cliente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-lineaFacturacion` | `String` | Dirección de facturación. | Texto no vacío |
| `-ciudadFacturacion` | `String` | Ciudad de facturación. | Texto no vacío |
| `-codigoPostalFacturacion` | `String` | Código postal de facturación. | Alfanumérico, máx. 10 |
| `-numeroTarjeta` | `String` | Número de la tarjeta. | Dígitos |
| `-vencimiento` | `Date` | Fecha de vencimiento. | Fecha futura |
| `-codigoSeguridad` | `String` | Código de seguridad; no se persiste. | 3 dígitos |
| `-franquicia` | `String` | Franquicia de la tarjeta. | VISA, MASTERCARD, DINERS |

### DatosRegistro  `«DTO»`

Formulario completo del autorregistro del cliente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-cuenta` | `DatosCuenta` | Datos del proveedor externo (rol cuenta). | Referencia obligatoria |
| `-perfil` | `DatosPerfil` | Datos personales y del sitio (rol perfil). | Referencia obligatoria |
| `-idPaquete` | `Integer` | Paquete elegido. | Id de paquete |
| `-idPlan` | `Integer` | Plan elegido. | Id de plan |
| `-pago` | `DatosPago` | Datos de pago (rol pago). | Referencia obligatoria |
| `-codigoDistribuidor` | `String [0..1]` | Código del distribuidor que refirió al cliente. | Texto o nulo |

### CambiosPerfil  `«DTO»`

Perfil del cliente para mostrarlo y modificarlo; en una modificación solo viene la parte que cambia.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-datosPersonales` | `DatosPerfil [0..1]` | Datos personales y del sitio (rol datosPersonales). | Referencia o nulo |
| `-idPaquete` | `Integer [0..1]` | Paquete nuevo. | Id o nulo |
| `-idPlan` | `Integer [0..1]` | Plan nuevo. | Id o nulo |
| `-datosPago` | `DatosPago [0..1]` | Datos de pago (rol datosPago). | Referencia o nulo |

### DatosEmpleado  `«DTO»`

Datos del formulario de creación o modificación de un empleado.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-nombre` | `String` | Nombre completo. | Texto no vacío |
| `-documento` | `String` | Documento de identidad. | Alfanumérico, máx. 20 |
| `-correo` | `String` | Correo con el que ingresará. | Correo válido |
| `-telefono` | `String` | Teléfono. | Dígitos, máx. 20 |
| `-idCargo` | `Integer` | Rol asignado. | Id de rol |

### DatosDistribuidor  `«DTO»`

Datos del formulario de creación o modificación de un distribuidor.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-nombre` | `String` | Nombre o razón social. | Texto no vacío |
| `-documento` | `String` | Documento de identidad. | Alfanumérico, máx. 20 |
| `-correo` | `String` | Correo de contacto. | Correo válido |
| `-telefono` | `String` | Teléfono. | Dígitos, máx. 20 |

### DatosSolicitudDominio  `«DTO»`

Datos de la solicitud de dominio que diligencia el cliente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-idCliente` | `Integer` | Cliente que solicita. | Id de cliente |
| `-nombre` | `String` | Nombre del dominio sin extensión. | Alfanumérico y guiones, máx. 63 |
| `-extension` | `String` | Extensión deseada. | .com, .co, .net, .org |

### DatosTicket  `«DTO»`

Datos del reporte de una novedad.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-idUsuario` | `Integer` | Usuario que reporta. | Id de usuario |
| `-categoria` | `String` | Tipo de novedad. | Valores de CategoriaTicket |
| `-descripcion` | `String` | Descripción del problema. | Texto no vacío |

### ResultadoValidacion  `«DTO»`

Resultado de validar los datos de un formulario.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-valido` | `Boolean` | Indica si los datos son válidos. | true / false |
| `-errores` | `String [0..*]` | Mensajes de los campos inválidos. | Cero o más |

### ResultadoVerificacionCodigo  `«DTO»`

Resultado de verificar el código de distribuidor del registro.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-valido` | `Boolean` | Indica si el código existe y está activo. | true / false |
| `-idDistribuidor` | `Integer [0..1]` | Distribuidor encontrado. | Id o nulo |
| `-nombreDistribuidor` | `String [0..1]` | Nombre del distribuidor encontrado. | Texto o nulo |

### ResultadoOperacion  `«DTO»`

Resultado de una operación de escritura.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-exito` | `Boolean` | Indica si la operación terminó bien. | true / false |
| `-mensaje` | `String` | Mensaje para el actor. | Texto |
| `-idGenerado` | `Integer [0..1]` | Id del registro creado. | Entero o nulo |
| `-enContingencia` | `Boolean` | Indica que la escritura quedó en el respaldo y se confirmará después. | true / false |

### ResultadoConsulta  `«DTO»`

Resultado de una consulta de listado o de detalle.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-exito` | `Boolean` | Indica si la consulta pudo hacerse. | true / false |
| `-mensaje` | `String [0..1]` | Mensaje de error. | Texto o nulo |
| `-registros` | `String [0..*]` | Filas resumidas del listado. | Cero o más |
| `-detalleRegistro` | `String [0..*]` | Campos del registro seleccionado. | Cero o más |

### ResultadoEnvio  `«DTO»`

Resultado de generar y enviar el XML de una solicitud de dominio.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-solicitud` | `DatosSolicitudDominio` | Solicitud enviada (rol solicitud). | Referencia obligatoria |
| `-exito` | `Boolean` | Indica si el envío llegó al registrador. | true / false |
| `-causa` | `String [0..1]` | Causa del fallo. | Texto o nulo |
| `-xmlGenerado` | `String` | Documento XML generado. | Texto XML |

### LiquidacionComision  `«DTO»`

Liquidación calculada que da origen a un cheque.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-idComision` | `Integer` | Comisión liquidada. | Id de comisión |
| `-idDistribuidor` | `Integer` | Beneficiario. | Id de distribuidor |
| `-montoComision` | `Decimal` | Monto a pagar. | Decimal > 0 |

### ResultadoEmision  `«DTO»`

Resultado de emitir un cheque.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-exito` | `Boolean` | Indica si el cheque se emitió y registró. | true / false |
| `-numeroCheque` | `String [0..1]` | Número del cheque emitido. | Texto o nulo |
| `-enContingencia` | `Boolean` | Indica que el registro quedó en el respaldo. | true / false |

### ResultadoSimulacion  `«DTO»`

Resultado de la fase de simulación de la migración.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-idProceso` | `Integer` | Proceso de migración creado. | Id |
| `-exito` | `Boolean` | Indica si se pudo leer el sistema legado. | true / false |
| `-registrosLeidos` | `Integer` | Registros leídos. | Entero ≥ 0 |

### LogSimulacion  `«DTO»`

Log de la simulación que el administrador revisa antes de aprobar.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-registrosValidos` | `Integer` | Registros válidos. | Entero ≥ 0 |
| `-registrosInvalidos` | `Integer` | Registros inválidos. | Entero ≥ 0 |
| `-entradas` | `String [0..*]` | Líneas del log. | Cero o más |

### ResultadoMigracion  `«DTO»`

Resultado de la ejecución real de la migración.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-exito` | `Boolean` | Indica si la ejecución terminó bien. | true / false |
| `-estado` | `String` | Estado final del proceso. | EJECUTADA o REVERTIDA |
| `-registrosMigrados` | `Integer` | Registros escritos. | Entero ≥ 0 |
| `-causa` | `String [0..1]` | Causa de la reversión. | Texto o nulo |

### ReporteMigracion  `«DTO»`

Reporte final de una migración ejecutada.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-idProceso` | `Integer` | Proceso reportado. | Id |
| `-clientesMigrados` | `Integer` | Clientes migrados. | Entero ≥ 0 |
| `-suscripcionesMigradas` | `Integer` | Suscripciones migradas. | Entero ≥ 0 |
| `-pagosMigrados` | `Integer` | Pagos migrados. | Entero ≥ 0 |
| `-fechaFin` | `Date` | Fecha y hora de fin. | Fecha-hora |
