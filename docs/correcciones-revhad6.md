# Qué cambió respecto a la versión anterior del contexto

Resumen de las correcciones del docente (RevHAD6) y de la especificación funcional corregida. El detalle está en `modelo/`, `reglas-negocio.md` y `decisiones.md`.

## Arquitectura
- Los repositorios, `UnidadDeTrabajo` y `restaurar` **ya están en el modelo** (antes eran pendientes P-01 a P-05).
- La capa de servicio del modelo son **solo interfaces** `ServicioX` (11) y **21 DTO** con nombres nuevos (`DatosRegistro`, `ResultadoOperacion`, `ResultadoConsulta`, …). Desaparecen `ResumenDTO`, `DetalleDTO`, `DatosClienteDTO`, `ResultadoAccesoDTO`, `EmpleadoDTO`, `DistribuidorDTO`, `ResultadoMigracionDTO` y los enums `TipoEntidad` y `CategoriaPerfil`.
- Operaciones de servicio nuevas o renombradas: `consultarBasico` → `consultarListado`; `modificarPerfil` → `consultarPerfil` + `validarDatosPerfil` + `validarDatosPago` + `guardarCambios`; `verificarCorreo` (CLI-02); `validarX` antes de crear o modificar; `enrutarPorNivelServicio` → `marcarResuelto` / `escalarTicket`; `migrarRegistrosLegados` / `confirmarMigracion` → `simularMigracion`, `generarLogSimulacion`, `ejecutarMigracion`, `generarReporteFinal`; `calcularComision(fecha)` diario que llama `generarCheque(LiquidacionComision)`.
- Retiradas: `consultarSitios`, `consultarSolicitudes`, `consultarMisTickets`, `consultarRespaldoPendiente`, `consultarComisionesSinCheque` (ver P-01).
- Las reglas de negocio incumplidas ya **no** son excepciones ni HTTP 4xx: el dominio devuelve `False` y el servicio responde `exito=false`.

## Dominio
- `Suscripcion`: `estado` (ACTIVA, EN_MORA, SUSPENDIDA, CANCELADA), `intentosFallidos`, `fechaProximoIntento`, `requiereCobro`, `cancelar`. Cobro con tres reintentos cada tres días y suspensión al cuarto fallo.
- `Distribuidor`: `categoria` (estrategia asociada), `intentosLiquidacion`, `fechaProximaLiquidacion`, `recalcularCategoria`, `porcentajeComision`, `requiereLiquidacion`, `liquidar`, `registrarIntentoFallido`, `reiniciarIntentos`. Liquidación diaria con periodo mensual.
- `SolicitudDominio`: `dominioCompleto`, `esValida`, `requiereEnvio`, `generarDocumento`, `enviar`; estado `PENDIENTE_REENVIO` reemplaza `FALLIDA`. `SitioWeb` sin dominio propio.
- `Ticket`: `registrarMovimiento`, `historial`; `escalar` y `resolver` devuelven `Boolean`.
- `CreadorRegistroLegado` concreto con un solo `crearRegistro(tipo, datos)`; se eliminaron los tres creadores concretos.
- `GestorContingencia`: solo el algoritmo activo; `cambiarAlgoritmo` vuelve a cifrar los pendientes.
- Nuevo `Notificador` + `AdaptadorCorreo` (sexto Adapter).
- Se quitaron `Empleado.cambiarRol`, `Distribuidor.determinarCategoria`, `Suscripcion.activa`/`estaVencida`.

## Persistencia
- La contingencia pasó a `Mapeador` (`#gestor`, `#respaldar`): respaldan **todos** los mapeadores que escriben, tickets incluidos. La migración revierte.
- `UnidadDeTrabajoDjango` se llama `UnidadDeTrabajoBD`.
- `schema.sql`: columnas nuevas en `distribuidor` y `suscripcion`, sin `sitio_web.dominio_propio`, `solicitud_dominio.estado` con `PENDIENTE_REENVIO`, 10 índices. `seed_dev.sql` actualizado.

## Funcional e interfaz
- Bloqueo de acceso tras tres intentos (en la sesión).
- CLI-02 verifica el correo antes de eliminar.
- Los CON los usa el **Administrador** (M-16 Consultas, con selector de tipo). Gestión ya no tiene "Clientes" en su menú.
- El código de distribuidor inválido no detiene el registro.
- Tareas: `cargar_pagos` y `liquidar_comisiones`, ambas diarias (se quitaron `calcular_comisiones` y `generar_cheques`).
