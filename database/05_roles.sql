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

-- Punto de partida: nadie más que el propietario tiene permisos
REVOKE ALL ON ALL TABLES    IN SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC;
REVOKE EXECUTE ON ALL PROCEDURES IN SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA public
    TO rol_cliente, rol_distribuidor, rol_administrativo, rol_soporte, rol_tareas;

-- Catálogos: lectura para todos
GRANT SELECT ON rol, rol_operacion, franquicia, paquete_hosting, plan_pago, nivel_servicio
    TO rol_cliente, rol_distribuidor, rol_administrativo, rol_soporte, rol_tareas;

-- ---------------------------------------------------------------------
-- Cliente: perfil, tarjeta, contratación de hosting y tickets
-- (RF-01, RF-02, RF-03, RF-07, RF-12)
-- ---------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE ON usuario, cliente, direccion, medio_pago, tarjeta_credito, cuenta_acceso
    TO rol_cliente;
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
GRANT SELECT, UPDATE ON pago TO rol_administrativo;                -- marca los pagos comisionados
GRANT USAGE ON SEQUENCE usuario_id_seq, cuenta_acceso_id_seq, comision_id_seq, cheque_id_seq
    TO rol_administrativo;
GRANT EXECUTE ON PROCEDURE pr_calcular_comisiones(DATE) TO rol_administrativo;

-- ---------------------------------------------------------------------
-- Empleado de soporte: solo tickets y movimientos (RF-13, RF-14, RF-15).
-- Sin permisos sobre tarjeta_credito ni pago (RNF-03).
-- ---------------------------------------------------------------------
GRANT SELECT, UPDATE ON ticket TO rol_soporte;                     -- UPDATE: trigger RN-14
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
GRANT USAGE ON SEQUENCE pago_id_seq TO rol_tareas;
GRANT EXECUTE ON PROCEDURE pr_registrar_renovacion(INTEGER, VARCHAR, DATE, VARCHAR) TO rol_tareas;

-- ---------------------------------------------------------------------
-- Vistas y función de consulta (T05). Una vista se consulta con los
-- permisos de su propietario, así que basta con el GRANT sobre la vista.
-- Pendiente para T07: que cada distribuidor vea solo sus comisiones (RLS).
-- ---------------------------------------------------------------------
GRANT SELECT ON v_comision_detalle TO rol_administrativo, rol_distribuidor;
GRANT SELECT ON v_bandeja_tickets TO rol_soporte;
GRANT SELECT ON v_suscripciones_por_vencer TO rol_tareas, rol_administrativo;
GRANT SELECT ON mv_resumen_mensual TO rol_administrativo;
REVOKE EXECUTE ON FUNCTION fn_monto_periodo(INTEGER, INTEGER) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION fn_monto_periodo(INTEGER, INTEGER)
    TO rol_cliente, rol_administrativo, rol_tareas;
