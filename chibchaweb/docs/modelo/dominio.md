# Modelo de dominio (DC-MDO-01)

Generado desde los diagramas finales de EA (versión corregida tras la revisión RevHAD6). Es la fuente de verdad de nombres, tipos y firmas. Convenciones: «P» = persistente (tiene `id`); `-` privado, `+` público, `#` protegido; sin getters ni setters; las operaciones que pueden fallar por una regla de negocio devuelven `Boolean`. Las relaciones están en `relaciones.md`.

## Cuentas y Perfiles

### Usuario  `«P» · abstracta`

Clase abstracta que reúne los datos comunes de toda persona registrada en el sistema (clientes, empleados y distribuidores) y su posible vínculo con un proveedor de autenticación externo. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-nombre` | `String` | Nombre completo; en clientes proviene del proveedor externo y no se edita. | Cadena no vacía, máx. 120 |
| `-correo` | `String` | Correo electrónico de contacto y de vinculación de la cuenta. | Correo válido, único, máx. 120 |
| `-telefono` | `String` | Teléfono de contacto. | Dígitos y espacios, máx. 20 |
| `-activo` | `Boolean` | Indica si el usuario está vigente; la baja es lógica. | true / false |
| `-fechaRegistro` | `Date` | Fecha y hora de alta del usuario. | Fecha-hora no futura |
| `-fechaModificacion` | `Date` | Fecha y hora de la última modificación. | Fecha-hora ≥ fechaRegistro |
| `-cuenta` | `CuentaAcceso [0..1]` | Cuenta de acceso con el proveedor externo (rol cuenta). | Nula en distribuidores |

| Método | Descripción |
|---|---|
| `+esAutenticable(): Boolean` *(abstracto)* | Indica si el tipo de usuario puede ingresar al sistema; cada subclase lo resuelve. |
| `+vincularCuenta(identidad: IdentidadExterna): Boolean` | Crea la CuentaAcceso con el identificador verificado; devuelve falso si el usuario no es autenticable o ya tiene cuenta. |
| `+inactivar(): Boolean` | Realiza la baja lógica (activo = false); devuelve falso si ya estaba inactivo. |

### Cliente  `«P»`

Usuario que contrata el hospedaje. Se autoregistra, conserva sus direcciones y su medio de pago, y puede haber sido referido por un distribuidor. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-residencia` | `Direccion` | Dirección de residencia (rol residencia). | Referencia obligatoria |
| `-facturacion` | `Direccion` | Dirección de facturación (rol facturacion). | Referencia obligatoria, distinta de residencia |
| `-medioPago` | `MedioPago` | Medio de pago con el que se cobra (rol medioPago). | Referencia obligatoria |
| `-distribuidor` | `Distribuidor [0..1]` | Distribuidor que refirió al cliente (rol distribuidor). | Nula si no hubo código válido |
| `-suscripciones` | `Suscripcion [1..*]` | Suscripciones de hospedaje del cliente (rol suscripciones). | Al menos una |

| Método | Descripción |
|---|---|
| `+esAutenticable(): Boolean` | Devuelve verdadero: el cliente ingresa con su cuenta externa. |
| `+asociarDistribuidor(distribuidor: Distribuidor): Boolean` | Vincula al cliente con el distribuidor que lo refirió; devuelve falso si ya tiene uno o el distribuidor está inactivo. |
| `+validarDatosFacturacion(validador: ValidadorMedioPago): Boolean` | Valida las dos direcciones y delega en el medio de pago su validación antes de persistir (RF01). |
| `+agregarSuscripcion(suscripcion: Suscripcion): void` | Añade una suscripción a la colección. |
| `+cancelarSuscripcion(suscripcion: Suscripcion): Boolean` | Cancela una suscripción propia; devuelve falso si no le pertenece. |

### Empleado  `«P»`

Usuario del personal interno de ChibchaWEB. Sus permisos dependen del rol asignado (gestión, soporte o administrador). Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-documento` | `String` | Documento de identidad. | Alfanumérico único, máx. 20 |
| `-rol` | `Rol` | Cargo asignado (rol rol). | Referencia obligatoria a un Rol |

| Método | Descripción |
|---|---|
| `+esAutenticable(): Boolean` | Devuelve verdadero: el empleado ingresa con su cuenta externa. |
| `+puedeRealizar(operacion: String): Boolean` | Consulta en su rol si la operación está permitida. |

### Distribuidor  `«P»`

Usuario que refiere clientes a ChibchaWEB a cambio de una comisión. No se autentica: lo administra el personal de gestión. Es el contexto de la estrategia de categoría y liquida sus propias comisiones. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-documento` | `String` | Documento de identidad, requerido para emitir el cheque. | Alfanumérico único, máx. 20 |
| `-codigo` | `String` | Código que los clientes ingresan al registrarse. | Alfanumérico único, máx. 20, generado por el sistema |
| `-referidos` | `Cliente [0..*]` | Clientes registrados con su código (rol referidos). | Cero o más |
| `-comisiones` | `Comision [0..*]` | Comisiones liquidadas (rol comisiones). | Cero o más |
| `-intentosLiquidacion` | `Integer` | Liquidaciones fallidas seguidas; sirve para avisar al administrador. | Entero ≥ 0 |
| `-categoria` | `CategoriaDistribuidor` | Estrategia de categoría vigente (rol categoria). | Referencia obligatoria |
| `-fechaProximaLiquidacion` | `Date` | Fecha en que cierra el siguiente periodo de liquidación (mensual). | Fecha |

| Método | Descripción |
|---|---|
| `+esAutenticable(): Boolean` | Devuelve falso: el distribuidor no ingresa al sistema. |
| `+agregarReferido(cliente: Cliente): Boolean` | Añade un cliente a sus referidos; devuelve falso si ya estaba. |
| `+cantidadReferidos(): Integer` | Cuenta los clientes referidos. |
| `+agregarComision(comision: Comision): void` | Añade una comisión liquidada. |
| `+registrarIntentoFallido(): Integer` | Suma un intento de liquidación fallido y devuelve el total. |
| `+reiniciarIntentos(): void` | Pone en cero los intentos tras una liquidación exitosa. |
| `+recalcularCategoria(opciones: CategoriaDistribuidor [1..*]): Boolean` | Asigna la estrategia cuyo aplicaA es verdadero para su cantidad de referidos; devuelve verdadero si la categoría cambió. |
| `+porcentajeComision(): Decimal` | Delega en la categoría vigente el porcentaje de comisión. |
| `+requiereLiquidacion(fecha: Date): Boolean` | Indica si su periodo cerró en la fecha dada o quedó pendiente de un día anterior. |
| `+liquidar(fechaCorte: Date): Comision [0..1]` | Reúne los pagos exitosos no comisionados de sus referidos y crea la Comision con la categoría vigente; devuelve nulo si no hay pagos. |

### CuentaAcceso  `«P»`

Vínculo entre un usuario y su identidad en el proveedor de autenticación externo (OAuth 2.0). Permite reconocer al usuario en cada ingreso. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-identificadorExterno` | `String` | Identificador estable (sub) del usuario en el proveedor. | Cadena no vacía, máx. 255; única por proveedor |
| `-proveedor` | `String` | Nombre del proveedor de autenticación. | Cadena no vacía, máx. 50 |
| `-fechaVinculacion` | `Date` | Fecha y hora en que se vinculó la cuenta. | Fecha-hora |
| `-ultimoAcceso` | `Date` | Fecha y hora del último ingreso. | Fecha-hora o nulo |
| `-titular` | `Usuario` | Usuario dueño de la cuenta (rol titular). | Referencia obligatoria |

| Método | Descripción |
|---|---|
| `+coincideCon(identificadorExterno: String): Boolean` | Compara un identificador externo con el de la cuenta. |
| `+registrarAcceso(): void` | Actualiza la fecha del último acceso. |

### Rol  `«P»`

Cargo de un empleado con el conjunto de operaciones que tiene permitido realizar. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-nombre` | `String` | Nombre del cargo. | Gestión, Soporte, Administrador |
| `-operaciones` | `String [0..*]` | Operaciones permitidas al cargo. | Cero o más nombres de operación, sin repetir |

| Método | Descripción |
|---|---|
| `+otorgar(operacion: String): void` | Añade una operación permitida. |
| `+revocar(operacion: String): Boolean` | Retira una operación permitida; devuelve falso si no la tenía. |
| `+permite(operacion: String): Boolean` | Indica si la operación está permitida. |

### Direccion  `«P»`

Dirección postal de un cliente; cada cliente tiene una de residencia y una de facturación. Persistente con tabla propia (Foreign Key Mapping).

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-linea` | `String` | Calle, número y complemento. | Cadena no vacía, máx. 150 |
| `-ciudad` | `String` | Ciudad. | Cadena no vacía, máx. 80 |
| `-codigoPostal` | `String` | Código postal. | Alfanumérico, máx. 10 |
| `-pais` | `String` | País. | Cadena no vacía, máx. 60 |

| Método | Descripción |
|---|---|
| `+validar(): Boolean` | Verifica que los campos obligatorios estén completos y con formato válido. |

### MedioPago  `«P» · abstracta`

Clase abstracta para los medios con los que se cobra a un cliente. Permite incorporar nuevos medios (p. ej. cheques personales) sin modificar Cliente ni Suscripcion (Strategy por polimorfismo). Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |

| Método | Descripción |
|---|---|
| `+validar(validador: ValidadorMedioPago): Boolean` *(abstracto)* | Valida el medio de pago con el verificador externo. |
| `+estaVigente(): Boolean` *(abstracto)* | Indica si el medio puede usarse para cobrar. |
| `+descripcion(): String` *(abstracto)* | Devuelve una representación segura del medio para mostrar. |

### TarjetaCredito  `«P»`

Medio de pago basado en tarjeta de crédito de una franquicia aceptada. Implementa la validación local (franquicia y vigencia) y delega la verificación externa. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-numero` | `String` | Número de la tarjeta; se almacena cifrado. | 13 a 19 dígitos que cumplan el patrón de la franquicia |
| `-vencimiento` | `Date` | Fecha de vencimiento. | Mes/año no vencido al registrar |
| `-codigoSeguridad` | `String` | Código de verificación; solo se usa para validar, no se persiste ni se respalda. | 3 o 4 dígitos |
| `-franquicia` | `Franquicia` | Franquicia de la tarjeta (rol franquicia). | VISA, MASTERCARD o DINERS |

| Método | Descripción |
|---|---|
| `+validar(validador: ValidadorMedioPago): Boolean` | Comprueba que la franquicia reconozca el número y que esté vigente; luego pide la verificación externa con validador.verificar(this). |
| `+estaVigente(): Boolean` | Indica si la fecha de vencimiento no ha pasado. |
| `+descripcion(): String` | Devuelve el número enmascarado (franquicia y últimos cuatro dígitos). |

### Franquicia  `«P»`

Catálogo de franquicias de tarjeta aceptadas (VISA, MASTERCARD, DINERS), con el patrón que reconoce sus números. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-nombre` | `String` | Nombre de la franquicia. | VISA, MASTERCARD, DINERS |
| `-patronNumero` | `String` | Expresión regular que reconoce los números de la franquicia. | Expresión regular válida, máx. 100 |

| Método | Descripción |
|---|---|
| `+reconoceNumero(numero: String): Boolean` | Indica si el número cumple el patrón de la franquicia. |

## Hospedaje

### PaqueteHosting  `«P»`

Catálogo de paquetes de hospedaje (Chibcha-Plata, Chibcha-Oro, Chibcha-Platino) con su tarifa mensual en USD. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-nombre` | `String` | Nombre comercial del paquete. | Chibcha-Plata, Chibcha-Oro, Chibcha-Platino |
| `-tarifaMensual` | `Decimal` | Tarifa mensual de lista en USD. | Decimal > 0 (5.00, 10.00, 20.00) |
| `-descripcion` | `String` | Descripción del paquete. | Texto libre |

| Método | Descripción |
|---|---|
| `+calcularMonto(plan: PlanPago): Decimal` | Calcula tarifa × meses del plan con el descuento del plan aplicado. |

### PlanPago  `«P»`

Catálogo de planes de pago (mensual, trimestral, semestral, anual) con su duración y descuento por compromiso. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-nombre` | `String` | Nombre del plan. | Mensual, Trimestral, Semestral, Anual |
| `-meses` | `Integer` | Duración del periodo de cobro. | 1, 3, 6 o 12 |
| `-descuento` | `Decimal` | Descuento por compromiso. | 0.00 a 1.00 (0, 0.05, 0.10, 0.15) |

| Método | Descripción |
|---|---|
| `+aplicarDescuento(monto: Decimal): Decimal` | Devuelve el monto con el descuento del plan. |

### SitioWeb  `«P»`

Sitio hospedado de un cliente, con el subdominio asignado al registrarse y su plataforma. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-subdominio` | `String` | Dominio por defecto asignado al registrarse. | Alfanumérico único, máx. 120 |
| `-plataforma` | `Plataforma` | Plataforma de hospedaje. | Valores de Plataforma |

### Suscripcion  `«P»`

Contrato de hospedaje de un cliente: une sitio, paquete y plan, y lleva el ciclo de cobro con su política de reintentos. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-fechaInicio` | `Date` | Fecha de inicio del servicio. | Fecha |
| `-fechaCorte` | `Date` | Próxima fecha de cobro. | Fecha ≥ fechaInicio |
| `-titular` | `Cliente` | Cliente dueño (rol titular). | Referencia obligatoria |
| `-sitio` | `SitioWeb` | Sitio hospedado (rol sitio). | Referencia obligatoria, única |
| `-paquete` | `PaqueteHosting` | Paquete contratado (rol paquete). | Referencia obligatoria |
| `-plan` | `PlanPago` | Plan de pago contratado (rol plan). | Referencia obligatoria |
| `-pagos` | `Pago [0..*]` | Historial de cobros (rol pagos). | Cero o más |
| `-intentosFallidos` | `Integer` | Cobros fallidos seguidos del periodo actual. | Entero de 0 a 4 |
| `-fechaProximoIntento` | `Date [0..1]` | Fecha del siguiente reintento de cobro. | Fecha o nulo |
| `-estado` | `EstadoSuscripcion` | Estado de la suscripción. | Valores de EstadoSuscripcion |

| Método | Descripción |
|---|---|
| `+montoDelPeriodo(): Decimal` | Pide al paquete el monto del periodo según el plan. |
| `+requiereCobro(fecha: Date): Boolean` | Indica si la fecha de corte llegó o si hay un reintento programado para la fecha dada. |
| `+avanzarCorte(): void` | Mueve la fecha de corte según los meses del plan, tras un cobro exitoso. |
| `+cambiarPaquete(nuevo: PaqueteHosting): Boolean` | Cambia el paquete contratado; devuelve falso si la suscripción está suspendida, cancelada o es el mismo paquete. |
| `+cambiarPlan(nuevo: PlanPago): Boolean` | Cambia el plan de pago; devuelve falso en los mismos casos que cambiarPaquete. |
| `+agregarPago(pago: Pago): void` | Añade un pago al historial. |
| `+suspender(): Boolean` | Pasa a SUSPENDIDA al agotar los reintentos; devuelve falso si ya estaba suspendida o cancelada. |
| `+cobrar(pasarela: PasarelaPago): Pago` | Cobra el monto del periodo y crea el Pago. Si sale bien reinicia los intentos y avanza el corte; si falla suma un intento y programa el siguiente a tres días, y al cuarto fallo suspende. |
| `+cancelar(): Boolean` | Pasa a CANCELADA por baja voluntaria; devuelve falso si ya estaba cancelada. |

### Plataforma  `«enumeration»`

Enumeración de las plataformas de hospedaje ofrecidas.

Literales: `WINDOWS`, `UNIX`

### EstadoSuscripcion  `«enumeration»`

Enumeración de los estados de una suscripción según la política de cobro.

Literales: `ACTIVA`, `EN_MORA`, `SUSPENDIDA`, `CANCELADA`

## Facturación y Comisiones

### Pago  `«P»`

Resultado de un intento de cobro periódico sobre una suscripción, exitoso o fallido. Los pagos exitosos sustentan las comisiones. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-monto` | `Decimal` | Monto cobrado en USD. | Decimal > 0 |
| `-fecha` | `Date` | Fecha y hora del intento de cobro. | Fecha-hora |
| `-estado` | `EstadoPago` | Resultado del cobro. | Valores de EstadoPago |
| `-referenciaFranquicia` | `String [0..1]` | Referencia devuelta por el procesador. | Cadena, máx. 100; nula si el cobro falló |
| `-comisionado` | `Boolean` | Indica si el pago ya sustentó una comisión. | true / false |
| `-suscripcion` | `Suscripcion` | Suscripción cobrada (rol suscripcion). | Referencia obligatoria |

| Método | Descripción |
|---|---|
| `+esExitoso(): Boolean` | Indica si el cobro fue exitoso. |
| `+estaDisponibleParaComision(): Boolean` | Indica si es exitoso y aún no sustenta una comisión. |
| `+marcarComisionado(): Boolean` | Marca el pago como comisionado; devuelve falso si no fue exitoso o ya lo estaba. |

### Comision  `«P»`

Liquidación de un periodo para un distribuidor. Conserva la categoría y el porcentaje aplicados como constancia histórica. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-fechaInicio` | `Date` | Inicio del periodo liquidado. | Fecha |
| `-fechaFin` | `Date` | Fin del periodo liquidado. | Fecha ≥ fechaInicio |
| `-clientesReferidos` | `Integer` | Clientes referidos contados en la liquidación. | Entero ≥ 0 |
| `-nombreCategoria` | `String` | Categoría aplicada (constancia histórica). | Básico o Premium |
| `-porcentaje` | `Decimal` | Porcentaje aplicado (constancia histórica). | 0.10 o 0.15 |
| `-beneficiario` | `Distribuidor` | Distribuidor que recibe la comisión (rol beneficiario). | Referencia obligatoria |
| `-pagosBase` | `Pago [1..*]` | Pagos exitosos que sustentan la comisión (rol pagosBase). | Al menos uno |
| `-cheque` | `Cheque [0..1]` | Cheque emitido (rol cheque). | Nulo hasta emitirse |

| Método | Descripción |
|---|---|
| `+agregarPagoBase(pago: Pago): Boolean` | Añade un pago y lo marca como comisionado; devuelve falso si no está disponible. |
| `+calcularMonto(): Decimal` | Suma los pagos base y aplica el porcentaje. |
| `+asociarCheque(cheque: Cheque): Boolean` | Asocia el cheque emitido; devuelve falso si ya tenía uno. |
| `+tieneCheque(): Boolean` | Indica si ya se emitió el cheque. |

### Cheque  `«P»`

Cheque emitido a nombre de un distribuidor por el monto de una comisión. Su emisión es irreversible. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-numero` | `String` | Número del cheque. | Alfanumérico único, máx. 30 |
| `-beneficiario` | `String` | Nombre del distribuidor copiado al emitir. | Cadena no vacía, máx. 120 |
| `-monto` | `Decimal` | Monto del cheque en USD. | Decimal > 0 |
| `-fechaEmision` | `Date` | Fecha de emisión. | Fecha |

| Método | Descripción |
|---|---|
| `+montoEnLetras(): String` | Devuelve el monto escrito en letras para imprimir el cheque. |

### CategoriaDistribuidor  `«interface»`

Interfaz de la estrategia que determina la categoría del distribuidor y su porcentaje de comisión (patrón Strategy).

| Método | Descripción |
|---|---|
| `+nombre(): String` | Devuelve el nombre de la categoría. |
| `+porcentaje(): Decimal` | Devuelve el porcentaje de comisión. |
| `+aplicaA(cantidadReferidos: Integer): Boolean` | Indica si la categoría corresponde a la cantidad de referidos. |

### CategoriaBasica

Estrategia de categoría Básica: hasta 100 clientes referidos, comisión del 10 %.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-porcentajeComision` | `Decimal = 0.10` | Porcentaje de comisión de la categoría. | Constante 0.10 |
| `-limiteSuperior` | `Integer = 100` | Máximo de clientes referidos de la categoría. | Constante 100 |

| Método | Descripción |
|---|---|
| `+nombre(): String` | Devuelve "Básico". |
| `+porcentaje(): Decimal` | Devuelve 0.10. |
| `+aplicaA(cantidadReferidos: Integer): Boolean` | Verdadero si la cantidad es ≤ 100. |

### CategoriaPremium

Estrategia de categoría Premium: más de 100 clientes referidos, comisión del 15 %.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-porcentajeComision` | `Decimal = 0.15` | Porcentaje de comisión de la categoría. | Constante 0.15 |
| `-limiteInferior` | `Integer = 101` | Mínimo de clientes referidos de la categoría. | Constante 101 |

| Método | Descripción |
|---|---|
| `+nombre(): String` | Devuelve "Premium". |
| `+porcentaje(): Decimal` | Devuelve 0.15. |
| `+aplicaA(cantidadReferidos: Integer): Boolean` | Verdadero si la cantidad es ≥ 101. |

### EstadoPago  `«enumeration»`

Enumeración de los resultados posibles de un cobro.

Literales: `EXITOSO`, `FALLIDO`

## Dominios Web

### SolicitudDominio  `«P»`

Solicitud de un dominio propio hecha por un cliente. Es el director del Builder que arma el documento y registra el resultado del envío. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-nombre` | `String` | Nombre del dominio sin extensión. | Alfanumérico y guiones, sin guion inicial ni final, máx. 63 |
| `-extension` | `String` | Extensión del dominio. | Extensión admitida (.com, .co, .net, .org) |
| `-fechaSolicitud` | `Date` | Fecha y hora de la solicitud. | Fecha-hora |
| `-fechaEnvio` | `Date [0..1]` | Fecha y hora del envío al registrador. | Fecha-hora o nulo |
| `-estado` | `EstadoSolicitud` | Estado de la solicitud. | Valores de EstadoSolicitud |
| `-solicitante` | `Cliente` | Cliente que solicita (rol solicitante). | Referencia obligatoria |

| Método | Descripción |
|---|---|
| `+dominioCompleto(): String` | Devuelve nombre más extensión. |
| `+esValida(): Boolean` | Valida el nombre (alfanumérico y guiones, sin guion inicial ni final, máx. 63) y que la extensión esté admitida. |
| `+requiereEnvio(): Boolean` | Indica si la solicitud está registrada o pendiente de reenvío. |
| `+generarDocumento(constructor: ConstructorSolicitud): String` | Actúa como director del Builder: invoca los pasos del constructor con sus datos y devuelve el documento. |
| `+enviar(registrador: RegistradorDominio, documento: String): Boolean` | Envía el documento con el registrador; queda ENVIADA con su fecha si llega, o PENDIENTE_REENVIO si falla. Devuelve el resultado del envío. |

### ConstructorSolicitud  `«interface»`

Interfaz del constructor que arma por partes el documento de la solicitud de dominio (patrón Builder).

| Método | Descripción |
|---|---|
| `+iniciarDocumento(): void` | Inicia un documento vacío. |
| `+agregarSolicitante(cliente: Cliente): void` | Agrega los datos del solicitante. |
| `+agregarDominio(nombre: String, extension: String): void` | Agrega el dominio solicitado. |
| `+agregarFecha(fecha: Date): void` | Agrega la fecha de la solicitud. |
| `+obtenerResultado(): String` | Devuelve el documento terminado. |

### ConstructorXML

Constructor concreto que produce el documento XML con el formato definido por ChibchaWEB para los registradores.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-contenido` | `String` | Documento XML en construcción. | Texto XML; vacío al iniciar |

| Método | Descripción |
|---|---|
| `+iniciarDocumento(): void` | Inicia el XML con su encabezado. |
| `+agregarSolicitante(cliente: Cliente): void` | Agrega el elemento del solicitante. |
| `+agregarDominio(nombre: String, extension: String): void` | Agrega el elemento del dominio. |
| `+agregarFecha(fecha: Date): void` | Agrega el elemento de fecha. |
| `+obtenerResultado(): String` | Cierra y devuelve el XML. |

### EstadoSolicitud  `«enumeration»`

Enumeración de los estados de una solicitud de dominio.

Literales: `REGISTRADA`, `ENVIADA`, `PENDIENTE_REENVIO`

## Soporte

### Ticket  `«P»`

Novedad técnica reportada por un usuario. Registra su nivel de servicio actual y la trazabilidad de sus cambios. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-descripcion` | `String` | Descripción del problema. | Texto no vacío |
| `-fechaCreacion` | `Date` | Fecha y hora del reporte. | Fecha-hora |
| `-categoria` | `CategoriaTicket` | Tipo de novedad. | Valores de CategoriaTicket |
| `-estado` | `EstadoTicket` | Estado actual. | Valores de EstadoTicket |
| `-reportante` | `Usuario` | Usuario que reporta (rol reportante). | Referencia obligatoria |
| `-sitioAfectado` | `SitioWeb [0..1]` | Sitio afectado (rol sitioAfectado). | Nulo si la novedad no es de un sitio |
| `-nivelActual` | `NivelServicio` | Nivel de servicio que atiende (rol nivelActual). | Referencia obligatoria |
| `-movimientos` | `MovimientoTicket [0..*]` | Trazabilidad de cambios (rol movimientos). | Cero o más |

| Método | Descripción |
|---|---|
| `+escalar(siguiente: NivelServicio, responsable: Empleado, observacion: String): Boolean` | Pasa el ticket al nivel siguiente y registra el movimiento; devuelve falso si está resuelto o en el último nivel. |
| `+resolver(responsable: Empleado, observacion: String): Boolean` | Marca el ticket como resuelto y registra el movimiento; devuelve falso si ya estaba resuelto. |
| `+estaAbierto(): Boolean` | Indica si el ticket no está resuelto. |
| `+registrarMovimiento(movimiento: MovimientoTicket): Boolean` | Añade un movimiento al historial; devuelve falso si el ticket está resuelto. |
| `+ultimoMovimiento(): MovimientoTicket` | Devuelve el movimiento más reciente. |
| `+historial(): MovimientoTicket [0..*]` | Devuelve los movimientos en orden cronológico. |

### MovimientoTicket  `«P»`

Registro de un cambio de estado o de nivel de un ticket, con su responsable. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-fecha` | `Date` | Fecha y hora del cambio. | Fecha-hora |
| `-observacion` | `String` | Observación del responsable. | Texto libre |
| `-estadoResultante` | `EstadoTicket` | Estado del ticket tras el cambio. | Valores de EstadoTicket |
| `-nivelResultante` | `NivelServicio` | Nivel del ticket tras el cambio (rol nivelResultante). | Referencia obligatoria |
| `-responsable` | `Empleado` | Empleado que registra el cambio (rol responsable). | Referencia obligatoria |

| Método | Descripción |
|---|---|
| `+resultaEnResolucion(): Boolean` | Indica si el movimiento resolvió el ticket. |

### NivelServicio  `«P»`

Catálogo ordenado de niveles de atención (soporte, gestión, desarrollo) por los que se escala un ticket. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-nombre` | `String` | Nombre del nivel. | Soporte, Gestión, Desarrollo |
| `-orden` | `Integer` | Posición en la secuencia de escalamiento. | Entero ≥ 1, único |
| `-esUltimo` | `Boolean` | Indica si es el último nivel. | true / false |

| Método | Descripción |
|---|---|
| `+puedeEscalar(): Boolean` | Indica si existe un nivel siguiente. |
| `+precede(otro: NivelServicio): Boolean` | Indica si este nivel va antes que otro. |

### CategoriaTicket  `«enumeration»`

Enumeración de los tipos de novedad que puede reportar un usuario.

Literales: `RENDIMIENTO`, `CORREO`, `BASE_DATOS`, `DOMINIO`, `OTRA`

### EstadoTicket  `«enumeration»`

Enumeración de los estados de un ticket.

Literales: `ABIERTO`, `ESCALADO`, `RESUELTO`

## Migración

### ProcesoMigracion  `«P»`

Ejecución de la migración del sistema legado en dos fases (simulación y ejecución real) con punto de control manual. Persistente; los registros leídos no se persisten.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-fechaInicio` | `Date` | Fecha y hora de inicio. | Fecha-hora |
| `-fechaFin` | `Date [0..1]` | Fecha y hora de finalización. | Fecha-hora o nulo |
| `-estado` | `EstadoMigracion` | Estado del proceso. | Valores de EstadoMigracion |
| `-ejecutor` | `Empleado` | Administrador que ejecuta (rol ejecutor). | Referencia obligatoria |
| `-registros` | `RegistroLegado [0..*]` | Registros leídos del sistema legado (rol registros); no persistentes. | Cero o más |
| `-log` | `EntradaLog [0..*]` | Entradas del log (rol log). | Cero o más |
| `-creador` | `CreadorRegistroLegado` | Creador que instancia los registros legados (rol creador); no persistente. | Referencia obligatoria |

| Método | Descripción |
|---|---|
| `+simular(fuente: FuenteLegada): void` | Lee la fuente, crea cada registro con su creador, lo valida y llena el log sin escribir datos. |
| `+agregarEntrada(entrada: EntradaLog): void` | Añade una entrada al log. |
| `+cantidadValidos(): Integer` | Cuenta los registros válidos. |
| `+cantidadInvalidos(): Integer` | Cuenta los registros inválidos. |
| `+aprobar(): Boolean` | Pasa a APROBADA; devuelve falso si no está SIMULADA. |
| `+cancelar(): Boolean` | Pasa a CANCELADA; devuelve falso si ya se ejecutó. |
| `+puedeEjecutarse(): Boolean` | Indica si el proceso está aprobado. |
| `+marcarEjecutado(): Boolean` | Pasa a EJECUTADA y registra la fecha de fin; devuelve falso si no está APROBADA. |
| `+marcarRevertido(): Boolean` | Pasa a REVERTIDA y registra la fecha de fin; devuelve falso si no está APROBADA. |
| `+prepararEjecucion(fuente: FuenteLegada): void` | Vuelve a leer y crear los registros sin escribir en el log y verifica que los válidos coincidan con la simulación. |
| `+agregarRegistro(registro: RegistroLegado): void` | Añade un registro leído del sistema legado. |
| `+registrosValidos(): RegistroLegado [0..*]` | Devuelve los registros que pasaron la validación. |
| `+entradas(): EntradaLog [0..*]` | Devuelve las entradas del log en orden. |

### EntradaLog  `«P»`

Línea del log de una migración: resultado de validar un registro o mensaje del proceso. Persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-id` | `Integer` | Identificador único asignado por la base de datos (Identity Field). | Entero positivo, autoincremental |
| `-fecha` | `Date` | Fecha y hora de la entrada. | Fecha-hora |
| `-nivel` | `NivelLog` | Severidad. | Valores de NivelLog |
| `-mensaje` | `String` | Mensaje de la entrada. | Texto no vacío |
| `-identificadorLegado` | `String [0..1]` | Identificador del registro legado asociado. | Cadena, máx. 50, o nulo |
| `-tipoRegistro` | `String [0..1]` | Tipo del registro legado asociado. | CLIENTE, HOSTING, PAGO o nulo |

| Método | Descripción |
|---|---|
| `+esError(): Boolean` | Indica si la entrada es de nivel ERROR. |

### RegistroLegado  `abstracta`

Clase abstracta para un registro leído del sistema legado; cada subtipo aplica sus propias reglas de validación. Producto abstracto del Factory Method. No persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-identificadorLegado` | `String` | Identificador del registro en el sistema legado. | Cadena no vacía |
| `-valido` | `Boolean` | Resultado de la última validación. | true / false |

| Método | Descripción |
|---|---|
| `+validar(): Boolean` *(abstracto)* | Aplica las reglas del subtipo y actualiza valido. |
| `+describirErrores(): String` | Describe los errores encontrados en la validación. |

### ClienteLegado

Registro legado con los datos de un cliente. No persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-nombre` | `String` | Nombre del cliente. | Cadena |
| `-correo` | `String` | Correo del cliente. | Cadena; se valida formato |
| `-direccion` | `String` | Dirección en formato libre del legado. | Cadena |
| `-numeroTarjeta` | `String` | Número de tarjeta registrado. | Cadena; se valida contra la franquicia |
| `-telefono` | `String` | Teléfono. | Cadena |
| `-vencimientoTarjeta` | `Date` | Vencimiento de la tarjeta. | Fecha |
| `-franquicia` | `String` | Franquicia de la tarjeta. | Cadena; debe existir en el catálogo |

| Método | Descripción |
|---|---|
| `+validar(): Boolean` | Valida correo, dirección y tarjeta. |
| `+aCliente(): Cliente` | Construye el Cliente con sus direcciones y tarjeta. |

### HostingLegado

Registro legado de un servicio de hospedaje; su validación contra el catálogo actual garantiza la confiabilidad exigida en RF08. No persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-identificadorCliente` | `String` | Identificador legado del cliente dueño. | Cadena; debe existir entre los clientes migrados |
| `-subdominio` | `String` | Subdominio del sitio. | Cadena única |
| `-paquete` | `String` | Nombre del paquete en el legado. | Debe existir en el catálogo de paquetes |
| `-plan` | `String` | Nombre del plan en el legado. | Debe existir en el catálogo de planes |
| `-plataforma` | `String` | Plataforma del sitio. | WINDOWS o UNIX |

| Método | Descripción |
|---|---|
| `+validar(): Boolean` | Valida que paquete, plan y plataforma existan en el catálogo actual. |
| `+aSuscripcion(titular: Cliente, paquete: PaqueteHosting, plan: PlanPago): Suscripcion` | Construye la Suscripcion y su SitioWeb. |

### PagoLegado

Registro legado del historial de pagos de un cliente. No persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-identificadorCliente` | `String` | Identificador legado del cliente. | Cadena; debe existir entre los clientes migrados |
| `-monto` | `Decimal` | Monto pagado. | Decimal > 0 |
| `-fecha` | `Date` | Fecha del pago. | Fecha no futura |
| `-referencia` | `String` | Referencia del pago en el legado. | Cadena |

| Método | Descripción |
|---|---|
| `+validar(): Boolean` | Valida monto y fecha. |
| `+aPago(suscripcion: Suscripcion): Pago` | Construye el Pago exitoso, marcado como comisionado. |

### CreadorRegistroLegado

Creador del Factory Method en su variante parametrizada: un único método fábrica instancia el subtipo de registro legado según el tipo leído. No persistente.

| Método | Descripción |
|---|---|
| `+crearRegistro(tipo: String, datos: String): RegistroLegado` | Método fábrica: instancia el subtipo de registro que corresponde al tipo (cliente, hosting o pago). |

### EstadoMigracion  `«enumeration»`

Enumeración de los estados del proceso de migración.

Literales: `CREADA`, `SIMULADA`, `APROBADA`, `EJECUTADA`, `REVERTIDA`, `CANCELADA`

### NivelLog  `«enumeration»`

Enumeración de la severidad de una entrada del log de migración.

Literales: `INFO`, `ADVERTENCIA`, `ERROR`

## Respaldo y Contingencia

### GestorContingencia

Respalda en archivo plano cifrado las escrituras que fallan porque la base de datos no está disponible (RT04). Mantiene solo la estrategia de cifrado activa. Lo invoca la capa de persistencia.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-algoritmo` | `AlgoritmoCifrado` | Estrategia de cifrado activa (rol algoritmo). | Referencia obligatoria |
| `-medio` | `MedioRespaldo` | Medio de respaldo en uso (rol medio). | Referencia obligatoria |

| Método | Descripción |
|---|---|
| `+cambiarAlgoritmo(nuevo: AlgoritmoCifrado): Boolean` | Activa una nueva estrategia de cifrado y vuelve a cifrar con ella los registros pendientes; devuelve falso si falla. |
| `+respaldar(tipoEvento: String, contenido: String): Boolean` | Cifra el contenido con el algoritmo activo y lo escribe en el medio; devuelve falso si el medio no está disponible. |
| `+recuperarPendientes(): String [0..*]` | Lee y descifra los registros pendientes. |
| `+confirmarSincronizacion(): Boolean` | Vacía el medio una vez sincronizado; devuelve falso si falla. |

### AlgoritmoCifrado  `«interface»`

Interfaz de la estrategia de cifrado; el algoritmo activo se elige en tiempo de ejecución (patrón Strategy).

| Método | Descripción |
|---|---|
| `+nombre(): String` | Devuelve el nombre del algoritmo. |
| `+cifrar(contenido: String): String` | Cifra el contenido. |
| `+descifrar(contenido: String): String` | Descifra el contenido. |

### CifradoAES

Estrategia de cifrado con AES.

| Método | Descripción |
|---|---|
| `+nombre(): String` | Devuelve el nombre del algoritmo. |
| `+cifrar(contenido: String): String` | Cifra el contenido. |
| `+descifrar(contenido: String): String` | Descifra el contenido. |

### CifradoChaCha20

Estrategia de cifrado con ChaCha20.

| Método | Descripción |
|---|---|
| `+nombre(): String` | Devuelve el nombre del algoritmo. |
| `+cifrar(contenido: String): String` | Cifra el contenido. |
| `+descifrar(contenido: String): String` | Descifra el contenido. |

### CifradoCamellia

Estrategia de cifrado con Camellia.

| Método | Descripción |
|---|---|
| `+nombre(): String` | Devuelve el nombre del algoritmo. |
| `+cifrar(contenido: String): String` | Cifra el contenido. |
| `+descifrar(contenido: String): String` | Descifra el contenido. |

### CifradoTwofish

Estrategia de cifrado con Twofish.

| Método | Descripción |
|---|---|
| `+nombre(): String` | Devuelve el nombre del algoritmo. |
| `+cifrar(contenido: String): String` | Cifra el contenido. |
| `+descifrar(contenido: String): String` | Descifra el contenido. |

### MedioRespaldo  `«interface»`

Interfaz del medio donde se guarda el respaldo de contingencia; separa al gestor del medio concreto.

| Método | Descripción |
|---|---|
| `+escribir(registro: String): void` | Escribe un registro. |
| `+leerPendientes(): String [0..*]` | Lee los registros pendientes. |
| `+disponible(): Boolean` | Indica si el medio puede escribirse. |
| `+limpiar(): void` | Elimina los registros sincronizados. |

### ArchivoPlano

Medio de respaldo que escribe los eventos cifrados en un archivo plano sobre almacenamiento persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-ruta` | `String` | Ruta del archivo en el volumen persistente. | Ruta válida con permisos de escritura |

| Método | Descripción |
|---|---|
| `+escribir(registro: String): void` | Agrega una línea al archivo. |
| `+leerPendientes(): String [0..*]` | Lee las líneas del archivo. |
| `+disponible(): Boolean` | Indica si el archivo es escribible. |
| `+limpiar(): void` | Vacía el archivo. |

## Integraciones Externas

### ProveedorAutenticacion  `«interface»`

Interfaz que el dominio define para verificar la identidad de un usuario con un proveedor externo OAuth 2.0 (patrón Adapter).

| Método | Descripción |
|---|---|
| `+autorizar(codigo: String): IdentidadExterna` | Cambia el código de autorización por la identidad verificada. |

### IdentidadExterna

Datos verificados que entrega el proveedor de autenticación tras autorizar a un usuario. Objeto transitorio, no persistente.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-identificadorExterno` | `String` | Identificador estable (sub) en el proveedor. | Cadena no vacía |
| `-nombre` | `String` | Nombre verificado. | Cadena |
| `-correo` | `String` | Correo verificado o declarado. | Correo válido |
| `-correoVerificado` | `Boolean` | Indica si el proveedor verificó el correo. | true / false |

| Método | Descripción |
|---|---|
| `+puedePrellenarRegistro(): Boolean` | Indica si el correo está verificado, condición para bloquear nombre y correo en el registro. |

### ValidadorMedioPago  `«interface»`

Interfaz que el dominio define para verificar un medio de pago con un servicio externo (patrón Adapter).

| Método | Descripción |
|---|---|
| `+verificar(medio: MedioPago): Boolean` | Verifica externamente el medio de pago. |

### PasarelaPago  `«interface»`

Interfaz que el dominio define para ejecutar un cobro ante el procesador de pagos de las franquicias (patrón Adapter).

| Método | Descripción |
|---|---|
| `+cobrar(medio: MedioPago, monto: Decimal): String` | Ejecuta el cargo y devuelve la referencia; vacía si fue rechazado. |

### RegistradorDominio  `«interface»`

Interfaz que el dominio define para enviar solicitudes de dominio a un registrador externo (patrón Adapter).

| Método | Descripción |
|---|---|
| `+enviar(documento: String): Boolean` | Envía el documento al registrador externo; devuelve falso ante falla de red o tiempo de espera. |

### FuenteLegada  `«interface»`

Interfaz que el dominio define para leer los registros del sistema legado (patrón Adapter).

| Método | Descripción |
|---|---|
| `+leerRegistros(): String [0..*]` | Lee los registros crudos del sistema legado. |

### Notificador  `«interface»`

Interfaz que el dominio define para enviar notificaciones (suspensión de servicio, liquidación atascada) a un servicio externo de mensajería (patrón Adapter).

| Método | Descripción |
|---|---|
| `+notificar(destinatario: String, asunto: String, mensaje: String): Boolean` | Envía un mensaje al destinatario; devuelve falso si no se pudo entregar. |

## Repositorios

### Repositorio  `«interface» · plantilla <T : class>`

Interfaz plantilla (parámetro T : class) con las operaciones comunes de los repositorios. Cada repositorio concreto la especializa ligando T a su raíz de agregado.

| Método | Descripción |
|---|---|
| `+insertar(objeto: T): Integer` | Guarda un agregado nuevo y devuelve su id. |
| `+actualizar(objeto: T): Boolean` | Guarda los cambios de un agregado; devuelve falso si no existe. |
| `+buscarPorId(id: Integer): T` | Reconstruye el agregado por su id. |
| `+buscarPorFiltro(filtro: String): T [0..*]` | Lista los agregados que coinciden con el filtro. |

### RepositorioUsuario  `«interface»`

Interfaz del dominio para guardar y recuperar el agregado Usuario (clientes, empleados y distribuidores). La realiza su mapeador en la capa de persistencia; el servicio solo conoce esta interfaz.

| Método | Descripción |
|---|---|
| `+buscarPorIdentificadorExterno(identificador: String): Usuario [0..1]` | Busca al usuario por el identificador del proveedor. |
| `+buscarPorCorreo(correo: String): Usuario [0..1]` | Busca al usuario por correo (vinculación en el primer ingreso). |
| `+buscarDistribuidorPorCodigo(codigo: String): Distribuidor [0..1]` | Busca al distribuidor activo por su código. |
| `+buscarClientes(filtro: String): Cliente [0..*]` | Lista clientes por filtro. |
| `+buscarEmpleados(filtro: String): Empleado [0..*]` | Lista empleados por filtro. |
| `+buscarDistribuidores(filtro: String): Distribuidor [0..*]` | Lista distribuidores por filtro. |
| `+buscarDistribuidoresPorLiquidar(fecha: Date): Distribuidor [0..*]` | Lista los distribuidores con liquidación pendiente en la fecha. |
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |

### RepositorioSuscripcion  `«interface»`

Interfaz del dominio para guardar y recuperar el agregado Suscripcion (con sitio y pagos). La realiza su mapeador en la capa de persistencia; el servicio solo conoce esta interfaz.

| Método | Descripción |
|---|---|
| `+buscarPorCobrar(fecha: Date): Suscripcion [0..*]` | Lista las suscripciones con corte cumplido o reintento programado en la fecha. |
| `+buscarSitio(id: Integer): SitioWeb` | Recupera un sitio por su id. |
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |

### RepositorioComision  `«interface»`

Interfaz del dominio para guardar y recuperar el agregado Comision (con cheque). La realiza su mapeador en la capa de persistencia; el servicio solo conoce esta interfaz.

| Método | Descripción |
|---|---|
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |

### RepositorioSolicitudDominio  `«interface»`

Interfaz del dominio para guardar y recuperar el agregado SolicitudDominio. La realiza su mapeador en la capa de persistencia; el servicio solo conoce esta interfaz.

| Método | Descripción |
|---|---|
| `+buscarPorSolicitante(idCliente: Integer): SolicitudDominio [0..*]` | Lista las solicitudes de un cliente. |
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |

### RepositorioTicket  `«interface»`

Interfaz del dominio para guardar y recuperar el agregado Ticket (con movimientos). La realiza su mapeador en la capa de persistencia; el servicio solo conoce esta interfaz.

| Método | Descripción |
|---|---|
| `+buscarCreadosEl(fecha: Date): Ticket [0..*]` | Lista los tickets creados en una fecha. |
| `+buscarAbiertos(): Ticket [0..*]` | Lista los tickets no resueltos. |
| `+buscarPorReportante(idUsuario: Integer): Ticket [0..*]` | Lista los tickets de un usuario. |
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |

### RepositorioMigracion  `«interface»`

Interfaz del dominio para guardar y recuperar el agregado ProcesoMigracion (con su log). La realiza su mapeador en la capa de persistencia; el servicio solo conoce esta interfaz. Solo usa las operaciones heredadas.

### RepositorioCatalogo  `«interface»`

Interfaz del dominio de solo lectura para los catálogos: paquetes, planes, franquicias, roles y niveles de servicio. No usa la plantilla.

| Método | Descripción |
|---|---|
| `+listarPaquetes(): PaqueteHosting [0..*]` | Lista los paquetes. |
| `+buscarPaquete(id: Integer): PaqueteHosting` | Recupera un paquete. |
| `+listarPlanes(): PlanPago [0..*]` | Lista los planes. |
| `+buscarPlan(id: Integer): PlanPago` | Recupera un plan. |
| `+buscarFranquicia(nombre: String): Franquicia` | Recupera una franquicia por nombre. |
| `+buscarRol(id: Integer): Rol` | Recupera un rol con sus operaciones. |
| `+listarRoles(): Rol [0..*]` | Lista los roles. |
| `+buscarNivelInicial(): NivelServicio` | Devuelve el nivel de servicio 1. |
| `+buscarNivelSiguiente(actual: NivelServicio): NivelServicio [0..1]` | Devuelve el nivel siguiente o nulo si es el último. |

### UnidadDeTrabajo  `«interface»`

Interfaz del dominio para agrupar varias escrituras en una transacción de todo o nada. La usa la ejecución real de la migración.

| Método | Descripción |
|---|---|
| `+iniciar(): void` | Abre la transacción. |
| `+confirmar(): void` | Confirma la transacción. |
| `+revertir(): void` | Revierte la transacción. |
