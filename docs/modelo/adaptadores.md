# Adaptadores (paquete del dominio)

Generado desde los diagramas finales de EA (versión corregida tras la revisión RevHAD6). Es la fuente de verdad de nombres, tipos y firmas. Convenciones: «P» = persistente (tiene `id`); `-` privado, `+` público, `#` protegido; sin getters ni setters; las operaciones que pueden fallar por una regla de negocio devuelven `Boolean`. Los adaptadores están dentro del dominio en el modelo, pero en el código viven en `chibchaweb.adaptadores` para aislar las bibliotecas externas (ver `docs/arquitectura.md`). El lado externo (adaptee) no se modela.

## Adaptadores

### AdaptadorOAuth

Adaptador que traduce la API del proveedor OAuth 2.0 a la interfaz ProveedorAutenticacion: intercambia el código por los tokens y valida el ID token.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-urlProveedor` | `String` | URL base del proveedor OAuth. | URL HTTPS |
| `-idAplicacion` | `String` | Identificador de la aplicación registrada en el proveedor. | Cadena no vacía |

| Método | Descripción |
|---|---|
| `+autorizar(codigo: String): IdentidadExterna` | Intercambia el código por los tokens, valida el ID token y construye la IdentidadExterna. |

### AdaptadorValidadorTarjeta

Adaptador del servicio externo de verificación de tarjetas a la interfaz ValidadorMedioPago.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-urlServicio` | `String` | URL del servicio de verificación. | URL HTTPS |

| Método | Descripción |
|---|---|
| `+verificar(medio: MedioPago): Boolean` | Traduce la tarjeta a la petición del servicio externo y devuelve su veredicto. |

### AdaptadorProcesadorPagos

Adaptador del procesador de pagos de las franquicias a la interfaz PasarelaPago.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-urlProcesador` | `String` | URL del procesador de pagos. | URL HTTPS |
| `-codigoComercio` | `String` | Código de comercio de ChibchaWEB. | Cadena no vacía |

| Método | Descripción |
|---|---|
| `+cobrar(medio: MedioPago, monto: Decimal): String` | Traduce el medio y el monto a la API del procesador y devuelve la referencia. |

### AdaptadorRegistradorDominio

Adaptador del registrador de dominios externo a la interfaz RegistradorDominio.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-urlRegistrador` | `String` | URL del servicio del registrador. | URL HTTPS |

| Método | Descripción |
|---|---|
| `+enviar(documento: String): Boolean` | Transmite el XML al registrador y traduce su respuesta a verdadero o falso. |

### AdaptadorSistemaLegado

Adaptador del sistema legado a la interfaz FuenteLegada.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-origenDatos` | `String` | Ubicación o conexión del sistema legado. | Cadena no vacía |

| Método | Descripción |
|---|---|
| `+leerRegistros(): String [0..*]` | Extrae los registros del legado como texto con su tipo. |

### AdaptadorCorreo

Adaptador del servicio de correo electrónico a la interfaz Notificador.

| Atributo | Tipo | Descripción | Rango |
|---|---|---|---|
| `-servidorCorreo` | `String` | Dirección del servidor de correo. | Texto no vacío |
| `-remitente` | `String` | Correo remitente de las notificaciones. | Correo válido |

| Método | Descripción |
|---|---|
| `+notificar(destinatario: String, asunto: String, mensaje: String): Boolean` | Envía el mensaje por correo electrónico. |
