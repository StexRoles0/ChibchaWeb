-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas · Entrega 2
-- 08_cifrado.sql — gestión de clave, rotación y enmascaramiento (RNF-02)
-- (ejecutar después de 05_roles.sql, como propietario)
--
-- Gestiona el cifrado simétrico AES-256 de las tarjetas de crédito mediante
-- pgcrypto, implementa la función de tarjeta enmascarada para consultas
-- seguras y provee el procedimiento transaccional para la rotación de claves.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Función de tarjeta enmascarada para soporte y administración
-- Formato exigido: **** **** **** 1234
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_tarjeta_enmascarada(p_id_tarjeta INTEGER)
RETURNS TEXT LANGUAGE plpgsql SECURITY DEFINER 
SET search_path = public, pg_temp AS $$
DECLARE
    v_digitos CHAR(4);
BEGIN
    SELECT ultimos_digitos INTO v_digitos
      FROM tarjeta_credito
     WHERE id = p_id_tarjeta;
     
    IF NOT FOUND THEN
        RETURN NULL;
    END IF;
    
    RETURN '**** **** **** ' || v_digitos;
END; $$;

COMMENT ON FUNCTION fn_tarjeta_enmascarada(INTEGER) IS 
    'Devuelve la tarjeta enmascarada con formato **** **** **** 1234 para consultas de soporte y administración (T08).';

-- ---------------------------------------------------------------------
-- 2. Procedimiento de rotación de claves: pr_rotar_clave_tarjetas
-- Vuelve a cifrar todas las filas en una transacción y valida descifrado.
-- ---------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE pr_rotar_clave_tarjetas(
    p_clave_actual VARCHAR,
    p_clave_nueva  VARCHAR
)
LANGUAGE plpgsql 
SECURITY DEFINER
SET search_path = public, pg_temp AS $$
DECLARE
    v_reg           RECORD;
    v_numero_claro  TEXT;
    v_nuevo_cifrado TEXT;
    v_contador      INTEGER := 0;
BEGIN
    IF p_clave_actual IS NULL OR p_clave_nueva IS NULL OR trim(p_clave_nueva) = '' THEN
        RAISE EXCEPTION 'Debe proporcionar la clave actual y una nueva clave válida para la rotación';
    END IF;

    -- Recorrer todas las tarjetas almacenadas en la base de datos
    FOR v_reg IN SELECT id, numero_cifrado, algoritmo_cifrado FROM tarjeta_credito LOOP
        -- Intentar descifrar con la clave actual dentro de un subbloque seguro
        DECLARE
            -- Subbloque interno requerido para la cláusula EXCEPTION en PL/pgSQL
        BEGIN
            v_numero_claro := pgp_sym_decrypt(decode(v_reg.numero_cifrado, 'base64'), p_clave_actual);
        EXCEPTION WHEN OTHERS THEN
            RAISE EXCEPTION 'Fallo crítico al descifrar la tarjeta id %: la clave actual proporcionada es incorrecta o el formato está corrupto', v_reg.id;
        END;

        IF v_numero_claro IS NULL THEN
            RAISE EXCEPTION 'No se pudo descifrar la tarjeta id % con la clave actual suministrada', v_reg.id;
        END IF;

        -- Volver a cifrar el número claro con la nueva clave utilizando AES-256
        v_nuevo_cifrado := encode(pgp_sym_encrypt(v_numero_claro, p_clave_nueva, 'cipher-algo=aes256'), 'base64');

        -- Actualizar la fila asegurando el estándar AES-256
        UPDATE tarjeta_credito
           SET numero_cifrado    = v_nuevo_cifrado,
               algoritmo_cifrado = 'AES-256'
         WHERE id = v_reg.id;

        v_contador := v_contador + 1;
    END LOOP;

    RAISE NOTICE 'Rotación de clave de tarjetas completada exitosamente. Total de tarjetas actualizadas: %', v_contador;
END; $$;

COMMENT ON PROCEDURE pr_rotar_clave_tarjetas(VARCHAR, VARCHAR) IS 
    'Vuelve a cifrar masivamente todas las tarjetas de crédito migrando de la clave actual a la nueva en una única transacción atómica (T08).';

-- ---------------------------------------------------------------------
-- 3. Restricción CHECK de algoritmo (NOT VALID para filas históricas)
-- ---------------------------------------------------------------------
ALTER TABLE tarjeta_credito 
    ADD CONSTRAINT chk_algoritmo_aes256 CHECK (algoritmo_cifrado = 'AES-256') NOT VALID;
