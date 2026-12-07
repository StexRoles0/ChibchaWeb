# Guía de sustentación: dónde está cada cosa del modelo en el código

Mapa rápido para ubicar en el prototipo cada elemento del modelado estructural corregido (RevHAD6): diagramas DC-MDO-01 (dominio), DC-SRV-01 (servicio), DC-PER-01 (persistencia) y ER-PER-01 (base de datos).

Todas las rutas son relativas a la raíz del repositorio.

---

## 1. Vista general

```
 Angular (frontend/)                       Django + DRF (backend/)                                PostgreSQL 16
┌──────────────────────┐  HTTP/JSON   ┌─────────┐   DTO   ┌──────────┐      ┌─────────┐      ┌──────────────┐
│ pantallas M-01…M-20  │ ───────────▶ │   web   │ ──────▶ │ servicio │ ───▶ │ dominio │ ◀─── │ persistencia │ ──▶ tablas ER-PER-01
│ core/api (DTO en TS) │  /api/v1/... │ (vistas)│         │ (11 Srv) │      │ (65 cl.)│      │ (mapeadores) │
└──────────────────────┘              └─────────┘         └──────────┘      └─────────┘      └──────────────┘
                                                                                 ▲
                                                                     adaptadores ┘ (realizan Integraciones Externas)
                                       config/contenedor.py: único lugar que conoce todas las capas y las conecta
```

| Capa del modelo | Diagrama | Carpeta en el código |
|---|---|---|
| Servicio (11 interfaces + 21 DTO) | DC-SRV-01 | `backend/chibchaweb/servicio/` |
| Dominio (áreas de negocio, Integraciones Externas, Repositorios) | DC-MDO-01 | `backend/chibchaweb/dominio/` |
| Dominio › Adaptadores | DC-MDO-01 | `backend/chibchaweb/adaptadores/` (separados para aislar las bibliotecas externas) |
| Persistencia (Mapeadores) | DC-PER-01 | `backend/chibchaweb/persistencia/` |
| Base de datos | ER-PER-01 | `docs/schema.sql` (+ `docs/seed_dev.sql`) |
| Presentación (fuera del modelo estructural) | mockups M-01…M-20 | `backend/chibchaweb/web/` (API) y `frontend/` (Angular) |

**Regla de dependencias** (la hace cumplir `lint-imports` con `backend/.importlinter`, 7 contratos):

- El servicio solo conoce el dominio.
- El dominio no conoce a nadie.
- La persistencia y los adaptadores realizan interfaces del dominio.
- La capa web solo conoce servicio y DTO.

Para demostrarlo en vivo: `cd backend && lint-imports`.

---

## 2. Cómo se traduce el modelo a código

| En el modelo (EA) | En Python | Ejemplo |
|---|---|---|
| Nombre de clase | Igual | `Suscripcion`, `GestorContingencia` |
| Operación / atributo `camelCase` | `snake_case` | `fechaProximoIntento` → `fecha_proximo_intento` |
| Atributo privado `-x` | `self._x` (+ `@property` si alguien lo lee) | `-intentosFallidos` → `_intentos_fallidos` |
| Atributo protegido `#x` | `self._x` | `Mapeador#gestor` → `_gestor` |
| Clase abstracta / interfaz | `ABC` + `@abstractmethod` | `Usuario`, `RepositorioUsuario` |
| Enumeración | `enum.Enum` con los literales exactos | `EstadoSuscripcion.EN_MORA` |
| Plantilla `<T>` | `Generic[T]` | `Mapeador[T]`, `Repositorio[T]` |
| Retorno `Boolean` | `-> bool`; devuelve `False` si una regla de negocio lo impide (no lanza excepción) | `Ticket.escalar() -> bool` |
| Multiplicidad `0..*` | colección privada; se lee como `tuple` | `Ticket.historial()` |
| Realización | Herencia de la interfaz | `MapeadorUsuario(Mapeador[Usuario], RepositorioUsuario)` |
| Getters y setters | No se modelan; se implementan donde un CU los necesita (D-21) | `Usuario.telefono` |

En TypeScript, los DTO conservan el nombre del modelo y los campos van en `camelCase` (`frontend/src/app/core/api/dto.ts`).

---

## 3. Backend (`backend/`)

```
backend/
├── config/
│   ├── contenedor.py        ← arma todo: mapeadores + adaptadores → servicios (inyección por constructor)
│   ├── settings.py          ← configuración (BD, cifrado, SMTP, OIDC…)
│   └── urls.py              ← monta /api/v1/
├── chibchaweb/
│   ├── dominio/             ← DC-MDO-01
│   ├── adaptadores/         ← los 6 Adapter (DC-MDO-01, paquete Adaptadores)
│   ├── servicio/            ← DC-SRV-01
│   ├── persistencia/        ← DC-PER-01
│   ├── web/                 ← API REST (vistas DRF), fuera del modelo
│   └── tareas/management/commands/   ← tareas programadas (actor Programador)
├── crontab                  ← horario de las tareas (supercronic)
└── tests/                   ← pruebas por capa
```

### 3.1 Dominio (`backend/chibchaweb/dominio/`), DC-MDO-01

| Paquete del modelo | Archivo | Clases |
|---|---|---|
| Cuentas | `cuentas/usuarios.py` | `Usuario` (abstracta), `Cliente`, `Empleado`, `Distribuidor`, `CuentaAcceso`, `Rol` |
| Cuentas › medios de pago | `cuentas/medios_pago.py` | `MedioPago` (abstracta), `TarjetaCredito`, `Franquicia`, `Direccion` |
| Hospedaje | `hospedaje.py` | `PaqueteHosting`, `PlanPago`, `SitioWeb`, `Suscripcion`, `Plataforma`, `EstadoSuscripcion` |
| Facturación y comisiones | `facturacion.py` | `Pago`, `EstadoPago`, `Comision`, `Cheque`, `CategoriaDistribuidor`, `CategoriaBasica`, `CategoriaPremium` |
| Dominios web | `dominios_web.py` | `SolicitudDominio`, `EstadoSolicitud`, `ConstructorSolicitud`, `ConstructorXML` |
| Soporte | `soporte.py` | `Ticket`, `MovimientoTicket`, `NivelServicio`, `CategoriaTicket`, `EstadoTicket` |
| Migración | `migracion/proceso.py` | `ProcesoMigracion`, `EntradaLog`, `EstadoMigracion`, `NivelLog` |
| Migración › registros | `migracion/registros.py` | `RegistroLegado` (abstracta), `ClienteLegado`, `HostingLegado`, `PagoLegado`, `CreadorRegistroLegado` |
| Respaldo (RT04) | `respaldo.py` | `GestorContingencia`, `AlgoritmoCifrado`, `CifradoAES`, `CifradoChaCha20`, `CifradoCamellia`, `CifradoTwofish`, `MedioRespaldo`, `ArchivoPlano` |
| Integraciones Externas | `integraciones.py` | `ProveedorAutenticacion`, `ValidadorMedioPago`, `PasarelaPago`, `RegistradorDominio`, `FuenteLegada`, `Notificador`, `IdentidadExterna` |
| Repositorios | `repositorios.py` | `Repositorio[T]`, `RepositorioUsuario`, `RepositorioSuscripcion`, `RepositorioComision`, `RepositorioSolicitudDominio`, `RepositorioTicket`, `RepositorioMigracion`, `RepositorioCatalogo`, `UnidadDeTrabajo` |

Archivos de apoyo que no son clases del modelo:

- `errores.py`: excepciones técnicas, D-12.
- `_comun.py`: utilidades privadas.
- `_twofish.py`: bloque Twofish en Python puro, D-20.

**Reglas de negocio más preguntables y dónde viven:**

| Regla | Dónde |
|---|---|
| Cobro con 3 reintentos cada 3 días y suspensión al 4.º fallo (RN-17/18) | `Suscripcion.cobrar`, `requiere_cobro` en `hospedaje.py` |
| Monto del periodo con descuento por plan (RN-16) | `Suscripcion` / `PlanPago` en `hospedaje.py` |
| Categoría Básico/Premium y % de comisión (RN-24) | `Distribuidor.recalcular_categoria`, `porcentaje_comision` en `cuentas/usuarios.py` + `CategoriaBasica/Premium` en `facturacion.py` |
| Liquidación mensual (RN-25 a 27) | `Distribuidor.liquidar`, `requiere_liquidacion` |
| Escalar o resolver un ticket | `Ticket.escalar`, `Ticket.resolver` en `soporte.py` |
| Solicitud de dominio y reenvío | `SolicitudDominio.es_valida`, `enviar`, `requiere_envio` en `dominios_web.py` |
| Validación de tarjeta (sin guardar el CVV) | `TarjetaCredito.validar` en `cuentas/medios_pago.py` |
| Contingencia: respaldar cifrado y cambiar de algoritmo | `GestorContingencia.respaldar`, `cambiar_algoritmo` en `respaldo.py` |

### 3.2 Patrones de diseño (RT03)

| Patrón | Participantes en el modelo | Archivo |
|---|---|---|
| **Strategy (cifrado)** | contexto `GestorContingencia`; estrategia `AlgoritmoCifrado` + 4 concretas | `dominio/respaldo.py` |
| **Strategy (categoría)** | contexto `Distribuidor`; estrategia `CategoriaDistribuidor` + `CategoriaBasica` / `CategoriaPremium` | `dominio/cuentas/usuarios.py`, `dominio/facturacion.py` |
| **Adapter** | 6 interfaces de `dominio/integraciones.py` ← 6 adaptadores | `adaptadores/*.py` (tabla 3.3) |
| **Builder** | director `SolicitudDominio.generar_documento`; builder `ConstructorSolicitud`; concreto `ConstructorXML` | `dominio/dominios_web.py` |
| **Factory Method parametrizado** | `CreadorRegistroLegado.crear_registro(tipo, datos)` → `ClienteLegado` / `HostingLegado` / `PagoLegado` | `dominio/migracion/registros.py` |

Patrones de arquitectura empresarial:

| Patrón | Dónde |
|---|---|
| Service Layer + DTO | `servicio/` |
| Data Mapper + Layer Supertype + Repository | `persistencia/mapeadores/base.py` + `dominio/repositorios.py` |
| Unit of Work | `UnidadDeTrabajo` → `persistencia/transacciones.py` |
| Inyección de dependencias | `config/contenedor.py` |

### 3.3 Adaptadores (`backend/chibchaweb/adaptadores/`)

| Interfaz (dominio) | Adaptador real | Simulado (desarrollo, `SIMULAR_EXTERNOS=true`) |
|---|---|---|
| `ProveedorAutenticacion` | `AdaptadorOAuth`, `oauth.py` (Google OIDC) | `ProveedorAutenticacionSimulado` |
| `ValidadorMedioPago` | `AdaptadorValidadorTarjeta`, `pagos.py` | `ValidadorMedioPagoSimulado` (rechaza las tarjetas `…0002`) |
| `PasarelaPago` | `AdaptadorProcesadorPagos`, `pagos.py` | `PasarelaPagoSimulada` |
| `RegistradorDominio` | `AdaptadorRegistradorDominio`, `registrador.py` | `RegistradorDominioSimulado` |
| `FuenteLegada` | `AdaptadorSistemaLegado`, `legado.py` | `FuenteLegadaSimulada` |
| `Notificador` | `AdaptadorCorreo`, `correo.py` (SMTP) | `NotificadorConsola` |

Todos los simulados están en `adaptadores/simulados.py`. `contenedor.py` elige entre real y simulado.

### 3.4 Servicio (`backend/chibchaweb/servicio/`), DC-SRV-01

| Archivo | Contenido |
|---|---|
| `interfaces.py` | Las **11 interfaces** `ServicioX` del modelo, con firmas exactas |
| `implementaciones/*.py` | `ServicioXImpl(ServicioX)`, una por archivo, fuera del modelo (D-13) |
| `dto.py` | Los **21 DTO** (`DatosRegistro`, `ResultadoOperacion`, `ResultadoConsulta`, …) |

Cada `ServicioXImpl` recibe por constructor solo interfaces del dominio: repositorios, integraciones, `UnidadDeTrabajo` y `GestorContingencia`. Nunca recibe un mapeador. Si una regla se incumple, el dominio devuelve `False` y el servicio responde `ResultadoOperacion(exito=False, mensaje=…)`.

### 3.5 Persistencia (`backend/chibchaweb/persistencia/`), DC-PER-01

| Clase del modelo | Archivo | Realiza |
|---|---|---|
| `Mapeador<T>` (Layer Supertype, con `#gestor` y `#respaldar`) | `mapeadores/base.py` | — |
| `MapeadorUsuario` | `mapeadores/usuario.py` | `RepositorioUsuario` |
| `MapeadorSuscripcion` | `mapeadores/suscripcion.py` | `RepositorioSuscripcion` |
| `MapeadorComision` | `mapeadores/comision.py` | `RepositorioComision` |
| `MapeadorSolicitudDominio` | `mapeadores/solicitud.py` | `RepositorioSolicitudDominio` |
| `MapeadorTicket` | `mapeadores/ticket.py` | `RepositorioTicket` |
| `MapeadorMigracion` | `mapeadores/migracion.py` | `RepositorioMigracion` (no respalda, revierte) |
| `MapeadorCatalogo` | `mapeadores/catalogo.py` | `RepositorioCatalogo` |
| `UnidadDeTrabajoBD` | `transacciones.py` | `UnidadDeTrabajo` |

Archivos de apoyo:

- `modelos_orm.py`: un modelo Django por tabla de ER-PER-01, con `managed=False`. El esquema lo manda `schema.sql` (D-03).
- `mapeadores/_cargador.py`: reconstruye los agregados y cifra la tarjeta con AES.

**Contingencia (RT04):** toda escritura de un mapeador pasa por `Mapeador._escribir`. Si la BD está caída, `_respaldar` entrega el evento a `GestorContingencia`, que lo cifra con el algoritmo activo y lo guarda en `ArchivoPlano`. La API responde **202**. Todo es automático (D-26):

- **Algoritmo al azar por evento:** después de cada evento respaldado, `respuesta()` (`web/vistas.py`) llama `rotar_algoritmo()` (`config/contenedor.py`). Esta escoge otro algoritmo al azar y llama `ServicioContingencia.cambiar_algoritmo_cifrado`, y el gestor vuelve a cifrar los pendientes con él (Strategy).
- **Sincronización cada minuto:** un hilo del backend (`config/sincronizacion.py`, arrancado en `config/wsgi.py`) llama `sincronizar_respaldo` si hay pendientes. Esa operación reinserta los eventos con `restaurar` dentro de una `UnidadDeTrabajoBD`. Con la BD caída reintenta en el siguiente minuto.
- **Arranque:** si el archivo tiene pendientes, el gestor toma el algoritmo de la cabecera; si no, uno al azar.

### 3.6 Web, tareas y contenedor

| Archivo | Qué hace |
|---|---|
| `web/urls.py` | Las rutas de `/api/v1/` (contrato en `docs/api.md`) |
| `web/vistas.py` | Una vista por endpoint; cada una llama **una** operación de servicio |
| `web/serializadores.py` | JSON ↔ DTO (sin lógica de negocio) |
| `web/autenticacion.py`, `permisos.py` | Sesión, CSRF, permisos por operación del rol, bloqueo tras 3 intentos |
| `web/errores.py` | Excepción → código HTTP (`401/403/404/503`) |
| `tareas/management/commands/cargar_pagos.py` | CU-FAC-01, diaria a las 02:00 |
| `tareas/management/commands/liquidar_comisiones.py` | CU-COM-01/02, diaria a las 03:00 |
| `config/contenedor.py` | Construye gestor, mapeadores y adaptadores, y los inyecta en los 11 servicios; `rotar_algoritmo()` (RT04) |
| `config/sincronizacion.py` | Hilo que sincroniza el respaldo cada minuto (RT04, D-26) |

---

## 4. Trazabilidad por caso de uso

| CU | Operaciones de servicio | Endpoint (`/api/v1/…`) | Pantalla → componente (`frontend/src/app/features/…`) |
|---|---|---|---|
| AUTH-01/02 | `ServicioAcceso.iniciar_sesion`, `determinar_rol` | `auth/oauth/inicio`, `auth/oauth/callback`, `auth/sesion` | M-01 → `acceso/acceso.ts`, `acceso/callback.ts` |
| AUTH-03 | `validar_registro`, `validar_datos_pago`, `verificar_codigo_distribuidor`, `registrarse`, `consultar_paquetes`, `consultar_planes` | `auth/registro/*`, `catalogo/paquetes`, `catalogo/planes` | M-02/03/04 → `registro/registro-datos.ts`, `registro-plan.ts`, `registro-pago.ts` |
| CLI-01 | `ServicioClientes.consultar_perfil` | `GET clientes/me` | M-06 → `cliente/perfil.ts` |
| CLI-02 | `verificar_correo`, `eliminar_perfil` | `clientes/me/verificacion-correo`, `DELETE clientes/me` | M-08 → `cliente/perfil.ts` (diálogo eliminar) |
| CLI-03 | `validar_datos_perfil`, `validar_datos_pago`, `guardar_cambios` | `clientes/me/validacion-*`, `PATCH clientes/me` | M-07 → `cliente/editar.ts` |
| EMP-01…04 | `ServicioEmpleados.*`, `consultar_roles` | `empleados`, `empleados/{id}`, `empleados/validacion`, `catalogo/roles` | M-12/13/14 → `gestion/listado.ts`, `formulario.ts`, `detalle.ts` |
| DIS-01…04 | `ServicioDistribuidores.*` | `distribuidores`, `distribuidores/{id}`, `distribuidores/validacion` | M-15/13/14 → ídem |
| CON-01/02 | `ServicioConsultas.consultar_listado`, `consultar_detalle` | `consultas/{tipo}`, `consultas/{tipo}/{id}` | M-16 → `admin/consultas.ts` |
| FAC-01 | `ServicioFacturacion.cargar_pago` | — (comando `cargar_pagos`) | — |
| DOM-01/02 | `validar_solicitud`, `registrar_solicitud_dominio`, `generar_y_enviar_solicitud_xml` | `dominios/solicitudes/*` | M-09 → `cliente/dominios.ts` |
| COM-01/02 | `ServicioComisiones.calcular_comision`, `generar_cheque` | — (comando `liquidar_comisiones`) | — |
| SOP-01 | `validar_ticket`, `registrar_ticket` | `tickets/validacion`, `POST tickets` | M-10 → `soporte/reportar.ts` |
| SOP-02/03 | `consultar_tickets_diario`, `marcar_resuelto`, `escalar_ticket` | `tickets/diarios`, `tickets/{id}/resolver`, `tickets/{id}/escalar` | M-17 → `soporte/bandeja.ts`, `soporte/ticket.ts` |
| MIG-01 | `simular_migracion`, `generar_log_simulacion`, `ejecutar_migracion`, `generar_reporte_final`, `cancelar_migracion` | `migraciones/*` | M-19 → `admin/migracion.ts` |
| RT04 | `ServicioContingencia.cambiar_algoritmo_cifrado`, `sincronizar_respaldo` (las llama el sistema) | — (solo el 202 con `enContingencia`) | Sin pantalla (D-26); aviso en `layout/banner-contingencia.ts` |

El detalle de cada flujo está en `docs/casos-de-uso.md` y el contrato JSON en `docs/api.md`.

### Ejemplo de recorrido completo: SOP-03, escalar un ticket

1. **Frontend.** `features/soporte/ticket.ts` → `core/api/soporte.api.ts` hace `POST /api/v1/tickets/{id}/escalar` con `{observacion}`.
2. **Web.** `web/urls.py` → `VistaEscalar` (`web/vistas.py`) valida el JSON con `ObservacionSerializer` y llama `servicio_soporte.escalar_ticket(id, id_empleado, observacion)`.
3. **Servicio.** `ServicioSoporteImpl.escalar_ticket` (`servicio/implementaciones/soporte.py`) busca el ticket con `RepositorioTicket` y el siguiente nivel con `RepositorioCatalogo`.
4. **Dominio.** `Ticket.escalar(...)` (`dominio/soporte.py`) devuelve `False` si el ticket ya está en el último nivel o resuelto. Si no, cambia de nivel y llama a `registrar_movimiento`.
5. **Persistencia.** `MapeadorTicket.actualizar` (`persistencia/mapeadores/ticket.py`) escribe en `ticket` y `movimiento_ticket`. Si la BD está caída, respalda el evento y la API responde 202.
6. **Respuesta.** `ResultadoOperacion{exito, mensaje}` llega en JSON y la pantalla muestra el mensaje.

---

## 5. Frontend (`frontend/src/app/`)

```
app.routes.ts              ← rutas raíz y guardas por rol
app.config.ts              ← providers (HTTP, interceptores, CSRF)
core/
├── api/dto.ts             ← los 21 DTO del modelo en TypeScript
├── api/*.api.ts           ← un cliente HTTP por servicio (acceso, clientes, empleados, …)
├── api/simulado/          ← modo simulado: el mismo contrato sin backend (environment.simularApi)
├── auth/sesion.store.ts   ← sesión del usuario (signals)
├── guardas.ts             ← sinSesion, autenticado, esCliente, operacion('X'), rol('Administrador')
├── interceptores.ts       ← 401 → /acceso, 403 → /no-autorizado, 202 → aviso de contingencia, 503
└── resultados.ts          ← lee exito/mensaje/errores de los DTO
features/                  ← una carpeta por actor; un componente por pantalla
├── acceso/                ← M-01 y callback OAuth
├── registro/              ← M-02, M-03, M-04 (+ store del asistente)
├── cliente/               ← M-05 inicio, M-06 perfil, M-07 editar, M-08 eliminar, M-09 dominios
├── soporte/               ← M-10 reportar, M-17 bandeja y detalle del ticket
├── gestion/               ← M-11 inicio, M-12/M-15 listado, M-13 formulario, M-14 detalle
└── admin/                 ← M-18 inicio, M-16 consultas, M-19 migración (M-20 retirada, D-26)
layout/                    ← shell (barra superior + menú lateral por rol), banner de contingencia
shared/                    ← componentes reutilizables (tabla, campos, formularios de pago y datos personales…)
```

**Cómo refleja el modelo:**

- Los DTO de `core/api/dto.ts` tienen los mismos nombres y campos que DC-SRV-01.
- Cada `*.api.ts` corresponde a un `ServicioX`.
- Las guardas `operacion('…')` usan las operaciones del `Rol` del dominio (p. ej. `GESTIONAR_EMPLEADOS`, `ATENDER_TICKETS`), que el backend envía en la sesión.
- El frontend no tiene reglas de negocio: solo muestra `mensaje` y `errores`. La única excepción es la vista previa del monto (RN-16), que el backend vuelve a calcular.

---

## 6. Base de datos

| Archivo | Uso |
|---|---|
| `docs/schema.sql` | Esquema ER-PER-01. Docker lo carga al crear el volumen. |
| `docs/seed_dev.sql` | Catálogos (paquetes, planes, roles, niveles, franquicias) y empleados de prueba |
| `docs/base-de-datos.md` | Explicación tabla por tabla |
| `docs/diagramas/ER-PER-01.png` | Diagrama entidad-relación |

**Herencia:** `usuario` es la tabla padre de `cliente`, `empleado` y `distribuidor` (Class Table Inheritance).

**Conexión desde DBeaver.** La base ya está publicada en el puerto **5433** del equipo (`docker-compose.yml`, servicio `db`):

| Campo | Valor |
|---|---|
| Host | `localhost` |
| Puerto | `5433` |
| Base de datos | `chibchaweb` |
| Usuario | `chibcha` |
| Contraseña | `chibcha123` |

Son los valores por defecto. Si el `.env` define `POSTGRES_DB`, `POSTGRES_USER` o `POSTGRES_PASSWORD`, se usan esos.

---

## 7. Pruebas (para mostrar que funciona)

| Tipo | Ubicación | Comando |
|---|---|---|
| Dominio, sin BD | `backend/tests/dominio/` | `cd backend && pytest tests/dominio` |
| Servicio con repositorios en memoria | `backend/tests/servicio/` + `tests/falsos.py` | `pytest tests/servicio` |
| Persistencia contra PostgreSQL | `backend/tests/persistencia/` | `pytest tests/persistencia` |
| API, integración por CU | `backend/tests/web/test_api.py` | `pytest tests/web` |
| Comandos programados | `backend/tests/tareas/` | `pytest tests/tareas` |
| Caída real de la BD (RT04) | `backend/tests/caida_bd/` | `pytest tests/caida_bd` |
| Conformidad con el modelo | `backend/tests/dominio/test_conformidad.py` | — |
| Capas | `backend/.importlinter` | `lint-imports` |
| Frontend unitarias | `frontend/src/**/*.spec.ts` | `cd frontend && ng test --watch=false` |
| E2E por CU (Playwright) | `frontend/e2e/*.spec.ts` | `cd frontend && npm run e2e` |

Estado al cierre del refactor: backend 558, frontend 224, e2e 73. Todo pasa.

---

## 8. Documentos de respaldo

| Si preguntan… | Abrir |
|---|---|
| Por qué una decisión técnica o de modelado | `docs/decisiones.md` (M-01…M-14, D-01…D-25) |
| Qué cambió con la corrección del docente | `docs/correcciones-revhad6.md` |
| La revisión de conformidad código ↔ modelo | `docs/reporte-conformidad.md` |
| Reglas de negocio (RN-xx) | `docs/reglas-negocio.md` |
| Herencias, realizaciones y patrones | `docs/modelo/relaciones.md` |
| Arquitectura y flujo de una petición | `docs/arquitectura.md` |
