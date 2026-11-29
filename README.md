# ChibchaWeb

> Plataforma web para la gestión y contratación de servicios de hosting: clientes, empleados, distribuidores, suscripciones, pagos, comisiones y soporte técnico.
>
> Prototipo funcional del proyecto semestral de **Fundamentos de Ingeniería de Software** y del proyecto de **Bases de Datos Avanzadas** — Universidad Distrital Francisco José de Caldas, 2026-III.

---

## 📋 Tabla de contenidos

- [Descripción general](#-descripción-general)
- [Alcance funcional](#-alcance-funcional)
- [Arquitectura y tecnologías](#️-arquitectura-y-tecnologías)
- [Requisitos previos](#-requisitos-previos)
- [Instalación y despliegue](#-instalación-y-despliegue)
- [Servicios y puertos](#-servicios-y-puertos)
- [Configuración](#️-configuración)
- [Base de datos](#️-base-de-datos)
- [Acceso en desarrollo](#-acceso-en-desarrollo)
- [Pruebas y verificación](#-pruebas-y-verificación)
- [Tareas programadas](#-tareas-programadas)
- [Solución de problemas comunes](#-solución-de-problemas-comunes)
- [Documentación](#-documentación)
- [Autores](#-autores)

---

## 📖 Descripción general

ChibchaWeb es una empresa ficticia de hosting web con clientes en Colombia y países vecinos. El sistema administra el ciclo completo de un cliente de hosting: registro, contratación de un sitio, pagos y renovaciones, comisiones para distribuidores y atención de tickets de soporte.

El repositorio es un **monorepo** con tres piezas principales:

- **Frontend Angular** para clientes, empleados, distribuidores y personal de soporte.
- **API REST en Django/DRF** organizada por capas (web → servicio → dominio ← persistencia/adaptadores).
- **PostgreSQL 16** como fuente de verdad del esquema y de buena parte de las reglas de negocio (restricciones, triggers, procedimientos, roles, cifrado y auditoría).

> **Nota sobre la rama `base-datos`:** el alcance actual está centrado en la entrega de Bases de Datos Avanzadas. Los módulos de dominios y migración de datos legados del prototipo de FIS **no están expuestos** en la API ni en el frontend de esta rama.

---

## 🎯 Alcance funcional

- **Autenticación:** inicio de sesión con OAuth 2.0 / OIDC y registro de clientes.
- **Clientes:** perfil, direcciones, tarjeta, paquete/plan, sitios y suscripciones.
- **Empleados y distribuidores:** altas, modificaciones, bajas lógicas, roles y permisos.
- **Consultas:** vistas resumidas y detalladas de clientes, empleados, distribuidores y tickets.
- **Facturación:** contratación de hosting, renovaciones automáticas y registro de pagos.
- **Comisiones:** cálculo mensual, registro de cheques y portal del distribuidor.
- **Soporte:** registro de tickets, bandeja por nivel, escalamiento y resolución.
- **Contingencia (RT04):** si la base de datos falla, los eventos se respaldan en un archivo plano cifrado y la API responde `503 CONTINGENCIA`.
- **Base de datos:** reglas de negocio en SQL, permisos por rol, cifrado de tarjetas con `pgcrypto` y auditoría inalterable.

---

## 🛠️ Arquitectura y tecnologías

| Capa / componente | Ubicación | Tecnología |
|---|---|---|
| Frontend | `frontend/` | Angular 22 standalone, TypeScript, SCSS, Vitest y Playwright |
| API web | `backend/chibchaweb/web/` | Django REST Framework, JSON en `camelCase` |
| Servicios | `backend/chibchaweb/servicio/` | Python 3.12, DTOs y orquestación de casos de uso |
| Dominio | `backend/chibchaweb/dominio/` | Python puro, sin Django ni DRF |
| Persistencia | `backend/chibchaweb/persistencia/` | Modelos Django `managed = False` y SQL/PLpgSQL |
| Adaptadores | `backend/chibchaweb/adaptadores/` | OAuth, pasarela de pagos y versiones simuladas |
| Base de datos | `database/` | PostgreSQL 16 + `pgcrypto` |
| Tareas | `backend/chibchaweb/tareas/` | Management commands + `supercronic` |
| Infraestructura | raíz del repositorio | Docker Compose y nginx para producción |

```mermaid
flowchart LR
  FE[Angular 22] -- HTTP/JSON --> WEB[web · vistas DRF]
  WEB -- DTO --> SRV[servicio]
  SRV --> DOM[dominio]
  PER[persistencia · mapeadores] -. implementa .-> DOM
  ADP[adaptadores] -. implementa .-> DOM
  PER --- DB[(PostgreSQL 16)]
```

La regla de capas se verifica con `import-linter` (`backend/.importlinter`). El servicio solo conoce el dominio y sus interfaces; la persistencia y los adaptadores las implementan; la capa web solo conoce servicios y DTO. El único lugar que conoce todas las capas es `backend/config/contenedor.py`.

El esquema **no se crea con migraciones de Django**: los modelos son `managed = False` y las tablas, restricciones, triggers y procedimientos viven en `database/`.

---

## ⚙️ Requisitos previos

Para ejecutar el proyecto de manera local necesitas:

- **Git**
- **Docker Engine** y **Docker Compose v2**
- Una versión reciente de Docker Compose que soporte la etiqueta `!override` (necesaria solo si usas el ejemplo de `docker-compose.override.yml`)

### 1. Verificar si Docker está instalado

```bash
docker --version
docker compose version
```

### 2. Verificar que el servicio esté activo (Linux)

```bash
sudo systemctl status docker
```

Si el estado aparece como `inactive`, inícialo con:

```bash
sudo systemctl start docker
```

### 3. Instalar Docker (si no lo tienes)

- **Ejemplo en Fedora:**

  ```bash
  sudo dnf config-manager addrepo --from-repofile https://download.docker.com/linux/fedora/docker-ce.repo
  sudo dnf install docker-ce docker-ce-cli containerd.io docker-compose-plugin
  ```

- **Otros sistemas operativos:** consulta la [documentación oficial de Docker](https://docs.docker.com/get-docker/).

> No necesitas instalar Python, Node ni PostgreSQL en el equipo para el flujo con Docker.

---

## 🚀 Instalación y despliegue

### 1. Clonar el repositorio

```bash
git clone https://github.com/StexRoles0/ChibchaWeb.git
cd ChibchaWeb
```

### 2. Configurar variables de entorno (opcional)

El `docker-compose.yml` funciona sin `.env` porque todos los valores tienen un valor por defecto de desarrollo. Si necesitas cambiarlos:

```bash
cp .env.example .env
```

El archivo `.env` está ignorado por Git. No subas secretos reales al repositorio.

### 3. Levantar los servicios

**Todo el proyecto (Frontend + Backend + Tareas + Base de datos):**

```bash
docker compose up -d --build
```

**Únicamente la base de datos:**

```bash
docker compose up -d db
```

**Ver logs de un servicio:**

```bash
docker compose logs -f backend
docker compose logs -f frontend
```

**Detener los servicios:**

```bash
docker compose down
```

> ⚠️ **No ejecutes `docker compose down -v`** salvo que quieras borrar el volumen de PostgreSQL y el de `node_modules` del frontend. Para reiniciar solo los datos de la base, usa `00_reset.sql` (ver [Base de datos](#️-base-de-datos)).

### 4. Abrir la aplicación

- Frontend: <http://localhost:4200>
- API: <http://localhost:8000/api/v1>
- PostgreSQL desde el host: `localhost:5433` (DBeaver, psql, etc.)

---

## 🌐 Servicios y puertos

| Servicio | Puerto en el host | Descripción |
|---|---:|---|
| `db` | `5433` → `5432` | PostgreSQL 16. Dentro de Docker se accede como `db:5432`. |
| `backend` | `8000` | API REST en `/api/v1`. |
| `frontend` | `4200` | Servidor de desarrollo de Angular. |
| `frontend_prod` | `8080` → `80` | Build de producción servido por nginx. Solo con el perfil `prod`. |
| `tareas` | — | Contenedor sin puerto; ejecuta las tareas programadas con `supercronic`. |

Para levantar la versión de producción del frontend:

```bash
docker compose --profile prod up -d --build frontend_prod
```

---

## ⚙️ Configuración

Las variables principales están documentadas en `.env.example`. Las más relevantes:

| Variable | Valor por defecto | Para qué |
|---|---|---|
| `POSTGRES_DB` | `chibchaweb` | Nombre de la base de datos. |
| `POSTGRES_USER` | `chibcha` | Usuario de PostgreSQL. |
| `POSTGRES_PASSWORD` | `chibcha123` | Clave de PostgreSQL (solo desarrollo). |
| `POSTGRES_PORT` | `5433` | Puerto de PostgreSQL publicado en el host. |
| `DJANGO_SECRET_KEY` | Clave de desarrollo | Firma de sesiones y CSRF. |
| `DJANGO_DEBUG` | `True` | Modo depuración. En producción debe ser `False`. |
| `DATABASE_URL` | `postgres://chibcha:chibcha123@db:5432/chibchaweb` | Conexión del backend a PostgreSQL. |
| `CLAVE_CIFRADO` | Clave de desarrollo | Cifrado del respaldo de contingencia (32 bytes en base64). |
| `ALGORITMO_CIFRADO` | `AES` | Algoritmo activo del respaldo: `AES`, `ChaCha20`, `Camellia` o `Twofish`. |
| `SIMULAR_EXTERNOS` | `true` | Usa adaptadores simulados de OAuth y pagos en desarrollo. |
| `OIDC_CLIENT_ID` / `OIDC_CLIENT_SECRET` | vacío | Credenciales del proveedor OIDC real. |
| `CLAVE_PGP` | `chibcha-demo-2026` | Clave de `pgcrypto` para las tarjetas de la semilla. |

> **Producción:** cambia `DJANGO_SECRET_KEY`, `CLAVE_CIFRADO` y `CLAVE_PGP`; pon `DJANGO_DEBUG=False` y `SIMULAR_EXTERNOS=false`; configura OIDC y sirve la aplicación detrás de HTTPS. Las cookies de sesión y CSRF solo viajan por HTTPS cuando `DEBUG=False`.

---

## 🗄️ Base de datos

La base de datos es PostgreSQL 16 con la extensión `pgcrypto`. La carpeta `database/` es la fuente de verdad del esquema.

| Script | Contenido |
|---|---|
| `01_create.sql` | Esquema base: 21 tablas, PK, FK, `UNIQUE`, `CHECK`, índices y comentarios. |
| `02_datos.sql` | Datos de prueba: 19 usuarios, 10 suscripciones, 26 pagos y tarjetas cifradas. |
| `03_procedimientos_triggers.sql` | Funciones de trigger, procedimientos (`pr_contratar_hosting`, `pr_registrar_renovacion`, `pr_calcular_comisiones`, `pr_escalar_ticket`), vistas y vista materializada. |
| `05_roles.sql` | Roles `NOLOGIN`, usuarios de aplicación y permisos por rol. |
| `08_cifrado.sql` | Cifrado AES-256, rotación de clave y función de tarjeta enmascarada. |
| `11_auditoria.sql` | Tabla de auditoría inalterable, triggers y RLS. |
| `06_datos_volumen.sql` | Datos de volumen para pruebas de rendimiento. |
| `rendimiento_consultas.sql` | `EXPLAIN (ANALYZE, BUFFERS)` de consultas críticas. |
| `pruebas.sql` | Batería automática de restricciones, procedimientos, triggers, roles, índices y vistas. |
| `probar.sh` | Crea una BD temporal, aplica los scripts y corre `pruebas.sql`. |
| `00_reset.sql` | Vuelve a aplicar `01` → `02` → `03` → `05` sobre la BD actual. |
| `04_pruebas.sql` | Demostración manual, sentencia por sentencia. |

### Primer arranque y reinicio

El servicio `db` monta `01`, `02`, `03`, `05`, `08` y `11` en `/docker-entrypoint-initdb.d/`. PostgreSQL los ejecuta **solo cuando el volumen está vacío**.

Para reiniciar la base sin borrar el volumen:

```bash
docker compose exec db psql -U chibcha -d chibchaweb -f /database/00_reset.sql
```

> `00_reset.sql` reaplica `01` → `02` → `03` → `05`. Si después del reinicio necesitas los objetos de cifrado y auditoría, ejecuta también `08_cifrado.sql` y `11_auditoria.sql`.

Para borrar el volumen y recrear todo desde cero:

```bash
docker compose down -v
docker compose up -d db
```

### Pruebas automáticas de la base de datos

```bash
docker compose exec db bash /database/probar.sh
```

El script crea una base temporal (`chibchaweb_pruebas_<pid>`), no toca la base de desarrollo y la elimina al terminar. Ejemplo de salida:

```text
== BD temporal chibchaweb_pruebas_12345
== Aplicando 01 → 02 → 03 → 05
== Pruebas
          grupo           | pasaron | fallaron
--------------------------+---------+----------
 Restricciones            |      14 |        0
 RF-07 contratar hosting  |       7 |        0
 RF-08 renovación         |       6 |        0
 RF-09 comisiones         |       4 |        0
 RF-14 escalar ticket     |       5 |        0
 ...
```

La batería también cubre RN-11 a RN-19, RNF-03, los índices de T04 y las vistas de T05.

### Datos de volumen y rendimiento

```bash
# Datos de volumen (solo una vez, después de un reset)
docker compose exec db psql -U chibcha -d chibchaweb -v ON_ERROR_STOP=1 -f /database/06_datos_volumen.sql

# Planes de ejecución de las consultas críticas
docker compose exec db psql -U chibcha -d chibchaweb -f /database/rendimiento_consultas.sql
```

### Seguridad y cifrado

- El número de tarjeta se cifra en la base con `pgcrypto` (`pgp_sym_encrypt`, AES-256) y solo se guardan los últimos cuatro dígitos.
- El código de seguridad **no se almacena**.
- `05_roles.sql` aplica permisos por rol; `08_cifrado.sql` agrega rotación de clave y enmascaramiento; `11_auditoria.sql` registra cambios en tablas sensibles.
- Los scripts `database/respaldo.sh` y `database/restaurar.sh` (T10) usan `pg_dump`/`pg_restore` y conservan los últimos 7 respaldos.

---

## 🔐 Acceso en desarrollo

Con `SIMULAR_EXTERNOS=true`, el login no llama a un proveedor real: el campo **correo de prueba** de la pantalla de acceso envía el código `dev:<correo>`.

| Rol | Correo de prueba |
|---|---|
| Administrador | `mrincon@chibchaweb.co` |
| Gestión | `jforero@chibchaweb.co` |
| Soporte | `pcardenas@chibchaweb.co` |
| Cliente | `laura.mendez@gmail.com` |
| Cliente con tarjeta vencida | `diego.alarcon@outlook.com` |
| Distribuidor | `contacto@hostlatam.co` |

Cualquier otro correo pasa por el flujo de registro. El campo de correo de prueba solo aparece en desarrollo.

---

## 🧪 Pruebas y verificación

### Backend

```bash
# Toda la suite (incluye pruebas contra PostgreSQL)
docker compose exec backend pytest -q

# Solo dominio: rápido, sin base de datos
docker compose exec backend pytest tests/dominio -q

# Arquitectura por capas
docker compose exec backend lint-imports

# Estilo y formato
docker compose exec backend ruff check .
docker compose exec backend ruff format --check .
```

### Frontend

```bash
# Pruebas unitarias (Vitest)
docker compose exec frontend npx ng test --watch=false

# Linter
docker compose exec frontend npx ng lint
```

### Base de datos

```bash
docker compose exec db bash /database/probar.sh
```

### End-to-end

La suite Playwright está en `frontend/e2e/` y el entorno aislado en `docker-compose.e2e.yml` (proyecto `chibchaweb_e2e`, puertos `14200` y `18000`). Antes de ejecutarla, revisa que las rutas de `schema.sql` y `seed_dev.sql` del compose apunten a `docs/historico/`, que es donde están hoy esos archivos.

```bash
cd frontend
npm install
npm run e2e
```

---

## ⏰ Tareas programadas

El contenedor `tareas` usa `supercronic` con el archivo `backend/crontab`:

| Comando | Programación | Qué hace |
|---|---|---|
| `python manage.py cargar_pagos` | Todos los días a las 02:00 | Renueva las suscripciones vencidas (RF-08). |
| `python manage.py calcular_comisiones` | Día 1 de cada mes a las 03:00 | Liquida las comisiones del mes anterior (RF-09). |

También puedes ejecutarlos manualmente:

```bash
docker compose exec backend python manage.py cargar_pagos --fecha 2026-12-01
docker compose exec backend python manage.py calcular_comisiones --mes 2026-11
```

El cheque de cada comisión se registra a mano desde la API (`POST /comisiones/{id}/cheque`); no hay tarea programada para generarlo.

---

## 🔧 Solución de problemas comunes

### Error: puerto en uso (`address already in use`)

Si al ejecutar `docker compose up -d --build` un servicio falla con un error similar a:

```text
Error response from daemon: failed to bind host port 0.0.0.0:4200/tcp: address already in use
```

otro proceso local ya está ocupando el puerto. Puedes detener ese proceso o cambiar los puertos localmente **sin modificar el `docker-compose.yml` original**:

1. Crea un archivo `docker-compose.override.yml` en la raíz del proyecto (está ignorado por Git):

   ```bash
   nano docker-compose.override.yml
   ```

2. Define el nuevo mapeo de puertos con `!override`:

   ```yaml
   services:
     db:
       volumes:
         - ./database:/database:ro
     frontend:
       ports: !override
         - "4201:4200"
   ```

3. Vuelve a levantar los contenedores:

   ```bash
   docker compose up -d
   ```

### Los cambios en los scripts SQL no se reflejan

PostgreSQL solo ejecuta los scripts de `/docker-entrypoint-initdb.d/` cuando el volumen está vacío. Si cambiaste un `.sql`, reinicia los datos con:

```bash
docker compose exec db psql -U chibcha -d chibchaweb -f /database/00_reset.sql
```

Si el cambio afecta la estructura del volumen o quieres empezar de cero:

```bash
docker compose down -v
docker compose up -d db
```

### Error 403 de CSRF al usar el frontend

El frontend debe hablar con la API a través del proxy (`/api`), no abriendo el backend directamente desde otro origen. En desarrollo, `proxy.conf.json` apunta a `http://localhost:8000` sin reescribir el `Host`; en Docker, `proxy.conf.docker.json` apunta a `http://backend:8000`.

Si usas otro puerto para el frontend, agrega ese origen a `CSRF_TRUSTED_ORIGINS` o usa el proxy.

### El backend no conecta con la base de datos

Revisa que `db` esté saludable y luego los logs:

```bash
docker compose ps
docker compose logs -f db
docker compose logs -f backend
```

El backend espera el `healthcheck` de PostgreSQL antes de arrancar.

### Pérdida de datos al bajar los contenedores

`docker compose down` conserva los volúmenes. `docker compose down -v` los elimina, incluido el volumen `datos_bd` de PostgreSQL. Úsalo solo cuando quieras recrear la base desde cero.

---

## 📚 Documentación

| Documento | Contenido |
|---|---|
| `docs/arquitectura.md` | Capas, dependencias, flujo de una petición y transacciones. |
| `docs/api.md` | Contrato REST v1: rutas, DTO y códigos de error. En esta rama manda `docs/bd/adaptacion-bd.md`. |
| `docs/bd/adaptacion-bd.md` | Cambios de la rama `base-datos` sobre el prototipo de FIS: alcance, roles, contrato y pantallas. |
| `docs/reglas-negocio.md` | Tarifas, descuentos, validaciones, estados y comisiones. |
| `docs/casos-de-uso.md` | Casos de uso, actores y trazabilidad. |
| `docs/base-de-datos.md` | Modelo relacional, scripts y patrones de mapeo. |
| `docs/bd/diccionario-datos.md` | Diccionario de tablas, columnas, restricciones y roles. |
| `docs/bd/seguridad.md` | RLS, permisos y usuarios de base de datos. |
| `docs/bd/rendimiento.md` | Índices, datos de volumen y planes de ejecución. |
| `docs/bd/cifrado.md` | Cifrado de tarjetas y rotación de claves. |
| `docs/decisiones.md` | Decisiones técnicas y su justificación. |
| `docs/plan-implementacion.md` | Fases, orden de trabajo y avance. |
| `docs/ui.md` | Pantallas, rutas y navegación por rol. |
| `backend/CLAUDE.md` | Convenciones y estructura del backend. |
| `frontend/CLAUDE.md` | Convenciones y estructura del frontend. |

---

## 👥 Autores

- **Steven Navarro Parrales** — [@StexRoles0](https://github.com/StexRoles0)
- **Ana** — [@AnaTuPatrona](https://github.com/AnaTuPatrona)
- **Óscar** — [@Racsok](https://github.com/Racsok)

Proyecto académico de la **Universidad Distrital Francisco José de Caldas**, 2026-III.
