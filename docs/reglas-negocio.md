# Reglas de negocio

Todas se implementan **en el dominio**, con pruebas unitarias. El código RN-xx se cita en pruebas y commits. Fuente: especificación funcional corregida (sección 3, *Decisiones de interpretación*) y modelo estructural corregido.

## Convenciones del modelo que afectan el código

- **C-01** Las operaciones del dominio que pueden fallar por una regla devuelven `Boolean` (`False` = la regla lo impidió, sin cambiar el estado). Las `void` no fallan por reglas. Ejemplos: `Usuario.inactivar()` devuelve `False` si ya estaba inactivo; `Ticket.escalar(...)` devuelve `False` si está resuelto o en el último nivel.
- **C-02** No hay getters ni setters en el modelo. En Python se usan `@property` de solo lectura cuando haga falta leer. Los cambios de estado pasan por métodos del modelo.
- **C-03** Las colecciones (`referidos`, `pagos`, `movimientos`, `registros`, …) se manipulan solo con sus métodos (`agregarReferido`, `agregarPago`, `registrarMovimiento`, `agregarRegistro`).
- **C-04** El servicio convierte un `False` del dominio en un DTO de resultado con `exito=False` y un `mensaje` claro.

## Catálogos (`docs/schema.sql`)

| Paquete | Tarifa mensual (USD) |
|---|---|
| Chibcha-Plata | 5.00 |
| Chibcha-Oro | 10.00 |
| Chibcha-Platino | 20.00 |

| Plan | Meses | Descuento |
|---|---|---|
| Mensual | 1 | 0 % |
| Trimestral | 3 | 5 % |
| Semestral | 6 | 10 % |
| Anual | 12 | 15 % |

Franquicias: **VISA, MASTERCARD, DINERS** (patrón en `franquicia.patron_numero`). Niveles de servicio: **Soporte (1) → Gestión (2) → Desarrollo (3, último)**. Roles: **Gestión, Soporte, Administrador**. Extensiones de dominio: **.com, .co, .net, .org**.

## Acceso

- **RN-01** El usuario se identifica por el identificador estable del proveedor (`sub`), nunca solo por el correo.
- **RN-02** Primer ingreso de empleados y clientes migrados: si no hay nadie con ese `sub` y la identidad trae `correoVerificado = true`, se busca por correo (`buscarPorCorreo`) y se llama `vincularCuenta(identidad)`. Si el correo no está verificado, se trata como no registrado.
- **RN-03** `Usuario.vincularCuenta(identidad)` devuelve `False` si el usuario no es autenticable (`Distribuidor.esAutenticable() = false`) o ya tiene cuenta.
- **RN-04** Tras **tres** intentos fallidos de autorización en la misma sesión, el acceso queda bloqueado (15 min). Se controla en la sesión (arquitectura §8).
- **RN-05** Un usuario inactivo no puede iniciar sesión.
- **RN-06** `IdentidadExterna.puedePrellenarRegistro()` es verdadero si trae nombre y correo verificado; entonces M-02 llega con esos datos y el correo no se edita.

## Registro y perfil

- **RN-07** El correo es único y el cliente no puede cambiar el correo verificado.
- **RN-08** `Cliente.validarDatosFacturacion(validador)` valida las dos direcciones (línea, ciudad y código postal no vacíos; código postal alfanumérico de 4 a 10) y luego `medioPago.validar(validador)`. Se ejecuta en el registro y cuando se modifican dirección o tarjeta.
- **RN-09** `TarjetaCredito.validar(validador)`: (a) número con el patrón de la franquicia, (b) `estaVigente()` (vencimiento ≥ primer día del mes actual), (c) `codigoSeguridad` de 3 dígitos, (d) `validador.verificar(this)`. Devuelve `False` si algo falla; el servicio indica qué campo en `ResultadoValidacion.errores`.
- **RN-10** El `codigoSeguridad` nunca se guarda ni se respalda. El número se guarda cifrado, con los últimos 4 dígitos. `descripcion()` devuelve `VISA •••• 4242`.
- **RN-11** El código de distribuidor es opcional. `verificarCodigoDistribuidor` busca un distribuidor **activo** con ese código; si no existe, el registro sigue **sin asociación** (no es error) y se informa al cliente. Si existe: `Cliente.asociarDistribuidor(d)` y `d.agregarReferido(cliente)`.
- **RN-12** El sitio se crea con `subdominio = <sitio>.chibchaweb.co` (único) y plataforma `WINDOWS` o `UNIX`. Es el dominio por defecto del cliente.
- **RN-13** El código del distribuidor lo genera el sistema: `DIS-` + 6 caracteres alfanuméricos en mayúscula, único. La categoría no se captura: empieza `BASICA` y la primera liquidación es un mes después del alta.
- **RN-14** Modificar perfil cambia **una** de tres cosas por operación (`CambiosPerfil` lleva solo una parte): datos personales y del sitio; paquete y plan (`cambiarPaquete` / `cambiarPlan`, aplican desde el próximo corte); dirección de facturación y tarjeta (vuelve a RN-08).
- **RN-15** Eliminar perfil exige que el correo ingresado coincida con el registrado (`verificarCorreo`). Luego `inactivar()` y `Cliente.cancelarSuscripcion(s)` para cada suscripción. La baja es lógica.

## Facturación (CU-FAC-01, diario)

- **RN-16** `monto del periodo = tarifaMensual × meses × (1 − descuento)` con `Decimal` y `ROUND_HALF_UP` a 2 decimales. Lo calcula `PaqueteHosting.calcularMonto(plan)` y lo usa `Suscripcion.montoDelPeriodo()`. Ejemplo: Oro + Semestral = **54.00**.
- **RN-17** `Suscripcion.requiereCobro(fecha)` es verdadero si el estado es `ACTIVA` y `fechaCorte ≤ fecha`, o si el estado es `EN_MORA` y `fechaProximoIntento ≤ fecha`. `RepositorioSuscripcion.buscarPorCobrar(fecha)` trae las candidatas.
- **RN-18** `Suscripcion.cobrar(pasarela)` crea un `Pago` y lo agrega:
  - **Éxito:** `EXITOSO` con `referenciaFranquicia`; `intentosFallidos = 0`, `fechaProximoIntento = null`, estado `ACTIVA`, `avanzarCorte()` suma `plan.meses`.
  - **Fallo 1 a 3:** `FALLIDO` sin referencia; `intentosFallidos += 1`, estado `EN_MORA`, `fechaProximoIntento = fecha + 3 días`.
  - **Cuarto fallo:** `suspender()` → `SUSPENDIDA`, y el servicio notifica al cliente con `Notificador.notificar`.
  - Un fallo no detiene el lote. `cargarPago(fecha)` devuelve cuántas suscripciones procesó.
- **RN-19** Al registrarse: `fechaInicio = fechaCorte = hoy`, estado `ACTIVA`. El primer cobro lo hace la tarea del día.
- **RN-20** Estados de `Suscripcion`: `ACTIVA ⇄ EN_MORA → SUSPENDIDA`; `cancelar()` lleva a `CANCELADA` desde cualquiera excepto `CANCELADA` (devuelve `False` en ese caso).

## Dominios

- **RN-21** `SolicitudDominio.esValida()`: nombre de 1 a 63 caracteres, letras, dígitos y guiones, sin guion al inicio ni al final, extensión admitida. Se guarda en minúsculas. `dominioCompleto()` = nombre + extensión.
- **RN-22** El XML se arma con el Builder: `generarDocumento(constructor)` es el director (`iniciarDocumento → agregarSolicitante → agregarDominio → agregarFecha → obtenerResultado`).
- **RN-23** `enviar(registrador, documento)`: si el registrador responde `True`, estado `ENVIADA` con `fechaEnvio`; si falla por red, `PENDIENTE_REENVIO` y devuelve `False`. `requiereEnvio()` es verdadero en `REGISTRADA` y `PENDIENTE_REENVIO`. **No se modela la respuesta del registrador** ni la aprobación.

## Comisiones (CU-COM-01/02, diario)

- **RN-24** Categoría según clientes referidos: **Básica** hasta 100 (10 %), **Premium** desde 101 (15 %). `Distribuidor.recalcularCategoria(opciones)` recorre las estrategias con `aplicaA(cantidadReferidos())` y fija la que aplique (Strategy). `porcentajeComision()` delega en la categoría vigente.
- **RN-25** Periodo mensual. `requiereLiquidacion(fecha)` es verdadero si `fechaProximaLiquidacion ≤ fecha`. `buscarDistribuidoresPorLiquidar(fecha)` trae los pendientes, incluidos los de días anteriores.
- **RN-26** `Distribuidor.liquidar(fechaCorte)`: recalcula la categoría, toma los pagos `EXITOSO` no comisionados de sus referidos dentro del periodo, crea la `Comision` (guarda `clientesReferidos`, `nombreCategoria` y `porcentaje` aplicados), `agregarPagoBase` y `marcarComisionado` en cada pago. Si no hay pagos devuelve `null` y solo avanza `fechaProximaLiquidacion` un mes. `calcularMonto() = Σ pagosBase × porcentaje`.
- **RN-27** Si la liquidación falla, `registrarIntentoFallido()` suma uno y se reintenta al día siguiente; al llegar a 3 el servicio notifica al administrador. Si sale bien, `reiniciarIntentos()` y la próxima liquidación queda un mes después.
- **RN-28** `generarCheque(liquidacion)`: número `CHQ-<año>-<id con 6 dígitos>`; `beneficiario` copia el nombre del distribuidor; `montoEnLetras()` en español ("CINCUENTA Y CUATRO DÓLARES CON 00/100"). `asociarCheque` devuelve `False` si la comisión ya tiene cheque. Si la BD falla, el cheque se respalda (ya es irreversible).

## Soporte

- **RN-29** Cualquier usuario autenticado registra tickets. Empiezan `ABIERTO` en el nivel 1 (`buscarNivelInicial`).
- **RN-30** Solo Soporte (`ATENDER_TICKETS`) atiende. `escalar(siguiente, responsable, observacion)` devuelve `False` si está `RESUELTO` o no hay nivel siguiente; si no, pasa a `ESCALADO` en el siguiente nivel. `resolver(responsable, observacion)` devuelve `False` si ya está resuelto. Cada cambio crea un `MovimientoTicket` (responsable, observación obligatoria, estado y nivel resultantes) con `registrarMovimiento`.
- **RN-31** La bandeja diaria (`consultarTicketsDiario(fecha)`) une los creados ese día y los que siguen abiertos (`ABIERTO` o `ESCALADO`), sin repetir, del más reciente al más antiguo.

## Migración

- **RN-32** Estados: `CREADA → SIMULADA → APROBADA → EJECUTADA | REVERTIDA`; `CANCELADA` desde `CREADA` o `SIMULADA`. Las transiciones inválidas devuelven `False` (`aprobar`, `cancelar`, `marcarEjecutado`, `marcarRevertido`).
- **RN-33** `simular(fuente)` lee la fuente; para cada fila llama `creador.crearRegistro(tipo, datos)` (Factory Method parametrizado: `CLIENTE`, `HOSTING`, `PAGO`), valida y escribe una `EntradaLog` `INFO` si es válido o `ERROR` con `describirErrores()`. No escribe datos de negocio.
- **RN-34** Ejecución real: `aprobar()`, luego `prepararEjecucion(fuente)` vuelve a leer la fuente (el administrador pudo corregir registros). Escribe solo `registrosValidos()` en una transacción, en orden clientes → suscripciones → pagos. Si algo falla, revierte y `marcarRevertido()`; si no, `marcarEjecutado()`. `generarReporteFinal` resume lo migrado.
- **RN-35** Los clientes migrados no tienen cuenta; la vinculan en su primer ingreso (RN-02). Su tarjeta pasa formato y vigencia, pero no el validador externo.

## Contingencia

- **RN-36** Algoritmos: **AES** (AES-256-GCM), **ChaCha20** (ChaCha20-Poly1305), **Camellia** (Camellia-256-CBC + HMAC-SHA256), **Twofish** (Twofish-256-CTR + HMAC-SHA256). El gestor guarda solo el activo; `cambiarAlgoritmo(nuevo)` vuelve a cifrar los pendientes con el nuevo y devuelve `False` si no pudo. El sistema escoge el algoritmo **en memoria y al azar después de cada evento respaldado**; al arrancar, si el archivo tiene pendientes, adopta el algoritmo con que están cifrados (D-26).
- **RN-38** La sincronización es **automática**: cada minuto, si hay pendientes, se llama `sincronizarRespaldo()`; con la BD caída se reintenta en el siguiente ciclo (D-26).
- **RN-37** La sincronización reinserta los eventos en orden. Si uno falla, se detiene, informa cuántos alcanzó y **no** limpia el medio.
