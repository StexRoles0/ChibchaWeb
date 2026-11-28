# Backend — Django 5 + DRF + PostgreSQL 16

Lee primero `../CLAUDE.md` y `../docs/arquitectura.md`. Lo que sigue complementa esos documentos, no los reemplaza.

> **Rama `base-datos` (Bases de Datos Avanzadas).** Manda `../docs/bd/adaptacion-bd.md`. La BD sale de `../database/`
> (`01_create.sql`, `02_datos.sql`, `03_procedimientos_triggers.sql`, `05_roles.sql`), también en las pruebas. Los módulos
> de dominios web (DOM) y migración (MIG) se quitaron. La tarjeta se cifra con pgcrypto (`settings.CLAVE_PGP`) y los
> procedimientos y triggers de la BD (RF-07, RF-08, RF-09, RF-14, RN-11 a RN-14) se llaman con `CALL` desde la
> persistencia: el backend no repite su lógica.

## Estructura

```
backend/
├── config/
│   ├── settings.py          # lee .env (django-environ); REST_FRAMEWORK con camel-case
│   ├── urls.py              # /api/v1/ → chibchaweb.web.urls
│   └── contenedor.py        # composition root: ÚNICO lugar que importa todas las capas
├── chibchaweb/
│   ├── dominio/             # puro: sin django ni rest_framework
│   │   ├── errores.py       # ErrorDominio, ValidacionError(campo), ReglaNegocioError, EstadoInvalidoError,
│   │   │                    # NoEncontradoError, DuplicadoError(campo), ContingenciaActivaError
│   │   ├── cuentas.py       # Usuario, Cliente, Empleado, Distribuidor, CuentaAcceso, Rol, Direccion,
│   │   │                    # MedioPago, TarjetaCredito, Franquicia
│   │   ├── hospedaje.py     # PaqueteHosting, PlanPago, SitioWeb, Suscripcion, Plataforma
│   │   ├── facturacion.py   # Pago, Comision, Cheque, EstadoPago, ResultadoRenovacion, mes_a_fecha
│   │   ├── soporte.py       # Ticket, MovimientoTicket, NivelServicio, CategoriaTicket, EstadoTicket
│   │   ├── integraciones.py # ProveedorAutenticacion, IdentidadExterna, ValidadorMedioPago, PasarelaPago (ABC)
│   │   ├── respaldo.py      # GestorContingencia, AlgoritmoCifrado(+4), MedioRespaldo, ArchivoPlano
│   │   └── repositorios.py  # Repositorio* (ABC) + UnidadDeTrabajo
│   ├── transaccion.py       # módulo neutro: cuenta de escrituras por transacción (D-33); solo importa Django
│   ├── servicio/
│   │   ├── dto.py           # @dataclass(frozen=True) de cada DTO + enums TipoEntidad, CategoriaPerfil
│   │   └── servicios/       # los 9 Servicio*; reciben repositorios/adaptadores por __init__
│   ├── persistencia/
│   │   ├── modelos_orm.py   # models.Model con managed=False y db_table de database/01_create.sql
│   │   ├── mapeadores/      # paquete: Mapeador[T] (Generic, ABC) + MapeadorX(Mapeador[X], RepositorioX); CALL pr_*
│   │   └── transacciones.py # UnidadDeTrabajoDjango
│   ├── adaptadores/
│   │   ├── oauth.py, pagos.py   # AdaptadorX reales
│   │   └── simulados.py     # implementaciones simuladas (decisiones D-06)
│   ├── web/
│   │   ├── urls.py, vistas.py, serializadores.py  # serializers solo validan forma y crean DTO
│   │   ├── permisos.py      # EsCliente, TieneOperacion("…")
│   │   ├── errores.py       # exception_handler: ErrorDominio → HTTP (api.md §Errores)
│   │   └── utilidades.py    # @transaccional, sesion_usuario(request)
│   └── tareas/management/commands/   # cargar_pagos (RF-08) y calcular_comisiones (RF-09)
└── tests/
    ├── falsos.py            # Repositorio*EnMemoria, adaptadores falsos
    ├── dominio/  servicio/  persistencia/  web/
    └── conftest.py          # aplica ../database/*.sql en la BD de prueba (RUTA_BD, por defecto <repo>/database)
```

Si un archivo pasa de unas 600 líneas, se convierte en paquete (`dominio/cuentas/__init__.py`, que reexporta las clases). Así las rutas de import se mantienen.

## Cómo traducir el modelo a Python

```python
class Suscripcion:
    """Contrato de hospedaje de un sitio (DC-MDO-01)."""

    def __init__(
        self,
        titular: "Cliente",
        sitio: SitioWeb,
        paquete: PaqueteHosting,
        plan: PlanPago,
        fecha_inicio: date,
        id: int | None = None,
        fecha_corte: date | None = None,
        activa: bool = True,
        pagos: list["Pago"] | None = None,
    ):
        self._id = id
        ...

    @property
    def fecha_corte(self) -> date:
        return self._fecha_corte

    def monto_del_periodo(self) -> Decimal:  # montoDelPeriodo(): Decimal
        return self._paquete.calcular_monto(self._plan)

    def cobrar(self, pasarela: PasarelaPago) -> "Pago":  # cobrar(pasarela): Pago
        ...
```

- Las interfaces del modelo (`«interface»`) son `abc.ABC` con `@abstractmethod`. Las clases abstractas también, y solo sus métodos abstractos llevan `@abstractmethod`.
- Las colecciones `[0..*]` son listas privadas. Se exponen como `tuple` de solo lectura y se modifican únicamente con los métodos del modelo (`agregar_pago`, `agregar_referido`).
- Las fechas son `date`/`datetime` con zona `America/Bogota` (`USE_TZ=True`). Los montos son `Decimal`.
- Las validaciones lanzan las excepciones de `dominio.errores`. No devuelvas `False` para avisar un error, salvo en los métodos `validar(): Boolean` del modelo. Esos devuelven el booleano, pero el servicio lanza la excepción cuando el resultado es `False` y se requiere que sea válido.
- Los DTO son `@dataclass(frozen=True)` con los campos en `snake_case`. La capa web convierte a `camelCase` con el renderer.

## Vistas

```python
class VistaEnrutamiento(APIView):
    permission_classes = [TieneOperacion("ATENDER_TICKETS")]

    @transaccional
    def post(self, request, id):
        s = EnrutamientoSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        contenedor().servicio_soporte.enrutar_por_nivel_servicio(
            id, sesion_usuario(request).id_usuario, s.validated_data["escalar"], s.validated_data["observacion"]
        )
        return Response(status=204)
```

Una vista llama **un** método de servicio. Una vista no tiene `if` de negocio ni toca el ORM.

## Pruebas

- `tests/dominio/`: sin BD ni Django. Una prueba por regla, por ejemplo `test_rn01_monto_oro_semestral_es_54`.
- `tests/servicio/`: el servicio con `Repositorio*EnMemoria` y adaptadores falsos, para comprobar la orquestación.
- `tests/persistencia/`: `@pytest.mark.django_db` contra PostgreSQL con los datos de `database/02_datos.sql` (clientes 12 a 19; el 14 tiene la tarjeta vencida). Se guarda y se vuelve a cargar cada agregado y se compara. Contingencia: se simula `OperationalError` y se verifica el archivo de respaldo.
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

Dependencias base: `django>=5.0`, `djangorestframework`, `djangorestframework-camel-case`, `django-environ`, `psycopg[binary]`, `httpx`, `joserfc`, `cryptography`. Desarrollo: `pytest`, `pytest-django`, `pytest-cov`, `import-linter`, `ruff`, `freezegun`.
