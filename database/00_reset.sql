-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas
-- 00_reset.sql — vuelve a crear la BD desde cero, en orden:
--   01_create.sql → 02_datos.sql → 03_procedimientos_triggers.sql → 05_roles.sql
--
-- Borra todas las tablas y sus datos (01_create.sql hace DROP ... CASCADE).
-- Las funciones, los procedimientos y los roles se reemplazan, así que se
-- puede ejecutar las veces que se quiera. 04_pruebas.sql no se incluye:
-- se corre aparte, sentencia por sentencia.
--
-- Uso (psql, no pgAdmin: \ir es un metacomando de psql):
--   Con Docker:  docker compose exec db psql -U chibcha -d chibchaweb -f /database/00_reset.sql
--   En local:    psql -h localhost -p 5433 -U chibcha -d chibchaweb -f database/00_reset.sql
-- =====================================================================

\set ON_ERROR_STOP on
\echo '01_create.sql'
\ir 01_create.sql
\echo '02_datos.sql'
\ir 02_datos.sql
\echo '03_procedimientos_triggers.sql'
\ir 03_procedimientos_triggers.sql
\echo '05_roles.sql'
\ir 05_roles.sql
\echo 'BD reiniciada'
