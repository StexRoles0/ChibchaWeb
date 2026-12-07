# Huecos conocidos entre el modelo y la interfaz

Los cambios de la versión anterior de este archivo (repositorios, unidad de trabajo, `restaurar`, firmas de servicio) **ya están en el modelo corregido**. Lo que queda son puntos donde una pantalla o un flujo necesita algo que el modelo no tiene.

**Regla:** cuando llegues a uno de estos puntos, **no lo resuelvas por tu cuenta**. Detente, explica el caso y pregunta a Steven cuál opción tomar. Anota aquí la respuesta (columna *Decisión*) y, si cambia el modelo, recuerda que hay que pasarlo a EA.

| # | Dónde | Hueco | Opciones | Decisión |
|---|---|---|---|---|
| P-01 | M-09, M-10, M-20 | Las tablas *Solicitudes enviadas*, *Mis tickets* y *Pendientes de sincronizar* no tienen operación de servicio. Los repositorios sí tienen `buscarPorSolicitante` y `buscarPorReportante`, y el gestor `recuperarPendientes`. | (a) Agregar al modelo `ServicioDominios.consultarSolicitudes(idCliente): ResultadoConsulta`, `ServicioSoporte.consultarMisTickets(idUsuario): ResultadoConsulta` y `ServicioContingencia.consultarPendientes(): ResultadoConsulta`, y actualizar EA. (b) Quitar las tablas del prototipo. | (b) quitar las tablas (D-18) |
| P-02 | `ServicioConsultas` | `consultarListado(tipoEntidad)` no tiene filtro. | Filtrar en el frontend (D-17, ya adoptado). Solo reabrir si los listados son muy grandes. | adoptada (D-17) |
| P-03 | CU-DOM-01/02 | En el DA el orden es `validarSolicitud` → `generarYEnviarSolicitudXML` → `registrarSolicitudDominio`, pero `registrarSolicitudDominio(DatosSolicitudDominio)` no recibe el resultado del envío, así que no sabe si guardar `ENVIADA` o `PENDIENTE_REENVIO`. | (a) Cambiar en el código el orden: registrar primero (`REGISTRADA`) y luego `generarYEnviarSolicitudXML` actualiza el estado buscando la solicitud con `buscarPorSolicitante`. (b) Cambiar la firma en el modelo a `registrarSolicitudDominio(envio: ResultadoEnvio)` y actualizar EA. | (a) registrar y luego enviar (D-19) |
| P-04 | CU-SOP-01 | `Ticket` tiene `-sitioAfectado 0..1`, pero `DatosTicket` no trae sitio y M-10 ya no tiene ese campo. | Dejar `sitioAfectado` siempre nulo en el prototipo (el modelo lo permite). Confirmar con Steven. | siempre nulo, confirmado (D-20) |
| P-05 | CU-COM-01 | `generarCheque(LiquidacionComision)` es pública, pero solo la llama `calcularComision` dentro del mismo proceso. | Llamarla desde `ServicioComisionesImpl.calcular_comision` (`self.generar_cheque(...)`). No requiere cambio. | adoptada |
| P-06 | Notificaciones | `Notificador.notificar(destinatario, asunto, mensaje)` la usan la suspensión (FAC-01) y la liquidación atascada (COM-01). El correo del administrador no está en el modelo. | Tomarlo de `settings.CORREO_ADMINISTRADOR`. | adoptada |
