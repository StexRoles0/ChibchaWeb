"""Serializadores: solo validan la forma (tipos, presencia) y crean los DTO. Las reglas son del servicio y el dominio.

Los campos van en ``snake_case``: el parser ``camel-case`` ya convirtió el JSON de entrada.
"""

from __future__ import annotations

from rest_framework import serializers

from chibchaweb.servicio.dto import (
    CambiosPerfil,
    DatosCuenta,
    DatosDistribuidor,
    DatosEmpleado,
    DatosPago,
    DatosPerfil,
    DatosRegistro,
    DatosSolicitudDominio,
    DatosTicket,
)


def _texto(**opciones) -> serializers.CharField:
    return serializers.CharField(allow_blank=True, max_length=300, **opciones)


class CallbackSerializer(serializers.Serializer):
    codigo = serializers.CharField(max_length=2000)
    estado = serializers.CharField(max_length=500)


class InicioOAuthSerializer(serializers.Serializer):
    correo = serializers.CharField(required=False, allow_blank=False, max_length=254)


class InicioSimuladoSerializer(InicioOAuthSerializer):
    """Con ``SIMULAR_EXTERNOS`` el ``correo`` es obligatorio: arma el código ``dev:<correo>``."""

    correo = serializers.CharField(max_length=254)


class DatosPerfilSerializer(serializers.Serializer):
    nombre = _texto()
    correo = _texto()
    telefono = _texto()
    linea_residencia = _texto()
    ciudad_residencia = _texto()
    codigo_postal_residencia = _texto()
    sitio = _texto()
    plataforma = _texto()

    def crear_dto(self) -> DatosPerfil:
        return DatosPerfil(**self.validated_data)


class DatosPagoSerializer(serializers.Serializer):
    linea_facturacion = _texto()
    ciudad_facturacion = _texto()
    codigo_postal_facturacion = _texto()
    numero_tarjeta = _texto()
    vencimiento = serializers.DateField(allow_null=True)
    codigo_seguridad = _texto()
    franquicia = _texto()

    def crear_dto(self) -> DatosPago:
        return DatosPago(**self.validated_data)


class DatosRegistroSerializer(serializers.Serializer):
    """``DatosRegistro`` sin ``cuenta`` (sale de la sesión). El contexto ``exigir`` dice qué partes son obligatorias en
    cada paso: M-02 manda solo ``perfil`` (D-23)."""

    perfil = DatosPerfilSerializer(required=False)
    id_paquete = serializers.IntegerField(required=False)
    id_plan = serializers.IntegerField(required=False)
    pago = DatosPagoSerializer(required=False)
    codigo_distribuidor = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=50)

    def validate(self, datos):
        for campo in self.context.get("exigir", ()):
            if campo not in datos:
                raise serializers.ValidationError({campo: "Este campo es obligatorio."})
        return datos

    def crear_dto(self, cuenta: DatosCuenta) -> DatosRegistro:
        d = self.validated_data
        perfil, pago = d.get("perfil"), d.get("pago")
        return DatosRegistro(
            cuenta=cuenta,
            perfil=DatosPerfil(**perfil) if perfil is not None else None,
            id_paquete=d.get("id_paquete"),
            id_plan=d.get("id_plan"),
            pago=DatosPago(**pago) if pago is not None else None,
            codigo_distribuidor=d.get("codigo_distribuidor") or None,
        )


class CodigoDistribuidorSerializer(serializers.Serializer):
    codigo_distribuidor = serializers.CharField(allow_blank=True, max_length=50)


class CambiosPerfilSerializer(serializers.Serializer):
    datos_personales = DatosPerfilSerializer(required=False)
    id_paquete = serializers.IntegerField(required=False)
    id_plan = serializers.IntegerField(required=False)
    datos_pago = DatosPagoSerializer(required=False)

    def crear_dto(self) -> CambiosPerfil:
        d = self.validated_data
        personales, pago = d.get("datos_personales"), d.get("datos_pago")
        return CambiosPerfil(
            datos_personales=DatosPerfil(**personales) if personales is not None else None,
            id_paquete=d.get("id_paquete"),
            id_plan=d.get("id_plan"),
            datos_pago=DatosPago(**pago) if pago is not None else None,
        )


class CorreoSerializer(serializers.Serializer):
    correo_ingresado = serializers.CharField(allow_blank=True, max_length=300)


class DistribuidorSerializer(serializers.Serializer):
    nombre = _texto()
    documento = _texto()
    correo = _texto()
    telefono = _texto()

    def crear_dto(self) -> DatosDistribuidor:
        return DatosDistribuidor(**self.validated_data)


class EmpleadoSerializer(DistribuidorSerializer):
    id_cargo = serializers.IntegerField()

    def crear_dto(self) -> DatosEmpleado:  # type: ignore[override]
        return DatosEmpleado(**self.validated_data)


class SolicitudDominioSerializer(serializers.Serializer):
    """``{ nombre, extension }``: el ``idCliente`` sale de la sesión."""

    nombre = _texto()
    extension = _texto()

    def crear_dto(self, id_cliente: int) -> DatosSolicitudDominio:
        return DatosSolicitudDominio(id_cliente, **self.validated_data)


class TicketSerializer(serializers.Serializer):
    """``{ categoria, descripcion }``: el ``idUsuario`` sale de la sesión."""

    categoria = serializers.CharField(allow_blank=True, max_length=40)
    descripcion = serializers.CharField(allow_blank=True, max_length=4100)

    def crear_dto(self, id_usuario: int) -> DatosTicket:
        return DatosTicket(id_usuario, **self.validated_data)


class ObservacionSerializer(serializers.Serializer):
    observacion = serializers.CharField(required=False, allow_blank=True, default="", max_length=4100)


class FechaSerializer(serializers.Serializer):
    """``?fecha=AAAA-MM-DD`` de la bandeja diaria; sin fecha, hoy."""

    fecha = serializers.DateField(required=False)


class AlgoritmoSerializer(serializers.Serializer):
    """``{ nombre }``: el servicio decide si el algoritmo existe."""

    nombre = serializers.CharField(max_length=40)
