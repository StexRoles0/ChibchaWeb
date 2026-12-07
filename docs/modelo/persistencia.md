# Capa de persistencia (DC-PER-01)

Generado desde los diagramas finales de EA (versión corregida tras la revisión RevHAD6). Es la fuente de verdad de nombres, tipos y firmas. Convenciones: «P» = persistente (tiene `id`); `-` privado, `+` público, `#` protegido; sin getters ni setters; las operaciones que pueden fallar por una regla de negocio devuelven `Boolean`. Cada mapeador concreto solo lista sus métodos propios; hereda los de `Mapeador<T>` y realiza su `RepositorioX`.

## Mapeadores

### Mapeador  `abstracta · plantilla <T : class>`

Clase plantilla abstracta (parámetro T : class) que concentra lo común de los mapeadores de datos (Data Mapper con Layer Supertype), incluido el respaldo de contingencia.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `#nombreTabla` | `String` | Tabla principal que mapea la subclase. | Nombre de tabla existente |
| `#gestor` | `GestorContingencia` | Gestor de contingencia que respalda las escrituras fallidas (rol gestor). | Referencia obligatoria |

| Método | Descripción |
|---|---|
| `+insertar(objeto: T): Integer` *(abstracto)* | Inserta el objeto y devuelve su id. |
| `+actualizar(objeto: T): Boolean` *(abstracto)* | Actualiza el objeto; devuelve falso si no existe. |
| `+buscarPorId(id: Integer): T` *(abstracto)* | Reconstruye el objeto por su id. |
| `+buscarPorFiltro(filtro: String): T [0..*]` *(abstracto)* | Devuelve los objetos que coinciden con el filtro. |
| `#existe(id: Integer): Boolean` | Indica si existe un registro con el id en nombreTabla. |
| `#respaldar(operacion: String, objeto: T): Boolean` | Pide al gestor que respalde la escritura fallida de un objeto; lo usan insertar y actualizar cuando la base de datos falla. |

### MapeadorUsuario

Mapeador del agregado Usuario (cliente con direcciones, medio de pago y cuenta; empleado; distribuidor). Liga T a Usuario y realiza RepositorioUsuario.

| Método | Descripción |
|---|---|
| `+buscarPorCorreo(correo: String): Usuario [0..1]` | Busca al usuario por correo (vinculación en el primer ingreso). |
| `+buscarClientes(filtro: String): Cliente [0..*]` | Lista clientes por filtro. |
| `+buscarEmpleados(filtro: String): Empleado [0..*]` | Lista empleados por filtro. |
| `+buscarPorIdentificadorExterno(identificador: String): Usuario [0..1]` | Busca al usuario por el identificador del proveedor. |
| `+buscarDistribuidores(filtro: String): Distribuidor [0..*]` | Lista distribuidores por filtro. |
| `+buscarDistribuidorPorCodigo(codigo: String): Distribuidor [0..1]` | Busca al distribuidor activo por su código. |
| `+buscarDistribuidoresPorLiquidar(fecha: Date): Distribuidor [0..*]` | Lista los distribuidores con liquidación pendiente en la fecha. |
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |

### MapeadorSuscripcion

Mapeador del agregado Suscripcion (con sitio web y pagos). Liga T a Suscripcion y realiza RepositorioSuscripcion.

| Método | Descripción |
|---|---|
| `+buscarPorCobrar(fecha: Date): Suscripcion [0..*]` | Lista las suscripciones con corte cumplido o reintento programado en la fecha. |
| `+buscarSitio(id: Integer): SitioWeb` | Recupera un sitio por su id. |
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |

### MapeadorComision

Mapeador del agregado Comision (con cheque). Liga T a Comision y realiza RepositorioComision.

| Método | Descripción |
|---|---|
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |

### MapeadorSolicitudDominio

Mapeador de SolicitudDominio. Liga T a SolicitudDominio y realiza RepositorioSolicitudDominio.

| Método | Descripción |
|---|---|
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |
| `+buscarPorSolicitante(idCliente: Integer): SolicitudDominio [0..*]` | Lista las solicitudes de un cliente. |

### MapeadorTicket

Mapeador del agregado Ticket (con sus movimientos). Liga T a Ticket y realiza RepositorioTicket.

| Método | Descripción |
|---|---|
| `+restaurar(contenido: String): Boolean` | Reinserta un agregado respaldado en contingencia. |
| `+buscarCreadosEl(fecha: Date): Ticket [0..*]` | Lista los tickets creados en una fecha. |
| `+buscarAbiertos(): Ticket [0..*]` | Lista los tickets no resueltos. |
| `+buscarPorReportante(idUsuario: Integer): Ticket [0..*]` | Lista los tickets de un usuario. |

### MapeadorMigracion

Mapeador del agregado ProcesoMigracion (con su log). Liga T a ProcesoMigracion y realiza RepositorioMigracion; no tiene métodos propios.

### MapeadorCatalogo

Mapeador de solo lectura de los catálogos. No hereda de la plantilla y realiza RepositorioCatalogo.

| Método | Descripción |
|---|---|
| `+listarPaquetes(): PaqueteHosting [0..*]` | Lista los paquetes. |
| `+buscarPaquete(id: Integer): PaqueteHosting` | Recupera un paquete. |
| `+listarPlanes(): PlanPago [0..*]` | Lista los planes. |
| `+buscarPlan(id: Integer): PlanPago` | Recupera un plan. |
| `+buscarFranquicia(nombre: String): Franquicia` | Recupera una franquicia por nombre. |
| `+buscarRol(id: Integer): Rol` | Recupera un rol con sus operaciones. |
| `+buscarNivelInicial(): NivelServicio` | Devuelve el nivel de servicio 1. |
| `+buscarNivelSiguiente(actual: NivelServicio): NivelServicio [0..1]` | Devuelve el nivel siguiente o nulo si es el último. |
| `+listarRoles(): Rol [0..*]` | Lista los roles. |

### UnidadDeTrabajoBD

Implementación de la unidad de trabajo sobre la transacción de la base de datos. Realiza UnidadDeTrabajo.

| Método | Descripción |
|---|---|
| `+iniciar(): void` | Abre la transacción en la base de datos. |
| `+confirmar(): void` | Confirma la transacción. |
| `+revertir(): void` | Revierte la transacción. |
