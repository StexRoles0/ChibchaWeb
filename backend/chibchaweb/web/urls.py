"""Rutas de la API v1 (docs/api.md)."""

from django.urls import path

from chibchaweb.web import vistas as v

urlpatterns = [
    # Acceso
    path("auth/oauth/inicio", v.VistaInicioOAuth.as_view()),
    path("auth/oauth/callback", v.VistaCallbackOAuth.as_view()),
    path("auth/sesion", v.VistaSesion.as_view()),
    path("auth/logout", v.VistaLogout.as_view()),
    path("auth/registro/validacion", v.VistaValidacionRegistro.as_view()),
    path("auth/registro/validacion-pago", v.VistaValidacionPagoRegistro.as_view()),
    path("auth/registro/codigo-distribuidor", v.VistaCodigoDistribuidor.as_view()),
    path("auth/registro", v.VistaRegistro.as_view()),
    path("catalogo/paquetes", v.VistaPaquetes.as_view()),
    path("catalogo/planes", v.VistaPlanes.as_view()),
    path("catalogo/roles", v.VistaRoles.as_view()),
    # Clientes
    path("clientes/me", v.VistaPerfil.as_view()),
    path("clientes/me/validacion-perfil", v.VistaValidacionPerfil.as_view()),
    path("clientes/me/validacion-pago", v.VistaValidacionPago.as_view()),
    path("clientes/me/verificacion-correo", v.VistaVerificacionCorreo.as_view()),
    # Empleados y distribuidores
    path("empleados/validacion", v.VistaValidacionEmpleado.as_view()),
    path("empleados", v.VistaEmpleados.as_view()),
    path("empleados/<int:id>", v.VistaEmpleado.as_view()),
    path("distribuidores/validacion", v.VistaValidacionDistribuidor.as_view()),
    path("distribuidores", v.VistaDistribuidores.as_view()),
    path("distribuidores/<int:id>", v.VistaDistribuidor.as_view()),
    # Consultas
    path("consultas/<str:tipo>", v.VistaConsultaListado.as_view()),
    path("consultas/<str:tipo>/<int:id>", v.VistaConsultaDetalle.as_view()),
    # Dominios
    path("dominios/solicitudes/validacion", v.VistaValidacionSolicitud.as_view()),
    path("dominios/solicitudes/envio", v.VistaEnvioSolicitud.as_view()),
    path("dominios/solicitudes", v.VistaSolicitudes.as_view()),
    # Soporte
    path("tickets/validacion", v.VistaValidacionTicket.as_view()),
    path("tickets", v.VistaTickets.as_view()),
    path("tickets/diarios", v.VistaTicketsDiarios.as_view()),
    path("tickets/<int:id>/resolver", v.VistaResolver.as_view()),
    path("tickets/<int:id>/escalar", v.VistaEscalar.as_view()),
    # Migración
    path("migraciones/simulacion", v.VistaSimulacion.as_view()),
    path("migraciones/<int:id>/log", v.VistaLogSimulacion.as_view()),
    path("migraciones/<int:id>/ejecucion", v.VistaEjecucion.as_view()),
    path("migraciones/<int:id>/reporte", v.VistaReporte.as_view()),
    path("migraciones/<int:id>/cancelacion", v.VistaCancelacion.as_view()),
    # Contingencia
    path("contingencia/algoritmo", v.VistaAlgoritmo.as_view()),
    path("contingencia/sincronizacion", v.VistaSincronizacion.as_view()),
]
