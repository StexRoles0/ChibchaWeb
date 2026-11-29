# ChibchaWeb

> **[Espacio para descripción breve del proyecto]**  
> *Ejemplo: Plataforma web para la gestión y contratación de servicios de hosting, dominios y soporte técnico.*

---

## 📋 Tabla de contenidos

- [Descripción general](#-descripción-general)
- [Arquitectura y tecnologías](#-arquitectura-y-tecnologías)
- [Requisitos previos](#-requisitos-previos)
- [Instalación y despliegue](#-instalación-y-despliegue)
- [Verificación y pruebas de base de datos](#-verificación-y-pruebas-de-base-de-datos)
- [Solución de problemas comunes](#-solución-de-problemas-comunes)
- [Autores](#-autores)

---

## 📖 Descripción general

<!-- TODO: Agregar contexto del proyecto, alcance, objetivos o enlaces a documentación adicional -->

---

## 🛠️ Arquitectura y tecnologías

<!-- TODO: Completar con el stack exacto usado en cada servicio -->

* **Base de datos:** PostgreSQL
* **Backend:** (`chibchaweb-backend`)
* **Tareas / Worker:** (`chibchaweb-tareas`)
* **Frontend:** (`chibchaweb-frontend` — puerto por defecto `4200`)
* **Infraestructura:** Docker & Docker Compose

---

## ⚙️ Requisitos previos

Para ejecutar el proyecto de manera local necesitas tener instalados **Git**, **Docker** y **Docker Compose**.

### 1. Verificar si Docker está instalado

```bash
docker --version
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

* **Ejemplo en Fedora:**
  ```bash
  sudo dnf config-manager addrepo --from-repofile https://download.docker.com/linux/fedora/docker-ce.repo
  sudo dnf install docker-ce docker-ce-cli containerd.io docker-compose-plugin
  ```
* **Otros sistemas operativos:** Consulta la [documentación oficial de Docker](https://docs.docker.com/get-docker/).

---

## 🚀 Instalación y despliegue

### 1. Clonar el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd chibchaweb
```

### 2. Levantar los servicios

Tienes dos opciones según lo que necesites ejecutar:

* **Levantar todo el proyecto (Frontend + Backend + Tareas + Base de datos):**
  ```bash
  docker compose up -d --build
  ```

* **Levantar únicamente la base de datos:**
  ```bash
  docker compose up -d db
  ```

---

## 🧪 Verificación y pruebas de base de datos

Para validar que el esquema, las restricciones y los procedimientos almacenados de la base de datos se crearon correctamente, ejecuta el script de pruebas incluido en la carpeta `database`:

```bash
docker compose exec db bash /database/probar.sh
```

> **Nota:** Este comando requiere que el volumen `./database:/database:ro` esté montado en el servicio `db` (ya sea en `docker-compose.yml` o en tu archivo local `docker-compose.override.yml`).

Ejemplo de salida esperada:

```text
== BD temporal chibchaweb_pruebas_57
== Aplicando 01 → 02 → 03 → 05
== Pruebas
          grupo           | pasaron | fallaron 
--------------------------+---------+----------
 Restricciones            |      14 |        0
 RF-07 contratar hosting  |       7 |        0
 RF-08 renovación         |       6 |        0
```

---

## 🔧 Solución de problemas comunes

### Error: Puerto en uso (`address already in use`)

Si al ejecutar `docker compose up -d --build` el contenedor del frontend (o cualquier otro servicio) falla con un error similar a:

```text
Error response from daemon: failed to bind host port 0.0.0.0:4200/tcp: address already in use
```

Significa que otro proceso local ya está ocupando el puerto `4200`. Puedes detener ese proceso o **cambiar los puertos localmente sin modificar el `docker-compose.yml` original** (evitando subir conflictos al repositorio):

1. Crea un archivo `docker-compose.override.yml` en la raíz del proyecto (este archivo debe estar incluido en `.gitignore`):
   ```bash
   nano docker-compose.override.yml
   ```

2. Define el nuevo mapeo de puertos usando `!override` y monta los volúmenes locales necesarios:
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

---

## 👥 Autores

<!-- TODO: Agregar integrantes del equipo y enlaces a GitHub -->