# Archivos históricos

Estos archivos son del prototipo de Fundamentos de Ingeniería de Software (FIS) y **ya no describen la base de datos** de la rama `base-datos`. Se conservan solo como referencia.

| Archivo | Qué era |
|---|---|
| `schema.sql` | Esquema ER-PER-01 de FIS: 24 tablas, con `solicitud_dominio`, `proceso_migracion` y `entrada_log`. |
| `seed_dev.sql` | Datos de desarrollo de FIS para ese esquema. |

La fuente de verdad del esquema es `database/` (ver [`docs/base-de-datos.md`](../base-de-datos.md)). La copia `database/ER-PER-01_chibchaweb.sql`, que era idéntica a `schema.sql`, se eliminó. El modelo físico nuevo se hace en EA en la tarea T01.
