# Decisiones

Cada decisión nueva se agrega al final con su número.

## Modelado (cerradas con la corrección RevHAD6; ya están en EA y en el documento)

| # | Decisión | Motivo |
|---|---|---|
| M-01 | **Tres capas en el modelo**: Servicio (solo interfaces + DTO), Dominio (áreas de negocio + Integraciones Externas + Adaptadores + Repositorios) y Persistencia (Mapeadores). Dependencia Servicio → Dominio a nivel de paquete. | Observación del docente: el servicio no debe conocer la persistencia. |
| M-02 | **Repositorios en su propio paquete del dominio**, realizados por los mapeadores. `Repositorio<T>` plantilla con «bind». | Separated Interface + Repository. |
| M-03 | **Adaptadores dentro del dominio**, sin modelar el lado externo (adaptee). | Decisión de Steven; el patrón queda visible sin dibujar API ajenas. |
| M-04 | **Servicio modelado solo como interfaces** `ServicioX` (11), sin atributos ni implementación. Operaciones = acciones del sistema en los diagramas de actividad; parámetros y retornos = objetos de esos diagramas convertidos en DTO (21). | Observación del docente; trazabilidad DA → servicio. |
| M-05 | **Retorno `Boolean`** en las operaciones del dominio que pueden fallar por regla; `void` en las demás. Sin getters ni setters; colecciones con métodos propios. | Criterio acordado en la corrección. |
| M-06 | **Política de cobro en `Suscripcion`**: estado, `intentosFallidos`, `fechaProximoIntento`; tres reintentos cada tres días y suspensión al cuarto fallo con aviso por `Notificador`. | Especificación corregida (sección 3). |
| M-07 | **Liquidación en `Distribuidor.liquidar`**, diaria con periodo mensual (`fechaProximaLiquidacion`) y contador `intentosLiquidacion` para avisar al administrador. Categoría como estrategia asociada (`-categoria`). | Especificación corregida. |
| M-08 | **Contingencia en `Mapeador`** (`#gestor`, `#respaldar`): toda escritura que falla se respalda. La migración se revierte con `UnidadDeTrabajo`. `restaurar(contenido)` en los repositorios de Usuario, Suscripcion, Comision, SolicitudDominio y Ticket. | Los DA aplican contingencia a todas las escrituras (tickets incluidos). |
| M-09 | **GestorContingencia con un solo algoritmo activo**; cambiarlo vuelve a cifrar los pendientes. | Evita tener los cuatro algoritmos instanciados y archivos mezclados. |
| M-10 | **Factory Method parametrizado**: un único `CreadorRegistroLegado.crearRegistro(tipo, datos)`. | Corrección del docente; los creadores concretos sobraban. |
| M-11 | **Dominios:** no se modela la respuesta del registrador; `SitioWeb` no guarda dominio propio; envío fallido → `PENDIENTE_REENVIO`. | Especificación corregida. |
| M-12 | **CON los invoca el Administrador** (M-16) y los incluyen EMP y DIS. El tipo de entidad es un `String`. | Especificación corregida; se quitó el enum. |
| M-13 | **Bloqueo de acceso tras tres intentos** controlado en la sesión, no en el dominio. | El intento falla antes de saber quién es el usuario. |
| M-14 | Código de seguridad nunca persistido ni respaldado. `Comision` guarda categoría y porcentaje aplicados; `Cheque` copia el beneficiario. | Constancia histórica y seguridad. |

## Técnicas (implementación)

| # | Decisión | Motivo |
|---|---|---|
| D-01 | Stack: **Docker** (Compose: db, backend, frontend, tareas), **Django 5 + DRF**, **Angular 18+**, **PostgreSQL 16**. | Sección 12 del documento. |
| D-02 | **Contenedor manual** en `config/contenedor.py`, sin biblioteca de DI. | Con 11 servicios alcanza y es fácil de revisar. |
| D-03 | **Esquema SQL como fuente de verdad**; ORM `managed=False`, sin migraciones de Django para el negocio. | El modelo ER ya está aprobado. |
| D-04 | **Sesión de Django + CSRF** en lugar de JWT. | Mismo origen y cookie HttpOnly; guarda la identidad pendiente y el contador de intentos. |
| D-05 | **OIDC con Google** (`AdaptadorOAuth` con `authlib`). En desarrollo, `ProveedorSimulado`: el código `dev:<correo>` devuelve una identidad verificada con `sub = "dev\|<correo>"`; `dev:falla` simula un fallo (para probar el bloqueo). | Probar sin credenciales. |
| D-06 | **Adaptadores simulados** en `adaptadores/simulados.py`. Validador: rechaza tarjetas que terminan en `0002`. Pasarela: rechaza las que terminan en `0341`, devuelve `REF-<uuid8>` en otro caso. Registrador: falla (red) si el dominio contiene `caida`. Fuente legada: `backend/datos_legados/*.csv`. Notificador: `NotificadorConsola` escribe en el log. | Flujos alternos y e2e. |
| D-07 | **Cifrado** con bibliotecas: `cryptography` (AES-256-GCM, ChaCha20-Poly1305, Camellia-256-CBC + HMAC) y `twofish` (bloque en CTR + HMAC dentro de `CifradoTwofish`). Formato `nonce‖cifrado‖tag` en base64. Clave en `CLAVE_CIFRADO`. | El documento lo fija. Si `twofish` no compila, avisar antes de cambiar a `pycryptodomex`. |
| D-08 | **Tarjeta en BD** cifrada con AES-256-GCM por el mapeador (no depende del algoritmo del gestor). | El gestor de contingencia solo cifra el respaldo. |
| D-09 | **Montos con `Decimal`**, en JSON como string. | Sin errores de redondeo. |
| D-10 | **Tareas como management commands** (`cargar_pagos`, `liquidar_comisiones`) programadas con `supercronic` en el contenedor `tareas`. | Actor Programador de tareas. |
| D-11 | **Transacción por petición** con `@transaccional` en la vista o el comando. `UnidadDeTrabajo` solo en la migración. | El servicio no importa `django.db`. |
| D-12 | **Excepciones de código** (no están en el diagrama): `ErrorDominio` ← `NoEncontradoError`, `ContingenciaActivaError`. Las reglas de negocio no usan excepciones (M-05). | Traducción uniforme a HTTP y aviso de contingencia sin que el servicio conozca el mapeador. |
| D-13 | **Implementación del servicio** en `ServicioXImpl(ServicioX)`, fuera del modelo. | El modelo solo tiene interfaces (M-04). |
| D-14 | `pais` de las direcciones = `"Colombia"` por defecto. | `DatosPerfil`/`DatosPago` no tienen país y la columna es `NOT NULL`. |
| D-15 | Angular **standalone + signals**, estilos propios con los tokens de `ui.md`, sin Angular Material. | Parecerse a los mockups. |
| D-16 | Pruebas: `pytest` + `pytest-django`; dominio sin BD; servicios con repositorios en memoria; integración contra PostgreSQL. Frontend: unidades con el runner de Angular y Playwright para e2e. | Pirámide alineada con las capas. |
| D-17 | El filtro por texto de los listados (M-12, M-15, M-16) se hace en el frontend. | `consultarListado(tipoEntidad)` no recibe filtro. |
