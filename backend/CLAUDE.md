# Backend — Django 5 + DRF + PostgreSQL 16

Lee primero `../CLAUDE.md` y `../docs/arquitectura.md`. Lo que sigue complementa esos documentos, no los reemplaza.

## Estructura

```
backend/
├── config/
│   ├── settings.py          # lee .env (django-environ); REST_FRAMEWORK con camel-case
│   ├── urls.py              # /api/v1/ → chibchaweb.web.urls
│   └── contenedor.py        # composition root: ÚNICO lugar que importa todas las capas
├── chibchaweb/
│   ├── dominio/             # puro: sin django ni rest_framework
│   │   ├── errores.py       # ErrorDominio, NoEncontradoError, ContingenciaActivaError (D-12)
│   │   ├── cuentas.py       # Usuario, Cliente, Empleado, Distribuidor, CuentaAcceso, Rol, Direccion,
│   │   │                    # MedioPago, TarjetaCredito, Franquicia
│   │   ├── hospedaje.py     # PaqueteHosting, PlanPago, SitioWeb, Suscripcion, Plataforma, EstadoSuscripcion
│   │   ├── facturacion.py   # Pago, Comision, Cheque, CategoriaDistribuidor(+Basica, Premium), EstadoPago
│   │   ├── dominios_web.py  # SolicitudDominio, ConstructorSolicitud, ConstructorXML, EstadoSolicitud
│   │   ├── soporte.py       # Ticket, MovimientoTicket, NivelServicio, CategoriaTicket, EstadoTicket
│   │   ├── migracion.py     # ProcesoMigracion, EntradaLog, RegistroLegado(+3), CreadorRegistroLegado, EstadoMigracion, NivelLog
│   │   ├── integraciones.py # ProveedorAutenticacion, IdentidadExterna, ValidadorMedioPago, PasarelaPago,
│   │   │                    # RegistradorDominio, FuenteLegada, Notificador (ABC)
│   │   ├── respaldo.py      # GestorContingencia, AlgoritmoCifrado(+4), MedioRespaldo, ArchivoPlano
│   │   └── repositorios.py  # Repositorio[T] (ABC, Generic) + Repositorio* + UnidadDeTrabajo
│   ├── servicio/
│   │   ├── dto.py           # @dataclass de los 21 DTO de DC-SRV-01 (sin enums: tipoEntidad es str)
│   │   ├── interfaces.py    # las 11 interfaces ServicioX (ABC) del modelo
│   │   └── implementaciones/ # ServicioXImpl(ServicioX); reciben repositorios/integraciones por __init__
│   ├── persistencia/
│   │   ├── modelos_orm.py   # models.Model con managed=False y db_table de schema.sql
│   │   ├── mapeadores.py    # Mapeador[T] (Generic, ABC; _gestor, _respaldar) + 6 MapeadorX(Mapeador[X], RepositorioX) + MapeadorCatalogo(RepositorioCatalogo)
│   │   └── transacciones.py # UnidadDeTrabajoBD
│   ├── adaptadores/
│   │   ├── oauth.py, pagos.py, registrador.py, legado.py, correo.py   # los 6 AdaptadorX reales
│   │   └── simulados.py     # implementaciones simuladas (decisiones D-06)
│   ├── web/
│   │   ├── urls.py, vistas.py, serializadores.py  # serializers solo validan forma y crean DTO
│   │   ├── permisos.py      # EsCliente, TieneOperacion("…")
│   │   ├── errores.py       # exception_handler: errores técnicos → HTTP (api.md §Respuestas)
│   │   │                    # importa los errores desde chibchaweb.servicio.errores (reexporta los del dominio)
│   │   └── utilidades.py    # @transaccional, sesion_usuario(request)
│   └── tareas/management/commands/   # cargar_pagos, liquidar_comisiones
├── datos_legados/           # clientes.csv, hosting.csv, pagos.csv (fuente simulada)
└── tests/
    ├── falsos.py            # Repositorio*EnMemoria, adaptadores falsos
    ├── dominio/  servicio/  persistencia/  web/
    └── conftest.py          # aplica ../docs/schema.sql + seed_dev.sql en la BD de prueba
```

Si un archivo pasa de unas 600 líneas, se convierte en paquete (`dominio/cuentas/__init__.py`, que reexporta las clases). Así las rutas de import se mantienen.

## Cómo traducir el modelo a Python

```python
class Suscripcion:
    """Contrato de hospedaje (DC-MDO-01). Persistente."""
    def __init__(self, titular: "Cliente", sitio: SitioWeb, paquete: PaqueteHosting, plan: PlanPago,
                 fecha_inicio: date, fecha_corte: date, id: int | None = None,
                 estado: EstadoSuscripcion = EstadoSuscripcion.ACTIVA, intentos_fallidos: int = 0,
                 fecha_proximo_intento: date | None = None, pagos: list["Pago"] | None = None):
        ...

    def monto_del_periodo(self) -> Decimal:              # montoDelPeriodo(): Decimal
        return self._paquete.calcular_monto(self._plan)

    def requiere_cobro(self, fecha: date) -> bool: ...   # requiereCobro(fecha): Boolean (RN-17)
    def cobrar(self, pasarela: PasarelaPago) -> "Pago": ...  # RN-18: reintentos y suspensión
    def cancelar(self) -> bool:                          # cancelar(): Boolean
        if self._estado is EstadoSuscripcion.CANCELADA:
            return False                                 # regla incumplida → False, sin excepción
        self._estado = EstadoSuscripcion.CANCELADA
        return True
```

- `«interface»` → `abc.ABC` con todos los métodos `@abstractmethod`. Clase abstracta → `ABC` y solo sus operaciones en cursiva son abstractas.
- Plantillas: `class Repositorio(ABC, Generic[T])`, `class RepositorioTicket(Repositorio["Ticket"])`; `class Mapeador(ABC, Generic[T])`, `class MapeadorTicket(Mapeador["Ticket"], RepositorioTicket)`.
- Colecciones `[0..*]` = listas privadas expuestas como `tuple` y modificadas solo con los métodos del modelo.
- Fechas `date`/`datetime` con zona `America/Bogota` (`USE_TZ=True`). Montos `Decimal`.
- `Boolean` del modelo = `bool` de Python. Las excepciones solo se usan para lo técnico (D-12).
- DTO: `@dataclass` con campos en `snake_case`; la capa web convierte a `camelCase`.
- La implementación del servicio arma los DTO de salida; nunca devuelve objetos del dominio.

## Vistas

```python
class VistaTicketEscalar(APIView):
    permission_classes = [TieneOperacion("ATENDER_TICKETS")]
    @transaccional
    def post(self, request, id):
        s = ObservacionSerializer(data=request.data); s.is_valid(raise_exception=True)
        r = contenedor().servicio_soporte.escalar_ticket(id, sesion_usuario(request).id_usuario,
                                                         s.validated_data["observacion"])
        return respuesta(r)   # 200, o 202 si r.en_contingencia
```

Una vista llama **una** operación de servicio (excepción: el callback OAuth, que llama `iniciar_sesion` y `determinar_rol`). Una vista no tiene `if` de negocio ni toca el ORM.

## Pruebas

- `tests/dominio/`: sin BD ni Django. Una prueba por regla, por ejemplo `test_rn01_monto_oro_semestral_es_54`.
- `tests/servicio/`: el servicio con `Repositorio*EnMemoria` y adaptadores falsos, para comprobar la orquestación.
- `tests/persistencia/`: `@pytest.mark.django_db` contra PostgreSQL. Se guarda y se vuelve a cargar cada agregado y se compara. Contingencia: se simula `OperationalError` en cualquier mapeador que escribe y se verifica el archivo de respaldo y la sincronización con `restaurar`.
- `tests/web/`: `APIClient` contra los endpoints, revisando los códigos de `api.md`.
- La cobertura mínima de `dominio` y `servicio` es del 85 %.

## Comandos

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -q                         # todo
pytest tests/dominio -q           # rápido, sin BD
lint-imports                      # capas (.importlinter)
ruff check . && ruff format --check .
python manage.py runserver 0.0.0.0:8000
```

Dependencias base: `django>=5.0`, `djangorestframework`, `djangorestframework-camel-case`, `django-environ`, `psycopg[binary]`, `authlib`, `httpx`, `cryptography`, `twofish`. Tareas: `supercronic` en la imagen del contenedor `tareas`. Desarrollo: `pytest`, `pytest-django`, `pytest-cov`, `import-linter`, `ruff`, `freezegun`.
