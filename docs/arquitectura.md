# Arquitectura

## 1. Capas y dependencias

En el modelo hay tres capas (figura de paquetes del documento):

- **Capa de Servicio:** interfaces `ServicioX` y DTO. Depende del dominio («use» a nivel de paquete).
- **Capa de Dominio:** áreas de negocio (Cuentas y Perfiles, Hospedaje, Facturación y Comisiones, Dominios Web, Soporte, Migración, Respaldo y Contingencia), más *Integraciones Externas*, *Adaptadores* y *Repositorios*.
- **Capa de Persistencia:** `Mapeador<T>`, los mapeadores concretos y `UnidadDeTrabajoBD`.

Realizaciones: adaptadores ┈▷ integraciones; mapeadores ┈▷ repositorios; `UnidadDeTrabajoBD` ┈▷ `UnidadDeTrabajo`. No hay ninguna relación de servicio a persistencia.

En el código se agregan la capa **web** (vistas DRF), las **tareas** (management commands) y el **contenedor**:

```mermaid
flowchart LR
  FE[frontend Angular] -- HTTP JSON --> WEB[web<br/>vistas DRF]
  TAR[tareas<br/>commands] --> SRV
  WEB -- DTO --> SRV[servicio<br/>interfaces + Impl]
  SRV --> DOM[dominio]
  PER[persistencia<br/>mapeadores] -. realiza .-> DOM
  ADP[adaptadores] -. realiza .-> DOM
  CFG[config/contenedor.py] --> WEB & SRV & PER & ADP
```

| Capa | Paquete | Puede importar | No puede importar |
|---|---|---|---|
| Dominio | `chibchaweb.dominio` | biblioteca estándar; `cryptography` y `twofish` solo en `dominio.respaldo` | django, rest_framework, servicio, persistencia, adaptadores, web |
| Servicio | `chibchaweb.servicio` | dominio | persistencia, adaptadores, web, django, rest_framework |
| Persistencia | `chibchaweb.persistencia` | dominio, django.db | servicio, adaptadores, web |
| Adaptadores | `chibchaweb.adaptadores` | dominio, httpx, authlib, smtplib/django.core.mail | servicio, persistencia, web |
| Web | `chibchaweb.web` | servicio (interfaces + DTO), rest_framework, django | dominio, persistencia, adaptadores |
| Tareas | `chibchaweb.tareas` | servicio, config.contenedor | dominio, persistencia, adaptadores |
| Contenedor | `config.contenedor` | todas | — |

## 2. Servicio: interfaz e implementación

```python
# chibchaweb/servicio/interfaces.py  (modelo DC-SRV-01)
class ServicioSoporte(ABC):
    @abstractmethod
    def validar_ticket(self, datos_ticket: DatosTicket) -> ResultadoValidacion: ...
    @abstractmethod
    def registrar_ticket(self, datos_ticket: DatosTicket) -> ResultadoOperacion: ...
    @abstractmethod
    def consultar_tickets_diario(self, fecha: date) -> ResultadoConsulta: ...
    @abstractmethod
    def marcar_resuelto(self, id_ticket: int, id_empleado: int, observacion: str) -> ResultadoOperacion: ...
    @abstractmethod
    def escalar_ticket(self, id_ticket: int, id_empleado: int, observacion: str) -> ResultadoOperacion: ...

# chibchaweb/servicio/implementaciones/soporte.py  (no está en el modelo)
class ServicioSoporteImpl(ServicioSoporte):
    def __init__(self, tickets: RepositorioTicket, usuarios: RepositorioUsuario,
                 catalogo: RepositorioCatalogo):
        ...
```

- La implementación **coordina**: carga con repositorios, pide al dominio aplicar la regla, guarda y arma el DTO. No contiene reglas.
- Las operaciones devuelven DTO de resultado (`ResultadoOperacion`, `ResultadoValidacion`, …). Una regla de negocio incumplida produce `exito=False` / `valido=False` con `mensaje` o `errores`, **no** una excepción.
- Las excepciones quedan para lo que no es regla de negocio: recurso inexistente (`NoEncontradoError`), permiso, fallo técnico.

## 3. Repositorios y unidad de trabajo (en el modelo)

- `Repositorio<T>` es una interfaz plantilla con `insertar(objeto: T): Integer`, `actualizar(objeto: T): Boolean`, `buscarPorId(id): T`, `buscarPorFiltro(filtro): T [0..*]`. Cada `RepositorioX` la liga con «bind» T → su raíz (`Usuario`, `Suscripcion`, `Comision`, `SolicitudDominio`, `Ticket`, `ProcesoMigracion`). `RepositorioCatalogo` no usa la plantilla (solo lectura).
- En Python: `class Repositorio(ABC, Generic[T])` y `class RepositorioTicket(Repositorio[Ticket])`.
- `Mapeador[T]` (abstracto) tiene `#nombreTabla`, `#gestor: GestorContingencia`, los cuatro abstractos y `#existe(id)`, `#respaldar(operacion, objeto: T): Boolean`.
- `class MapeadorTicket(Mapeador[Ticket], RepositorioTicket)`: solo implementa lo suyo.
- `UnidadDeTrabajo` (`iniciar`, `confirmar`, `revertir`) la realiza `UnidadDeTrabajoBD` (`transaction.atomic` manual). Solo la usa la ejecución real de la migración.

## 4. Contenedor (composition root)

```python
@lru_cache
def contenedor() -> "Contenedor":
    gestor = construir_gestor(algoritmos)  # algoritmo de la cabecera del respaldo si hay pendientes; si no, al azar (D-26)
    usuarios = MapeadorUsuario(gestor)
    suscripciones = MapeadorSuscripcion(gestor)
    ...
    if settings.SIMULAR_EXTERNOS:
        proveedor, pasarela, notificador = ProveedorSimulado(), PasarelaSimulada(), NotificadorConsola()
    else:
        proveedor, pasarela, notificador = AdaptadorOAuth(...), AdaptadorProcesadorPagos(...), AdaptadorCorreo(...)
    return Contenedor(
        servicio_soporte=ServicioSoporteImpl(tickets, usuarios, catalogo),
        servicio_contingencia=ServicioContingenciaImpl(gestor, usuarios, suscripciones, comisiones, solicitudes, tickets),
        ...)
```

- Hay **un solo** `GestorContingencia` por proceso, compartido por todos los mapeadores y por `ServicioContingenciaImpl`.
- `SIMULAR_EXTERNOS=true` cambia los 6 adaptadores reales por simulados (`adaptadores/simulados.py`, D-06).

## 5. Flujo de una petición (CU-SOP-03, escalar)

```mermaid
sequenceDiagram
  participant A as Angular (M-17)
  participant V as web.VistaTicketEscalar
  participant S as ServicioSoporteImpl
  participant T as Ticket (dominio)
  participant R as RepositorioTicket ← MapeadorTicket
  A->>V: POST /api/v1/tickets/42/escalar {observacion}
  V->>V: permiso ATENDER_TICKETS; idEmpleado = sesión
  V->>S: escalar_ticket(42, idEmpleado, observacion)
  S->>R: buscar_por_id(42)
  S->>S: usuarios.buscar_por_id(idEmpleado); catalogo.buscar_nivel_siguiente(nivel)
  S->>T: escalar(siguiente, responsable, observacion) → Boolean
  S->>R: actualizar(ticket)
  S-->>V: ResultadoOperacion(exito, mensaje)
  V-->>A: 200 ResultadoOperacion
```

- **Vista:** autentica, revisa permisos, arma el DTO desde el JSON y la sesión, llama **una** operación de servicio y devuelve el DTO. Sin `if` de negocio.
- **Servicio:** límite de la transacción, coordina.
- **Dominio:** valida, calcula y cambia estados.
- **Mapeador:** traduce entre objetos y filas con modelos ORM `managed = False`. No decide nada de negocio.

## 6. Transacciones

- Cada operación que escribe corre en una transacción. La vista o el comando la envuelve con el decorador `@transaccional` (`chibchaweb/web/utilidades.py`), así el servicio no importa `django.db`.
- `ServicioMigracion.ejecutarMigracion` controla la transacción con `UnidadDeTrabajo`: si una escritura falla, revierte todo y marca el proceso `REVERTIDA`; ese estado se guarda **después** de revertir.

## 7. Contingencia (RT04)

Regla única (sección 3 del documento): lectura fallida → error al actor; escritura fallida → se respalda; operación reversible (migración) → se revierte.

- **Todos** los mapeadores capturan `OperationalError` / `InterfaceError` de Django en `insertar` y `actualizar` y llaman `self._respaldar(operacion, objeto)`, definido en `Mapeador`. Este serializa el objeto a JSON (sin `codigoSeguridad`) y llama `gestor.respaldar(tipo_evento, contenido)` con `tipo_evento = "<Raíz>.<operacion>"`, por ejemplo `"Ticket.insertar"`.
- Si `_respaldar` devuelve `True`, el mapeador lanza `ContingenciaActivaError` (excepción del dominio, `dominio/errores.py`). La implementación del servicio la captura y devuelve `ResultadoOperacion(exito=True, enContingencia=True, mensaje="Solicitud recibida; se aplicará al restablecer el servicio")` (o `ResultadoEmision(enContingencia=True)` en el cheque). La vista responde **202**. Si `_respaldar` devuelve `False` (el medio no está disponible), se propaga el error original y la vista responde **503**.
- `MapeadorMigracion` no respalda: la migración se revierte.
- `GestorContingencia` guarda **solo** el algoritmo activo. `cambiarAlgoritmo(nuevo)` descifra los pendientes con el actual y los vuelve a cifrar con el nuevo; así el archivo siempre está cifrado con un único algoritmo.
- **El sistema escoge el algoritmo (D-26):** después de cada evento respaldado, `respuesta()` (`web/vistas.py`) llama `rotar_algoritmo()` (`config/contenedor.py`), que escoge otro algoritmo al azar y llama `ServicioContingencia.cambiarAlgoritmoCifrado(nombre)`.
- **Sincronización automática (D-26):** `config/sincronizacion.py` corre un hilo en el proceso del backend (lo arranca `config/wsgi.py`). Cada 60 s, si hay pendientes, llama `sincronizarRespaldo()`; con la BD caída registra una línea y reintenta en el siguiente ciclo. El gestor serializa sus operaciones con un cerrojo y `confirmarSincronizacion()` solo borra los eventos que se sincronizaron.
- `ServicioContingencia.sincronizarRespaldo()` toma `recuperarPendientes()` (ya descifrados), pasa cada evento a `restaurar(contenido)` del repositorio según la raíz (Usuario, Suscripcion, Comision, SolicitudDominio, Ticket), y si todos salen bien llama `confirmarSincronizacion()`, que limpia el medio.
- Formato del archivo plano: una línea por evento, `base64(cifrado(tipo_evento|contenido))`; la cabecera del archivo guarda el nombre del algoritmo activo.

## 8. Autenticación (OAuth 2.0 / OIDC)

1. `GET /api/v1/auth/oauth/inicio` genera `state` y PKCE, los guarda en la sesión y devuelve la URL de autorización.
2. El proveedor redirige a `/auth/callback?code=…&state=…` (ruta Angular), que manda `POST /api/v1/auth/oauth/callback {codigo, estado}`.
3. La vista compara el `state` y llama **una vez** `ServicioAcceso.iniciarSesion(codigo)`, porque el código es de un solo uso.
4. **Bloqueo:** la sesión lleva `intentos_fallidos`. Cada fallo de autorización suma uno; al tercero la sesión queda bloqueada 15 minutos (403 `ACCESO_BLOQUEADO`). Se controla en la sesión porque el intento falla antes de saber quién es el usuario. Un acceso exitoso reinicia el contador.
5. Si `registrado = true`, guarda en la sesión `id_usuario`, `tipo_usuario`, `rol` y `operaciones` (el rol sale de `determinarRol`). Si `registrado = false`, guarda `datosAutenticados` (`DatosCuenta`: identificadorExterno, nombre, correo) y el frontend va a M-02.
6. `POST /auth/registro` arma `DatosRegistro` con `cuenta` tomada **de la sesión** (el cliente nunca la envía) y llama `registrarse`.

Sesión de Django con cookie `HttpOnly` + `SameSite=Lax` y CSRF. Mismo origen (proxy en desarrollo, nginx en Docker), sin CORS.

Permisos: `web/permisos.py` define `TieneOperacion("X")`, que lee `operaciones` de la sesión (`rol_operacion` en `seed_dev.sql`). El cliente no tiene rol: su permiso es `EsCliente`.
