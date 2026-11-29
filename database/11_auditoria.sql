-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas
-- 11_auditoria.sql — tabla, función y triggers de auditoría (T11)
-- (ejecutar después de 05_roles.sql, como propietario)
--
-- Implementa un sistema de auditoría inalterable para registrar de forma
-- automatizada los cambios (INSERT, UPDATE, DELETE) en las tablas sensibles
-- del sistema. Utiliza una función de trigger genérica (`fn_auditar`) que
-- almacena los estados previos y posteriores en formato JSONB, enmascarando
-- de forma estricta los datos confidenciales de las tarjetas de crédito.
-- La tabla `auditoria` está protegida mediante restricciones de integridad
-- y políticas de Row-Level Security (RLS) de acceso exclusivo para el
-- rol administrativo.
-- =====================================================================
CREATE TABLE IF NOT EXISTS auditoria (
    id                SERIAL PRIMARY KEY,
    tabla             VARCHAR(60)   NOT NULL,
    operacion         VARCHAR(10)   NOT NULL,
    id_registro       INTEGER       NOT NULL,
    usuario_bd        VARCHAR(60)   NOT NULL DEFAULT current_user,
    id_usuario_app    INTEGER,
    fecha             TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    datos_antes       JSONB,
    datos_despues     JSONB
);

COMMENT ON TABLE auditoria IS 'Registro de auditoría inalterable para tablas sensibles del sistema (T11).';

-- Función de trigger genérica para auditoría
CREATE OR REPLACE FUNCTION fn_auditar()
RETURNS TRIGGER LANGUAGE plpgsql SECURITY DEFINER AS $$
DECLARE
    v_id_app INTEGER;
    v_antes  JSONB := NULL;
    v_despues JSONB := NULL;
    v_id_reg INTEGER;
BEGIN
    -- Obtener el id de usuario de la sesión si está configurado
    v_id_app := nullif(current_setting('chibcha.id_usuario', true), '')::integer;

    IF (TG_OP = 'DELETE') THEN
        v_id_reg := OLD.id;
        v_antes := to_jsonb(OLD);
        -- Excluir datos altamente sensibles si es tarjeta_credito
        IF TG_TABLE_NAME = 'tarjeta_credito' THEN
            v_antes := v_antes - 'numero_cifrado';
            v_antes := jsonb_build_object('ultimos_digitos', OLD.ultimos_digitos, 'vencimiento', OLD.vencimiento);
        END IF;
        INSERT INTO auditoria (tabla, operacion, id_registro, id_usuario_app, datos_antes)
        VALUES (TG_TABLE_NAME, TG_OP, v_id_reg, v_id_app, v_antes);
        RETURN OLD;

    ELSIF (TG_OP = 'UPDATE') THEN
        v_id_reg := NEW.id;
        v_antes := to_jsonb(OLD);
        v_despues := to_jsonb(NEW);
        
        IF TG_TABLE_NAME = 'tarjeta_credito' THEN
            v_antes := v_antes - 'numero_cifrado';
            v_despues := v_despues - 'numero_cifrado';
        END IF;

        INSERT INTO auditoria (tabla, operacion, id_registro, id_usuario_app, datos_antes, datos_despues)
        VALUES (TG_TABLE_NAME, TG_OP, v_id_reg, v_id_app, v_antes, v_despues);
        RETURN NEW;

    ELSIF (TG_OP = 'INSERT') THEN
        v_id_reg := NEW.id;
        v_despues := to_jsonb(NEW);

        IF TG_TABLE_NAME = 'tarjeta_credito' THEN
            v_despues := v_despues - 'numero_cifrado';
        END IF;

        INSERT INTO auditoria (tabla, operacion, id_registro, id_usuario_app, datos_despues)
        VALUES (TG_TABLE_NAME, TG_OP, v_id_reg, v_id_app, v_despues);
        RETURN NEW;
    END IF;

    RETURN NULL;
END; $$;

-- Aplicar triggers de auditoría a las tablas sensibles especificadas
DROP TRIGGER IF EXISTS trg_audit_usuario         ON usuario;
DROP TRIGGER IF EXISTS trg_audit_empleado        ON empleado;
DROP TRIGGER IF EXISTS trg_audit_distribuidor    ON distribuidor;
DROP TRIGGER IF EXISTS trg_audit_suscripcion     ON suscripcion;
DROP TRIGGER IF EXISTS trg_audit_pago            ON pago;
DROP TRIGGER IF EXISTS trg_audit_comision        ON comision;
DROP TRIGGER IF EXISTS trg_audit_cheque          ON cheque;
DROP TRIGGER IF EXISTS trg_audit_tarjeta_credito ON tarjeta_credito;

CREATE TRIGGER trg_audit_usuario         AFTER INSERT OR UPDATE OR DELETE ON usuario         FOR EACH ROW EXECUTE FUNCTION fn_auditar();
CREATE TRIGGER trg_audit_empleado        AFTER INSERT OR UPDATE OR DELETE ON empleado        FOR EACH ROW EXECUTE FUNCTION fn_auditar();
CREATE TRIGGER trg_audit_distribuidor    AFTER INSERT OR UPDATE OR DELETE ON distribuidor    FOR EACH ROW EXECUTE FUNCTION fn_auditar();
CREATE TRIGGER trg_audit_suscripcion     AFTER INSERT OR UPDATE OR DELETE ON suscripcion     FOR EACH ROW EXECUTE FUNCTION fn_auditar();
CREATE TRIGGER trg_audit_pago            AFTER INSERT OR UPDATE OR DELETE ON pago            FOR EACH ROW EXECUTE FUNCTION fn_auditar();
CREATE TRIGGER trg_audit_comision        AFTER INSERT OR UPDATE OR DELETE ON comision        FOR EACH ROW EXECUTE FUNCTION fn_auditar();
CREATE TRIGGER trg_audit_cheque          AFTER INSERT OR UPDATE OR DELETE ON cheque          FOR EACH ROW EXECUTE FUNCTION fn_auditar();
CREATE TRIGGER trg_audit_tarjeta_credito AFTER INSERT OR UPDATE OR DELETE ON tarjeta_credito FOR EACH ROW EXECUTE FUNCTION fn_auditar();

-- Protección de la tabla auditoria: nadie puede actualizar ni borrar registros
CREATE OR REPLACE FUNCTION fn_proteger_auditoria()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'La tabla de auditoría es inalterable: no se permiten operaciones de UPDATE ni DELETE.';
END; $$;

DROP TRIGGER IF EXISTS trg_proteger_auditoria ON auditoria;
CREATE TRIGGER trg_proteger_auditoria
    BEFORE UPDATE OR DELETE ON auditoria
    FOR EACH ROW EXECUTE FUNCTION fn_proteger_auditoria();

-- Seguridad RLS y permisos sobre la tabla de auditoría (solo rol_administrativo)
ALTER TABLE auditoria ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS pol_auditoria_acceso ON auditoria;
CREATE POLICY pol_auditoria_acceso ON auditoria
    FOR ALL
    USING (pg_has_role(current_user, 'rol_administrativo', 'member'))
    WITH CHECK (pg_has_role(current_user, 'rol_administrativo', 'member'));

