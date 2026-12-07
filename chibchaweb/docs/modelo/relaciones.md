# Relaciones y patrones del modelo

Las asociaciones navegables ya aparecen como atributos (`-rol: Tipo [mult]`) en `dominio.md`. Aquí van las herencias, realizaciones, dependencias y la lectura de los patrones.

## Herencias (generalización)

| Padre | Hijos | Nota |
|---|---|---|
| `Usuario` (abstracta, «P») | `Cliente`, `Empleado`, `Distribuidor` | `esAutenticable()` abstracto. `Distribuidor` devuelve `false` y nunca tiene `CuentaAcceso`. Tablas: Class Table Inheritance. |
| `MedioPago` (abstracta, «P») | `TarjetaCredito` | Abstracción para medios futuros; no se cuenta como patrón. |
| `RegistroLegado` (abstracta) | `ClienteLegado`, `HostingLegado`, `PagoLegado` | Productos del Factory Method. |
| `Mapeador<T>` (abstracta, plantilla) | `MapeadorUsuario`, `MapeadorSuscripcion`, `MapeadorComision`, `MapeadorSolicitudDominio`, `MapeadorTicket`, `MapeadorMigracion` | Cada uno liga T a su raíz con «bind». `MapeadorCatalogo` **no** hereda. |

## Realizaciones (interfaces)

| Interfaz (dominio) | La realiza |
|---|---|
| `CategoriaDistribuidor` | `CategoriaBasica`, `CategoriaPremium` |
| `ConstructorSolicitud` | `ConstructorXML` |
| `AlgoritmoCifrado` | `CifradoAES`, `CifradoChaCha20`, `CifradoCamellia`, `CifradoTwofish` |
| `MedioRespaldo` | `ArchivoPlano` |
| `ProveedorAutenticacion` | `AdaptadorOAuth` |
| `ValidadorMedioPago` | `AdaptadorValidadorTarjeta` |
| `PasarelaPago` | `AdaptadorProcesadorPagos` |
| `RegistradorDominio` | `AdaptadorRegistradorDominio` |
| `FuenteLegada` | `AdaptadorSistemaLegado` |
| `Notificador` | `AdaptadorCorreo` |
| `Repositorio<T>` (plantilla) | se especializa con «bind» en `RepositorioUsuario` (T→Usuario), `RepositorioSuscripcion`, `RepositorioComision`, `RepositorioSolicitudDominio`, `RepositorioTicket`, `RepositorioMigracion` (sin métodos propios) |
| `RepositorioX` | `MapeadorX` (capa de persistencia) |
| `RepositorioCatalogo` (no usa la plantilla) | `MapeadorCatalogo` |
| `UnidadDeTrabajo` | `UnidadDeTrabajoBD` |

## Asociaciones clave (resumen)

- `Usuario -cuenta 0..1` ↔ `CuentaAcceso -titular 1`.
- `Cliente`: `-residencia 1`, `-facturacion 1` (Direccion), `-medioPago 1`, `-distribuidor 0..1` ↔ `Distribuidor -referidos 0..*`, `-suscripciones 1..*` ↔ `Suscripcion -titular 1`.
- `Empleado -rol 1` → `Rol`. `TarjetaCredito -franquicia 1` → `Franquicia`.
- `Distribuidor -comisiones 0..*` ↔ `Comision -beneficiario 1`; `Distribuidor -categoria 1` → `CategoriaDistribuidor` (estrategia vigente).
- `Suscripcion`: `-sitio 1` (SitioWeb), `-paquete 1`, `-plan 1`, `-pagos 0..*` ↔ `Pago -suscripcion 1`.
- `Comision -pagosBase 1..*` → `Pago`; `Comision -cheque 0..1` (composición).
- `SolicitudDominio -solicitante 1` → `Cliente`.
- `Ticket`: `-reportante 1` (Usuario), `-sitioAfectado 0..1` (SitioWeb), `-nivelActual 1` (NivelServicio), `-movimientos 0..*` (composición). `MovimientoTicket`: `-responsable 1` (Empleado), `-nivelResultante 1`.
- `ProcesoMigracion`: `-ejecutor 1` (Empleado), `-registros 0..*`, `-log 0..*` (EntradaLog, composición), `-creador 1` (CreadorRegistroLegado). `CreadorRegistroLegado` ┈«Instantiate»┈> los tres subtipos.
- `GestorContingencia`: `-algoritmo 1` (solo la estrategia activa), `-medio 1`. No se asocia con el resto del dominio.
- `Mapeador #gestor 1` → `GestorContingencia` (única asociación de persistencia a contingencia).

## Dependencias «use» del dominio

Las operaciones que reciben una interfaz como parámetro dependen de ella: `Cliente.validarDatosFacturacion` y `TarjetaCredito.validar` → `ValidadorMedioPago`; `Suscripcion.cobrar` → `PasarelaPago`; `SolicitudDominio.generarDocumento` → `ConstructorSolicitud`; `SolicitudDominio.enviar` → `RegistradorDominio`; `ProcesoMigracion.simular`/`prepararEjecucion` → `FuenteLegada`; `Usuario.vincularCuenta` → `IdentidadExterna`.

Capa de servicio: «use» de paquete Servicio → Dominio. Dentro del paquete, cada interfaz usa sus DTO (35 dependencias «use») y hay 7 asociaciones entre DTO (`DatosRegistro` → `DatosCuenta`, `DatosPerfil`, `DatosPago`; `CambiosPerfil` → `DatosPerfil`, `DatosPago`; `ResultadoConsultaUsuario` → `DatosCuenta`; `ResultadoEnvio` → `DatosSolicitudDominio`).

## Patrones

**De diseño (los cuatro que se evalúan, RT03):**

| Patrón | Participantes | Cómo se implementa |
|---|---|---|
| Strategy (cifrado) | `GestorContingencia` (contexto), `AlgoritmoCifrado` + 4 | El gestor tiene solo el algoritmo activo. `cambiarAlgoritmo(nuevo)` vuelve a cifrar los pendientes. |
| Strategy (categoría) | `Distribuidor` (contexto), `CategoriaDistribuidor` + 2 | `recalcularCategoria(opciones)` elige con `aplicaA`; `porcentajeComision()` delega. |
| Adapter | 6 interfaces de Integraciones Externas + 6 adaptadores | El adaptee (API externa) no se modela. |
| Builder | `SolicitudDominio` (director), `ConstructorSolicitud`, `ConstructorXML` | `generarDocumento(constructor)` llama los pasos en orden. |
| Factory Method parametrizado | `CreadorRegistroLegado.crearRegistro(tipo, datos)`, `RegistroLegado` + 3 | Un único método fábrica; no hay creadores concretos. |

**De arquitectura empresarial (no se cuentan como de diseño):** Service Layer + DTO; Data Mapper + Layer Supertype (`Mapeador<T>`) + Repository; Unit of Work; Identity Field; Foreign Key Mapping; Dependent Mapping (`Rol.operaciones`); Class Table Inheritance.

**Retirados del modelo:** Strategy de medio de pago y Strategy de medio de respaldo (una sola implementación); los tres creadores concretos del Factory Method; los enums `TipoEntidad` y `CategoriaPerfil` (el tipo de entidad es `String`).
