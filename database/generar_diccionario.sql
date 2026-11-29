-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas
-- generar_diccionario.sql — genera las tablas de columnas de
-- docs/bd/diccionario-datos.md a partir del catálogo de PostgreSQL
-- (information_schema, pg_constraint, pg_index, pg_trigger y los COMMENT ON
-- de 01_create.sql). Solo lee: no cambia nada.
--
-- Uso (desde la raíz del repositorio, con la BD levantada):
--   psql -h localhost -p 5433 -U chibcha -d chibchaweb -At -f database/generar_diccionario.sql
-- =====================================================================

\set QUIET on
\set ON_ERROR_STOP on

-- Función temporal (solo vive en esta sesión): deja un CHECK legible
-- quitando las conversiones de tipo que agrega pg_get_constraintdef.
CREATE OR REPLACE FUNCTION pg_temp.fn_limpiar(p_def TEXT) RETURNS TEXT
LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
    v_antes TEXT;
BEGIN
    IF p_def IS NULL THEN
        RETURN NULL;
    END IF;
    -- 1. quita las conversiones de tipo (::text, ::character varying, ...)
    p_def := regexp_replace(p_def, '::(character varying|text|numeric|integer|smallint|date|regclass)(\[\])?', '', 'g');
    -- 2. quita los paréntesis alrededor de un solo nombre o literal: (nombre) → nombre
    --    (no toca las llamadas a funciones, como nextval('...'))
    LOOP
        v_antes := p_def;
        p_def := regexp_replace(p_def, '(^|[^a-z_0-9])\(([a-z_0-9]+|''[^'']*'')\)', '\1\2', 'g');
        EXIT WHEN p_def = v_antes;
    END LOOP;
    -- 3. x = ANY ((ARRAY[a, b])) → x IN (a, b)
    p_def := regexp_replace(p_def, '= ANY \(\(ARRAY\[([^]]*)\]\)\)', 'IN (\1)', 'g');
    p_def := regexp_replace(p_def, '= ANY \(ARRAY\[([^]]*)\]\)', 'IN (\1)', 'g');
    -- 4. CHECK ((expr)) → CHECK (expr)
    IF p_def LIKE 'CHECK ((%))' THEN
        p_def := 'CHECK ' || substr(p_def, 8, length(p_def) - 8);
    END IF;
    RETURN replace(p_def, '|', '\|');
END; $$;

WITH tablas AS (
    -- Mismo orden de 01_create.sql; una tabla nueva sale al final
    SELECT c.oid, c.relname,
           coalesce(array_position(ARRAY[
               'rol', 'rol_operacion', 'franquicia', 'paquete_hosting', 'plan_pago', 'nivel_servicio',
               'usuario', 'distribuidor', 'empleado', 'cuenta_acceso', 'direccion', 'medio_pago',
               'tarjeta_credito', 'cliente', 'sitio_web', 'suscripcion', 'comision', 'pago', 'cheque',
               'ticket', 'movimiento_ticket']::name[], c.relname), 99) AS area
      FROM pg_class c
     WHERE c.relkind IN ('r', 'p')
       AND c.relnamespace = 'public'::regnamespace
),
-- Restricciones de una sola columna (PK, FK, UNIQUE, CHECK)
restricciones AS (
    SELECT k.conrelid AS oid, a.attnum,
           string_agg(
               CASE k.contype
                   WHEN 'p' THEN 'PK'
                   WHEN 'u' THEN 'UNIQUE'
                   WHEN 'f' THEN 'FK → ' || k.confrelid::regclass::text || ' ' ||
                                 CASE k.confdeltype WHEN 'r' THEN 'ON DELETE RESTRICT'
                                                    WHEN 'c' THEN 'ON DELETE CASCADE'
                                                    ELSE '' END
                   WHEN 'c' THEN pg_temp.fn_limpiar(pg_get_constraintdef(k.oid))
               END, '<br>' ORDER BY k.contype DESC, k.conname) AS texto
      FROM pg_constraint k
      JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = ANY (k.conkey)
     WHERE k.contype IN ('p', 'u', 'f', 'c')
       AND cardinality(k.conkey) = 1
     GROUP BY k.conrelid, a.attnum
),
filas AS (
    SELECT t.area, t.relname, 0 AS orden,
           E'\n### ' || t.relname || E'\n\n' || coalesce(obj_description(t.oid, 'pg_class'), '') ||
           E'\n\n| Columna | Tipo | Nulo | Por defecto | Restricciones | Regla | Descripción |' ||
           E'\n|---|---|---|---|---|---|---|' AS linea
      FROM tablas t
    UNION ALL
    SELECT t.area, t.relname, a.attnum,
           '| `' || a.attname || '` | ' ||
           format_type(a.atttypid, a.atttypmod) || ' | ' ||
           CASE WHEN a.attnotnull THEN 'No' ELSE 'Sí' END || ' | ' ||
           coalesce('`' || pg_temp.fn_limpiar(pg_get_expr(d.adbin, d.adrelid)) || '`', '') || ' | ' ||
           coalesce(r.texto, '') || ' | ' ||
           coalesce((SELECT string_agg(DISTINCT m[1], ', ')
                       FROM regexp_matches(col_description(t.oid, a.attnum), '(RNF?-[0-9]+|RF-[0-9]+)', 'g') AS m), '') || ' | ' ||
           coalesce(col_description(t.oid, a.attnum), '') || ' |'
      FROM tablas t
      JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum > 0 AND NOT a.attisdropped
      LEFT JOIN pg_attrdef d ON d.adrelid = t.oid AND d.adnum = a.attnum
      LEFT JOIN restricciones r ON r.oid = t.oid AND r.attnum = a.attnum
    UNION ALL
    -- Restricciones de varias columnas
    SELECT t.area, t.relname, 10000,
           E'\nRestricciones de tabla: ' || string_agg('`' || k.conname || '` ' ||
                                                    pg_temp.fn_limpiar(pg_get_constraintdef(k.oid)), '; ' ORDER BY k.conname)
      FROM tablas t
      JOIN pg_constraint k ON k.conrelid = t.oid
     WHERE cardinality(k.conkey) > 1 AND k.contype IN ('u', 'c', 'p')
     GROUP BY t.area, t.relname
    UNION ALL
    SELECT t.area, t.relname, 10001,
           'Índices adicionales: ' || string_agg('`' || i.relname || '` ' ||
               regexp_replace(regexp_replace(split_part(pg_get_indexdef(x.indexrelid), ' WHERE ', 1),
                                             '^.* USING btree ', ''),
                              '\(\(([a-z_]+)\)::text\)', '(\1)', 'g') ||
               coalesce(' WHERE ' || pg_temp.fn_limpiar(pg_get_expr(x.indpred, x.indrelid)), ''),
               '; ' ORDER BY i.relname)
      FROM tablas t
      JOIN pg_index x ON x.indrelid = t.oid
      JOIN pg_class i ON i.oid = x.indexrelid
     WHERE NOT x.indisprimary
       AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = x.indexrelid)
     GROUP BY t.area, t.relname
    UNION ALL
    SELECT t.area, t.relname, 10002,
           'Triggers: ' || string_agg('`' || g.tgname || '` → `' || g.tgfoid::regproc::text || '()`', '; ' ORDER BY g.tgname)
      FROM tablas t
      JOIN pg_trigger g ON g.tgrelid = t.oid AND NOT g.tgisinternal
     GROUP BY t.area, t.relname
)
SELECT linea FROM filas ORDER BY area, relname, orden;
