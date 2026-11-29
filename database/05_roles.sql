-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas
-- 05_roles.sql — roles de base de datos y permisos (RNF-03)
-- (ejecutar después de 03_procedimientos_triggers.sql, como propietario)
--
-- Un rol por actor. Son roles de grupo (NOLOGIN): un usuario de conexión
-- se crea con LOGIN y se hace miembro, o el propietario los prueba con
-- SET ROLE. Los triggers y procedimientos corren con los permisos de quien
-- ejecuta la sentencia (SECURITY INVOKER), por eso cada rol tiene también
-- los permisos que necesitan los procedimientos que puede llamar.
--
-- Comprobación de RNF-03 desde psql:
--   SET ROLE rol_soporte;
--   SELECT * FROM ticket;            -- funciona
--   SELECT * FROM tarjeta_credito;   -- ERROR: permission denied
--   RESET ROLE;
-- =====================================================================

DO $$
DECLARE
    v_rol TEXT;
BEGIN
    FOREACH v_rol IN ARRAY ARRAY['rol_cliente', 'rol_distribuidor', 'rol_administrativo',
                                 'rol_soporte', 'rol_tareas']
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_rol) THEN
            EXECUTE format('CREATE ROLE %I NOLOGIN', v_rol);
        END IF;
    END LOOP;
END; $$;

-- Usuarios de conexión con LOGIN y límite de conexiones
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_cliente') THEN
        CREATE ROLE app_cliente LOGIN PASSWORD 'chibcha_cli_2026' CONNECTION LIMIT 50 IN ROLE rol_cliente;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_distribuidor') THEN
        CREATE ROLE app_distribuidor LOGIN PASSWORD 'chibcha_dist_2026' CONNECTION LIMIT 20 IN ROLE rol_distribuidor;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_administrativo') THEN
        CREATE ROLE app_administrativo LOGIN PASSWORD 'chibcha_adm_2026' CONNECTION LIMIT 15 IN ROLE rol_administrativo;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_soporte') THEN
        CREATE ROLE app_soporte LOGIN PASSWORD 'chibcha_sop_2026' CONNECTION LIMIT 20 IN ROLE rol_soporte;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_tareas') THEN
        CREATE ROLE app_tareas LOGIN PASSWORD 'chibcha_tar_2026' CONNECTION LIMIT 5 IN ROLE rol_tareas;
    END IF;
END; $$;

-- Limpieza inicial de permisos (idempotente)
REVOKE ALL ON ALL TABLES     IN SCHEMA public FROM PUBLIC, rol_cliente, rol_distribuidor, rol_administrativo, rol_soporte, rol_tareas;
REVOKE ALL ON ALL SEQUENCES  IN SCHEMA public FROM PUBLIC, rol_cliente, rol_distribuidor, rol_administrativo, rol_soporte, rol_tareas;
REVOKE EXECUTE ON ALL PROCEDURES IN SCHEMA public FROM PUBLIC, rol_cliente, rol_distribuidor, rol_administrativo, rol_soporte, rol_tareas;
REVOKE EXECUTE ON ALL FUNCTIONS  IN SCHEMA public FROM PUBLIC, rol_cliente, rol_distribuidor, rol_administrativo, rol_soporte, rol_tareas;

GRANT USAGE ON SCHEMA public
    TO rol_cliente, rol_distribuidor, rol_administrativo, rol_soporte, rol_tareas;

-- Catálogos: lectura para todos
GRANT SELECT ON rol, rol_operacion, franquicia, paquete_hosting, plan_pago, nivel_servicio
    TO rol_cliente, rol_distribuidor, rol_administrativo, rol_soporte, rol_tareas;

-- ---------------------------------------------------------------------
-- Cliente: perfil, tarjeta, contratación de hosting y tickets
-- (RF-01, RF-02, RF-03, RF-07, RF-12)
-- ---------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE ON usuario, cliente, direccion, medio_pago, cuenta_acceso
    TO rol_cliente;

-- Permisos granulares por columna en tarjeta_credito (oculta numero_cifrado en SELECT)
GRANT SELECT (id, algoritmo_cifrado, ultimos_digitos, vencimiento, id_franquicia)
    ON tarjeta_credito TO rol_cliente;
GRANT INSERT (id, numero_cifrado, algoritmo_cifrado, ultimos_digitos, vencimiento, id_franquicia)
    ON tarjeta_credito TO rol_cliente;
GRANT UPDATE (numero_cifrado, algoritmo_cifrado, ultimos_digitos, vencimiento, id_franquicia)
    ON tarjeta_credito TO rol_cliente;

GRANT SELECT ON distribuidor TO rol_cliente;                       -- código de referido
GRANT SELECT, INSERT ON sitio_web, suscripcion, pago TO rol_cliente; -- pr_contratar_hosting
GRANT SELECT, INSERT ON ticket TO rol_cliente;
GRANT SELECT ON movimiento_ticket TO rol_cliente;

GRANT USAGE ON SEQUENCE usuario_id_seq, direccion_id_seq, medio_pago_id_seq, cuenta_acceso_id_seq,
    sitio_web_id_seq, suscripcion_id_seq, pago_id_seq, ticket_id_seq
    TO rol_cliente;
GRANT EXECUTE ON PROCEDURE pr_contratar_hosting(INTEGER, VARCHAR, VARCHAR, INTEGER, INTEGER, VARCHAR)
    TO rol_cliente;

-- ---------------------------------------------------------------------
-- Distribuidor: consulta de sus comisiones y su pago (RF-11)
-- ---------------------------------------------------------------------
GRANT SELECT ON usuario, distribuidor, cliente, suscripcion, comision, pago, cheque
    TO rol_distribuidor;

-- ---------------------------------------------------------------------
-- Empleado administrativo: personal, búsquedas, comisiones y cheques
-- (RF-04, RF-05, RF-06, RF-09, RF-10)
-- ---------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE ON usuario, empleado, distribuidor, cuenta_acceso TO rol_administrativo;
GRANT SELECT ON cliente, direccion, sitio_web, suscripcion TO rol_administrativo;
GRANT SELECT, INSERT ON comision, cheque TO rol_administrativo;
GRANT SELECT, UPDATE ON pago TO rol_administrativo;
GRANT USAGE ON SEQUENCE usuario_id_seq, cuenta_acceso_id_seq, comision_id_seq, cheque_id_seq
    TO rol_administrativo;
GRANT EXECUTE ON PROCEDURE pr_calcular_comisiones(DATE) TO rol_administrativo;

-- ---------------------------------------------------------------------
-- Empleado de soporte: solo tickets y movimientos (RF-13, RF-14, RF-15).
-- Sin permisos sobre tarjeta_credito ni pago (RNF-03).
-- ---------------------------------------------------------------------
GRANT SELECT ON ticket TO rol_soporte;  -- UPDATE lo hace fn_actualizar_ticket SECURITY DEFINER y pr_escalar_ticket SECURITY DEFINER
GRANT SELECT, INSERT ON movimiento_ticket TO rol_soporte;
GRANT SELECT ON usuario, empleado, sitio_web TO rol_soporte;       -- reportante, responsable, sitio
GRANT USAGE ON SEQUENCE movimiento_ticket_id_seq TO rol_soporte;
GRANT EXECUTE ON PROCEDURE pr_escalar_ticket(INTEGER, INTEGER, TEXT) TO rol_soporte;

-- ---------------------------------------------------------------------
-- Programador de tareas: cobro diario de renovaciones (RF-08)
-- ---------------------------------------------------------------------
GRANT SELECT ON cliente, tarjeta_credito TO rol_tareas;
GRANT SELECT, UPDATE ON suscripcion TO rol_tareas;
GRANT SELECT, INSERT ON pago TO rol_tareas;
GRANT SELECT ON usuario, sitio_web TO rol_tareas;  -- v_suscripciones_por_vencer (security_invoker)
GRANT USAGE ON SEQUENCE pago_id_seq TO rol_tareas;
GRANT EXECUTE ON PROCEDURE pr_registrar_renovacion(INTEGER, VARCHAR, DATE, VARCHAR) TO rol_tareas;

-- ---------------------------------------------------------------------
-- Vistas y función de consulta (T05). Las vistas son security_invoker:
-- el rol necesita SELECT sobre las tablas que las forman, además del
-- GRANT sobre la vista.
-- Pendiente para T07: que cada distribuidor vea solo sus comisiones (RLS).
-- ---------------------------------------------------------------------
GRANT SELECT ON v_comision_detalle TO rol_administrativo, rol_distribuidor;
GRANT SELECT ON v_bandeja_tickets TO rol_soporte;
GRANT SELECT ON v_suscripciones_por_vencer TO rol_tareas, rol_administrativo;
GRANT SELECT ON mv_resumen_mensual TO rol_administrativo;
REVOKE EXECUTE ON FUNCTION fn_monto_periodo(INTEGER, INTEGER) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION fn_monto_periodo(INTEGER, INTEGER)
    TO rol_cliente, rol_administrativo, rol_tareas;

-- =====================================================================
-- ROW-LEVEL SECURITY (RLS)
-- =====================================================================

ALTER TABLE usuario           ENABLE ROW LEVEL SECURITY;
ALTER TABLE cliente           ENABLE ROW LEVEL SECURITY;
ALTER TABLE direccion         ENABLE ROW LEVEL SECURITY;
ALTER TABLE medio_pago        ENABLE ROW LEVEL SECURITY;
ALTER TABLE tarjeta_credito   ENABLE ROW LEVEL SECURITY;
ALTER TABLE cuenta_acceso     ENABLE ROW LEVEL SECURITY;
ALTER TABLE sitio_web         ENABLE ROW LEVEL SECURITY;
ALTER TABLE suscripcion       ENABLE ROW LEVEL SECURITY;
ALTER TABLE pago              ENABLE ROW LEVEL SECURITY;
ALTER TABLE ticket            ENABLE ROW LEVEL SECURITY;
ALTER TABLE movimiento_ticket ENABLE ROW LEVEL SECURITY;
ALTER TABLE comision          ENABLE ROW LEVEL SECURITY;
ALTER TABLE cheque            ENABLE ROW LEVEL SECURITY;

-- Limpieza de políticas previas para idempotencia
DROP POLICY IF EXISTS pol_usuario_acceso           ON usuario;
DROP POLICY IF EXISTS pol_cliente_acceso           ON cliente;
DROP POLICY IF EXISTS pol_direccion_acceso         ON direccion;
DROP POLICY IF EXISTS pol_medio_pago_acceso        ON medio_pago;
DROP POLICY IF EXISTS pol_tarjeta_credito_acceso   ON tarjeta_credito;
DROP POLICY IF EXISTS pol_cuenta_acceso_acceso     ON cuenta_acceso;
DROP POLICY IF EXISTS pol_sitio_web_acceso         ON sitio_web;
DROP POLICY IF EXISTS pol_suscripcion_acceso       ON suscripcion;
DROP POLICY IF EXISTS pol_pago_acceso              ON pago;
DROP POLICY IF EXISTS pol_ticket_acceso            ON ticket;
DROP POLICY IF EXISTS pol_movimiento_ticket_acceso ON movimiento_ticket;
DROP POLICY IF EXISTS pol_comision_acceso          ON comision;
DROP POLICY IF EXISTS pol_cheque_acceso            ON cheque;

-- 1. USUARIO
CREATE POLICY pol_usuario_acceso ON usuario
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR pg_has_role(current_user, 'rol_soporte', 'member')
        OR pg_has_role(current_user, 'rol_tareas', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
        OR (
            pg_has_role(current_user, 'rol_distribuidor', 'member')
            AND (
                id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
                OR EXISTS (
                    SELECT 1 FROM cliente c
                    WHERE c.id = usuario.id
                      AND c.id_distribuidor = nullif(current_setting('chibcha.id_usuario', true), '')::integer
                )
            )
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND (
                nullif(current_setting('chibcha.id_usuario', true), '') IS NULL
                OR id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
    );

-- 2. CLIENTE
CREATE POLICY pol_cliente_acceso ON cliente
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR pg_has_role(current_user, 'rol_tareas', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
        OR (
            pg_has_role(current_user, 'rol_distribuidor', 'member')
            AND id_distribuidor = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    );

-- 3. DIRECCION (Alineada con cliente.id_residencia / id_facturacion)
CREATE POLICY pol_direccion_acceso ON direccion
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND EXISTS (
                SELECT 1 FROM cliente c
                WHERE (c.id_residencia = direccion.id OR c.id_facturacion = direccion.id)
                  AND c.id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_cliente', 'member')
    );

-- 4. MEDIO_PAGO (Alineada con cliente.id_medio_pago)
CREATE POLICY pol_medio_pago_acceso ON medio_pago
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_cliente', 'member')
        AND EXISTS (
            SELECT 1 FROM cliente c
            WHERE c.id_medio_pago = medio_pago.id
              AND c.id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_cliente', 'member')
        AND EXISTS (
            SELECT 1 FROM cliente c
            WHERE c.id_medio_pago = medio_pago.id
              AND c.id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    );

-- 5. TARJETA_CREDITO (Alineada uniendo medio_pago y cliente)
CREATE POLICY pol_tarjeta_credito_acceso ON tarjeta_credito
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_tareas', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND EXISTS (
                SELECT 1 FROM cliente c
                WHERE c.id_medio_pago = tarjeta_credito.id
                  AND c.id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_cliente', 'member')
        AND EXISTS (
            SELECT 1 FROM cliente c
            WHERE c.id_medio_pago = tarjeta_credito.id
              AND c.id = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    );

-- 6. CUENTA_ACCESO (Usa id_titular según la tabla cuenta_acceso)
CREATE POLICY pol_cuenta_acceso_acceso ON cuenta_acceso
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND id_titular = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND id_titular = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    );

-- 7. SITIO_WEB (Validado a través de suscripcion.id_titular)
CREATE POLICY pol_sitio_web_acceso ON sitio_web
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR pg_has_role(current_user, 'rol_soporte', 'member')
        OR pg_has_role(current_user, 'rol_tareas', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND EXISTS (
                SELECT 1 FROM suscripcion s
                WHERE s.id_sitio = sitio_web.id
                  AND s.id_titular = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
    );

-- 8. SUSCRIPCION
CREATE POLICY pol_suscripcion_acceso ON suscripcion
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR pg_has_role(current_user, 'rol_tareas', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND id_titular = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
        OR (
            pg_has_role(current_user, 'rol_distribuidor', 'member')
            AND EXISTS (
                SELECT 1 FROM cliente c
                WHERE c.id = suscripcion.id_titular
                  AND c.id_distribuidor = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_tareas', 'member')
    );

-- 9. PAGO
CREATE POLICY pol_pago_acceso ON pago
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR pg_has_role(current_user, 'rol_tareas', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND EXISTS (
                SELECT 1 FROM suscripcion s
                WHERE s.id = pago.id_suscripcion
                  AND s.id_titular = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
        OR (
            pg_has_role(current_user, 'rol_distribuidor', 'member')
            AND EXISTS (
                SELECT 1 FROM suscripcion s
                JOIN cliente c ON c.id = s.id_titular
                WHERE s.id = pago.id_suscripcion
                  AND c.id_distribuidor = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR pg_has_role(current_user, 'rol_tareas', 'member')
    );

-- 10. TICKET
CREATE POLICY pol_ticket_acceso ON ticket
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_soporte', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND id_reportante = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_soporte', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND id_reportante = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    );

-- 11. MOVIMIENTO_TICKET
CREATE POLICY pol_movimiento_ticket_acceso ON movimiento_ticket
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_soporte', 'member')
        OR (
            pg_has_role(current_user, 'rol_cliente', 'member')
            AND EXISTS (
                SELECT 1 FROM ticket t
                WHERE t.id = movimiento_ticket.id_ticket
                  AND t.id_reportante = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_soporte', 'member')
    );

-- 12. COMISION
CREATE POLICY pol_comision_acceso ON comision
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR (
            pg_has_role(current_user, 'rol_distribuidor', 'member')
            AND id_beneficiario = nullif(current_setting('chibcha.id_usuario', true), '')::integer
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_administrativo', 'member')
    );

-- 13. CHEQUE
CREATE POLICY pol_cheque_acceso ON cheque
    FOR ALL
    USING (
        pg_has_role(current_user, 'rol_administrativo', 'member')
        OR (
            pg_has_role(current_user, 'rol_distribuidor', 'member')
            AND EXISTS (
                SELECT 1 FROM comision c
                WHERE c.id = cheque.id_comision
                  AND c.id_beneficiario = nullif(current_setting('chibcha.id_usuario', true), '')::integer
            )
        )
    )
    WITH CHECK (
        pg_has_role(current_user, 'rol_administrativo', 'member')
    );
