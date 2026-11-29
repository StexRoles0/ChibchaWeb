-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas
-- pruebas.sql — batería automática de pruebas de la BD (T03)
--
-- Prueba las restricciones (RN-01…RN-10), los procedimientos (RF-07, RF-08,
-- RF-09, RF-14), los triggers (RN-11…RN-19) y los roles (RNF-03).
-- No necesita extensiones: cada caso corre en una subtransacción que se
-- deshace al terminar, así que los casos no dependen entre sí y la BD queda
-- igual. Todo el archivo va además dentro de BEGIN … ROLLBACK.
--
-- Se ejecuta con database/probar.sh, que crea una BD temporal y aplica antes
-- 01 → 02 → 03 → 05. A mano, sobre una BD recién reiniciada y sin los datos
-- de volumen de 06:
--   psql -q -v ON_ERROR_STOP=1 -d chibchaweb -f database/pruebas.sql
-- o en DBeaver con Alt+X (ver docs/bd/ejecutar-scripts-dbeaver.md). No usa
-- comandos de psql, así que corre igual en los dos.
-- Termina con error si falla algún caso.
-- =====================================================================

BEGIN;
-- Solo se muestran advertencias y errores, no los NOTICE de los procedimientos
SET LOCAL client_min_messages = warning;

CREATE TEMP TABLE resultado (
    n        SERIAL PRIMARY KEY,
    grupo    TEXT    NOT NULL,
    caso     TEXT    NOT NULL,
    ok       BOOLEAN NOT NULL,
    detalle  TEXT
);

-- Ejecuta p_sql en una subtransacción y la deshace.
--   · p_error NULL: el SQL debe funcionar y, si hay p_verif, la condición
--     booleana p_verif debe ser verdadera (se evalúa antes de deshacer).
--   · p_error no NULL: el SQL debe fallar con ese SQLSTATE o con un mensaje
--     que contenga ese texto.
CREATE PROCEDURE pg_temp.caso(
    p_grupo  TEXT,
    p_caso   TEXT,
    p_sql    TEXT,
    p_verif  TEXT DEFAULT NULL,
    p_error  TEXT DEFAULT NULL
)
LANGUAGE plpgsql AS $$
DECLARE
    v_ok       BOOLEAN;
    v_detalle  TEXT;
BEGIN
    BEGIN
        EXECUTE p_sql;
        IF p_error IS NOT NULL THEN
            v_ok := FALSE;
            v_detalle := 'debía fallar con «' || p_error || '» y no falló';
        ELSIF p_verif IS NOT NULL THEN
            EXECUTE 'SELECT (' || p_verif || ')::boolean' INTO v_ok;
            v_ok := coalesce(v_ok, FALSE);
            IF NOT v_ok THEN
                v_detalle := 'no se cumple: ' || p_verif;
            END IF;
        ELSE
            v_ok := TRUE;
        END IF;
        RAISE EXCEPTION USING ERRCODE = 'P9999', MESSAGE = 'deshacer el caso';
    EXCEPTION
        WHEN SQLSTATE 'P9999' THEN
            NULL;
        WHEN OTHERS THEN
            IF p_error IS NULL THEN
                v_ok := FALSE;
                v_detalle := 'error inesperado ' || SQLSTATE || ': ' || SQLERRM;
            ELSE
                v_ok := SQLSTATE = p_error OR position(lower(p_error) IN lower(SQLERRM)) > 0;
                v_detalle := SQLSTATE || ': ' || SQLERRM;
            END IF;
    END;
    INSERT INTO resultado (grupo, caso, ok, detalle) VALUES (p_grupo, p_caso, v_ok, v_detalle);
END; $$;

-- ¿El plan de una consulta usa un índice? (para los casos de T04)
CREATE FUNCTION pg_temp.plan_usa(p_sql TEXT, p_indice TEXT) RETURNS BOOLEAN
LANGUAGE plpgsql AS $$
DECLARE
    v_linea TEXT;
BEGIN
    FOR v_linea IN EXECUTE 'EXPLAIN ' || p_sql LOOP
        IF v_linea LIKE '%' || p_indice || '%' THEN
            RETURN TRUE;
        END IF;
    END LOOP;
    RETURN FALSE;
END; $$;

-- =====================================================================
-- Restricciones (RN-01…RN-10, RNF-01)
-- =====================================================================
CALL pg_temp.caso('Restricciones', 'RN-01 correo repetido',
    $q$INSERT INTO usuario (tipo, nombre, correo) VALUES ('CLIENTE', 'Laura Méndez', 'laura.mendez@gmail.com')$q$,
    p_error => '23505');
CALL pg_temp.caso('Restricciones', 'RN-02 distribuidor sin código',
    $q$INSERT INTO usuario (id, tipo, nombre, correo) VALUES (900, 'DISTRIBUIDOR', 'Prueba', 'p900@x.co');
       INSERT INTO distribuidor (id, documento, codigo) VALUES (900, '900-1', NULL)$q$,
    p_error => '23502');
CALL pg_temp.caso('Restricciones', 'RN-02 código de distribuidor repetido',
    $q$INSERT INTO usuario (id, tipo, nombre, correo) VALUES (900, 'DISTRIBUIDOR', 'Prueba', 'p900@x.co');
       INSERT INTO distribuidor (id, documento, codigo) SELECT 900, '900-1', codigo FROM distribuidor WHERE id = 1$q$,
    p_error => '23505');
CALL pg_temp.caso('Restricciones', 'RN-03 paquete que no existe',
    $q$INSERT INTO paquete_hosting (nombre, tarifa_mensual) VALUES ('Chibcha-Bronce', 2)$q$,
    p_error => '23514');
CALL pg_temp.caso('Restricciones', 'RN-04 plataforma LINUX',
    $q$INSERT INTO sitio_web (subdominio, plataforma) VALUES ('prueba.chibchaweb.co', 'LINUX')$q$,
    p_error => '23514');
CALL pg_temp.caso('Restricciones', 'RN-06 plan de 2 meses',
    $q$INSERT INTO plan_pago (nombre, meses, descuento) VALUES ('Bimestral', 2, 0)$q$,
    p_error => '23514');
CALL pg_temp.caso('Restricciones', 'RN-07 franquicia AMEX',
    $q$INSERT INTO franquicia (nombre, patron_numero) VALUES ('AMEX', '^3[47]')$q$,
    p_error => '23514');
CALL pg_temp.caso('Restricciones', 'RN-08 un sitio con dos suscripciones',
    $q$INSERT INTO suscripcion (id_titular, id_sitio, id_paquete, id_plan, fecha_inicio, fecha_corte)
       SELECT 12, id_sitio, 1, 1, current_date, current_date FROM suscripcion WHERE id = 1$q$,
    p_error => '23505');
CALL pg_temp.caso('Restricciones', 'RN-09 comisión que no empieza el día 1',
    $q$INSERT INTO comision (id_beneficiario, fecha_inicio, fecha_fin) VALUES (1, '2026-10-02', '2026-10-31')$q$,
    p_error => '23514');
CALL pg_temp.caso('Restricciones', 'RN-09 dos comisiones del mismo mes',
    $q$INSERT INTO comision (id_beneficiario, fecha_inicio, fecha_fin) VALUES (3, '2026-06-01', '2026-06-30');
       INSERT INTO comision (id_beneficiario, fecha_inicio, fecha_fin) VALUES (3, '2026-06-01', '2026-06-30')$q$,
    p_error => '23505');
CALL pg_temp.caso('Restricciones', 'RN-10 nivel de servicio 4',
    $q$INSERT INTO nivel_servicio (nombre, orden) VALUES ('Gerencia', 4)$q$,
    p_error => '23514');
CALL pg_temp.caso('Restricciones', 'RNF-01 pago de una suscripción que no existe',
    $q$INSERT INTO pago (id_suscripcion, monto, estado) VALUES (99999, 10.00, 'FALLIDO')$q$,
    p_error => '23503');
CALL pg_temp.caso('Restricciones', 'Pago fallido con referencia de la franquicia',
    $q$INSERT INTO pago (id_suscripcion, monto, fecha, estado, referencia_franquicia) VALUES (1, 10, '2026-11-01', 'FALLIDO', 'X')$q$,
    p_error => '23514');
CALL pg_temp.caso('Restricciones', 'Cliente con la misma dirección de residencia y facturación',
    $q$UPDATE cliente SET id_facturacion = id_residencia WHERE id = 12$q$,
    p_error => '23514');

-- =====================================================================
-- RF-07 · pr_contratar_hosting
-- =====================================================================
-- La tarjeta del cliente 16 se deja vigente para que el caso no dependa de la fecha de hoy.
CALL pg_temp.caso('RF-07 contratar hosting', 'Éxito: sitio, suscripción y primer pago',
    $q$UPDATE tarjeta_credito SET vencimiento = current_date + 365 WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = 16);
       CALL pr_contratar_hosting(16, 'ValeOrtiz-Blog.chibchaweb.co ', 'unix', 2, 2, 'MC-AUT-322015')$q$,
    p_verif => $q$EXISTS (SELECT 1 FROM suscripcion s JOIN sitio_web w ON w.id = s.id_sitio JOIN pago p ON p.id_suscripcion = s.id
                          WHERE w.subdominio = 'valeortiz-blog.chibchaweb.co' AND w.plataforma = 'UNIX'
                            AND s.id_titular = 16 AND s.activa AND s.fecha_inicio = current_date
                            AND s.fecha_corte = (current_date + interval '3 months')::date
                            AND p.estado = 'EXITOSO' AND p.monto = 28.50 AND p.referencia_franquicia = 'MC-AUT-322015')$q$);
CALL pg_temp.caso('RF-07 contratar hosting', 'Tarjeta vencida',
    $q$CALL pr_contratar_hosting(14, 'dalarcon-tienda.chibchaweb.co', 'UNIX', 1, 1, 'DIN-AUT-553900')$q$,
    p_error => 'venció');
CALL pg_temp.caso('RF-07 contratar hosting', 'Cobro rechazado (referencia NULL) no deja nada',
    $q$UPDATE tarjeta_credito SET vencimiento = current_date + 365 WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = 16);
       CALL pr_contratar_hosting(16, 'rechazado.chibchaweb.co', 'UNIX', 1, 1, NULL)$q$,
    p_error => 'rechazó el cobro');
CALL pg_temp.caso('RF-07 contratar hosting', 'Subdominio repetido',
    $q$UPDATE tarjeta_credito SET vencimiento = current_date + 365 WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = 16);
       CALL pr_contratar_hosting(16, 'LAURAMENDEZ.CHIBCHAWEB.CO', 'UNIX', 1, 1, 'X')$q$,
    p_error => 'ya está registrado');
CALL pg_temp.caso('RF-07 contratar hosting', 'Plataforma no válida',
    $q$UPDATE tarjeta_credito SET vencimiento = current_date + 365 WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = 16);
       CALL pr_contratar_hosting(16, 'otro.chibchaweb.co', 'LINUX', 1, 1, 'X')$q$,
    p_error => 'no es válida');
CALL pg_temp.caso('RF-07 contratar hosting', 'Cliente inactivo',
    $q$UPDATE usuario SET activo = FALSE WHERE id = 16;
       UPDATE tarjeta_credito SET vencimiento = current_date + 365 WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = 16);
       CALL pr_contratar_hosting(16, 'otro.chibchaweb.co', 'UNIX', 1, 1, 'X')$q$,
    p_error => 'inactivo');
CALL pg_temp.caso('RF-07 contratar hosting', 'Cliente que no existe',
    $q$CALL pr_contratar_hosting(99999, 'otro.chibchaweb.co', 'UNIX', 1, 1, 'X')$q$,
    p_error => 'no existe');

-- =====================================================================
-- RF-08 · pr_registrar_renovacion (suscripción 1: Oro mensual, corte 2026-11-10)
-- =====================================================================
CALL pg_temp.caso('RF-08 renovación', 'EXITOSO: registra el pago y avanza el corte un mes',
    $q$CALL pr_registrar_renovacion(1, 'VISA-AUT-1', '2026-11-10', NULL)$q$,
    p_verif => $q$(SELECT fecha_corte = '2026-12-10' AND activa FROM suscripcion WHERE id = 1)
                  AND EXISTS (SELECT 1 FROM pago WHERE id_suscripcion = 1 AND fecha = '2026-11-10'
                                 AND estado = 'EXITOSO' AND monto = 10.00 AND referencia_franquicia = 'VISA-AUT-1')$q$);
CALL pg_temp.caso('RF-08 renovación', 'FALLIDO: pago fallido y suscripción inactiva',
    $q$CALL pr_registrar_renovacion(1, NULL, '2026-11-10', NULL)$q$,
    p_verif => $q$(SELECT fecha_corte = '2026-11-10' AND NOT activa FROM suscripcion WHERE id = 1)
                  AND EXISTS (SELECT 1 FROM pago WHERE id_suscripcion = 1 AND fecha = '2026-11-10' AND estado = 'FALLIDO')$q$);
CALL pg_temp.caso('RF-08 renovación', 'TARJETA_VENCIDA: no registra pago y suscripción inactiva',
    $q$UPDATE tarjeta_credito SET vencimiento = '2026-10-31' WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = 12);
       CALL pr_registrar_renovacion(1, 'VISA-AUT-2', '2026-11-10', NULL)$q$,
    p_verif => $q$(SELECT NOT activa FROM suscripcion WHERE id = 1)
                  AND NOT EXISTS (SELECT 1 FROM pago WHERE id_suscripcion = 1 AND fecha >= '2026-11-10')$q$);
CALL pg_temp.caso('RF-08 renovación', 'Devuelve el resultado en p_resultado',
    $q$CREATE TEMP TABLE r_renovacion AS SELECT 'x'::varchar AS r;
       DO $d$ DECLARE v VARCHAR; BEGIN CALL pr_registrar_renovacion(1, 'VISA-AUT-3', DATE '2026-11-10', v); UPDATE r_renovacion SET r = v; END $d$$q$,
    p_verif => $q$(SELECT r = 'EXITOSO' FROM r_renovacion)$q$);
CALL pg_temp.caso('RF-08 renovación', 'Aún no corresponde renovar',
    $q$CALL pr_registrar_renovacion(1, 'X', '2026-11-09', NULL)$q$,
    p_error => 'aún no corresponde');
CALL pg_temp.caso('RF-08 renovación', 'Suscripción inactiva',
    $q$CALL pr_registrar_renovacion(10, 'X', '2026-11-30', NULL)$q$,
    p_error => 'inactiva');

-- =====================================================================
-- RF-09 · pr_calcular_comisiones y RN-11
-- =====================================================================
CALL pg_temp.caso('RF-09 comisiones', 'Octubre: crea las comisiones BASICO y marca los pagos',
    $q$CALL pr_calcular_comisiones('2026-10-01')$q$,
    p_verif => $q$(SELECT count(*) > 0 AND bool_and(nombre_categoria = 'BASICO' AND porcentaje = 0.10 AND fecha_fin = '2026-10-31')
                     FROM comision WHERE fecha_inicio = '2026-10-01')
                  AND NOT EXISTS (SELECT 1 FROM pago p JOIN suscripcion s ON s.id = p.id_suscripcion
                                    JOIN cliente c ON c.id = s.id_titular
                                   WHERE c.id_distribuidor IS NOT NULL AND p.estado = 'EXITOSO'
                                     AND p.fecha >= '2026-10-01' AND p.fecha < '2026-11-01' AND p.id_comision IS NULL)$q$);
CALL pg_temp.caso('RF-09 comisiones', 'Un mes ya liquidado',
    $q$CALL pr_calcular_comisiones('2026-10-01'); CALL pr_calcular_comisiones('2026-10-01')$q$,
    p_error => 'ya fueron calculadas');
CALL pg_temp.caso('RF-09 comisiones', 'El mes en curso aún no termina',
    $q$CALL pr_calcular_comisiones(date_trunc('month', current_date)::date)$q$,
    p_error => 'aún no ha terminado');
CALL pg_temp.caso('RF-09 comisiones', 'Mes que no es el día 1',
    $q$CALL pr_calcular_comisiones('2026-10-15')$q$,
    p_error => 'primer día');
CALL pg_temp.caso('RN-11 categoría', 'Cuenta los clientes referidos activos',
    $q$INSERT INTO comision (id_beneficiario, fecha_inicio, fecha_fin) VALUES (1, '2026-06-01', '2026-06-30')$q$,
    p_verif => $q$(SELECT clientes_referidos = 2 FROM comision WHERE id_beneficiario = 1 AND fecha_inicio = '2026-06-01')$q$);
CALL pg_temp.caso('RN-11 categoría', 'PREMIUM (15 %) con más de 100 suscripciones activas',
    $q$WITH sitios AS (
           INSERT INTO sitio_web (subdominio, plataforma)
           SELECT 'premium-' || g || '.chibchaweb.co', 'UNIX' FROM generate_series(1, 101) g
           RETURNING id)
       INSERT INTO suscripcion (id_titular, id_sitio, id_paquete, id_plan, fecha_inicio, fecha_corte)
       SELECT 12, id, 1, 1, '2026-06-01', '2026-07-01' FROM sitios;
       INSERT INTO comision (id_beneficiario, fecha_inicio, fecha_fin) VALUES (1, '2026-06-01', '2026-06-30')$q$,
    p_verif => $q$(SELECT nombre_categoria = 'PREMIUM' AND porcentaje = 0.15 FROM comision
                    WHERE id_beneficiario = 1 AND fecha_inicio = '2026-06-01')$q$);
CALL pg_temp.caso('RN-11 categoría', 'Ignora la categoría que venga en el INSERT',
    $q$INSERT INTO comision (id_beneficiario, fecha_inicio, fecha_fin, clientes_referidos, nombre_categoria, porcentaje)
       VALUES (3, '2026-06-01', '2026-06-30', 500, 'PREMIUM', 0.15)$q$,
    p_verif => $q$(SELECT nombre_categoria = 'BASICO' AND porcentaje = 0.10 AND clientes_referidos = 0 FROM comision
                    WHERE id_beneficiario = 3 AND fecha_inicio = '2026-06-01')$q$);

-- =====================================================================
-- RF-14 · pr_escalar_ticket, RN-13 y RN-14
-- =====================================================================
CALL pg_temp.caso('RF-14 escalar ticket', 'Ticket 2 sube al nivel 2 y queda ESCALADO',
    $q$CALL pr_escalar_ticket(2, 8, 'Los correos siguen sin llegar')$q$,
    p_verif => $q$(SELECT t.estado = 'ESCALADO' AND n.orden = 2 FROM ticket t JOIN nivel_servicio n ON n.id = t.id_nivel_actual WHERE t.id = 2)
                  AND EXISTS (SELECT 1 FROM movimiento_ticket WHERE id_ticket = 2 AND id_responsable = 8
                                 AND estado_resultante = 'ESCALADO' AND observacion = 'Los correos siguen sin llegar')$q$);
CALL pg_temp.caso('RF-14 escalar ticket', 'Ticket en el último nivel',
    $q$CALL pr_escalar_ticket(3, 9, 'Sigue el error')$q$,
    p_error => 'último nivel');
CALL pg_temp.caso('RF-14 escalar ticket', 'Empleado que no es de soporte',
    $q$CALL pr_escalar_ticket(4, 7, 'Escalar')$q$,
    p_error => 'no es un empleado activo de soporte');
CALL pg_temp.caso('RF-14 escalar ticket', 'Ticket resuelto',
    $q$CALL pr_escalar_ticket(5, 8, 'Escalar')$q$,
    p_error => 'ya está resuelto');
CALL pg_temp.caso('RF-14 escalar ticket', 'Motivo vacío',
    $q$CALL pr_escalar_ticket(4, 8, '   ')$q$,
    p_error => 'motivo');
CALL pg_temp.caso('RN-13 nivel', 'El ticket 1 no baja del nivel 2 al 1',
    $q$INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, observacion, estado_resultante)
       VALUES (1, 8, (SELECT id FROM nivel_servicio WHERE orden = 1), 'Devolver', 'ABIERTO')$q$,
    p_error => 'no puede bajar');
CALL pg_temp.caso('RN-14 movimiento', 'Resolver (RF-15) deja el ticket RESUELTO en su nivel',
    $q$INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, observacion, estado_resultante)
       SELECT 4, 8, id_nivel_actual, 'Se limpió la caché', 'RESUELTO' FROM ticket WHERE id = 4$q$,
    p_verif => $q$(SELECT estado = 'RESUELTO' AND id_nivel_actual = (SELECT id FROM nivel_servicio WHERE orden = 1) FROM ticket WHERE id = 4)$q$);

-- =====================================================================
-- RN-12 · tarjeta vencida
-- =====================================================================
CALL pg_temp.caso('RN-12 tarjeta', 'Pago posterior al vencimiento de la tarjeta',
    $q$INSERT INTO pago (id_suscripcion, monto, fecha, estado, referencia_franquicia) VALUES (3, 5.00, '2026-11-05 00:15', 'EXITOSO', 'DIN-AUT-554100')$q$,
    p_error => 'venció');
CALL pg_temp.caso('RN-12 tarjeta', 'Pago el mismo día del vencimiento',
    $q$INSERT INTO pago (id_suscripcion, monto, fecha, estado, referencia_franquicia) VALUES (3, 5.00, '2026-10-31 23:00', 'EXITOSO', 'DIN-AUT-554101')$q$);

-- =====================================================================
-- Triggers de integridad de T02 (RN-15…RN-19)
-- =====================================================================
CALL pg_temp.caso('RN-15 ticket', 'UPDATE directo del estado',
    $q$UPDATE ticket SET estado = 'RESUELTO' WHERE id = 2$q$,
    p_error => 'solo cambian registrando un movimiento');
CALL pg_temp.caso('RN-15 ticket', 'UPDATE directo del nivel',
    $q$UPDATE ticket SET id_nivel_actual = (SELECT id FROM nivel_servicio WHERE orden = 3) WHERE id = 2$q$,
    p_error => 'solo cambian registrando un movimiento');
CALL pg_temp.caso('RN-15 ticket', 'UPDATE de la descripción sí se permite',
    $q$UPDATE ticket SET descripcion = 'Nueva descripción', estado = estado WHERE id = 2$q$,
    p_verif => $q$(SELECT descripcion = 'Nueva descripción' FROM ticket WHERE id = 2)$q$);
CALL pg_temp.caso('RN-15 ticket', 'Después de un movimiento no queda la marca de sesión',
    $q$CALL pr_escalar_ticket(2, 8, 'Escalar');
       UPDATE ticket SET estado = 'ABIERTO' WHERE id = 2$q$,
    p_error => 'solo cambian registrando un movimiento');
CALL pg_temp.caso('RN-16 bajas lógicas', 'DELETE de un usuario sin dependencias',
    $q$INSERT INTO usuario (id, tipo, nombre, correo) VALUES (901, 'CLIENTE', 'Sin datos', 'p901@x.co');
       DELETE FROM usuario WHERE id = 901$q$,
    p_error => 'las bajas son lógicas');
CALL pg_temp.caso('RN-16 bajas lógicas', 'DELETE de un cliente',
    $q$DELETE FROM cliente WHERE id = 12$q$, p_error => 'las bajas son lógicas');
CALL pg_temp.caso('RN-16 bajas lógicas', 'DELETE de un empleado',
    $q$DELETE FROM empleado WHERE id = 11$q$, p_error => 'las bajas son lógicas');
CALL pg_temp.caso('RN-16 bajas lógicas', 'DELETE de un distribuidor',
    $q$DELETE FROM distribuidor WHERE id = 3$q$, p_error => 'las bajas son lógicas');
CALL pg_temp.caso('RN-16 bajas lógicas', 'DELETE de una suscripción',
    $q$DELETE FROM suscripcion WHERE id = 10$q$, p_error => 'use activa = false');
CALL pg_temp.caso('RN-16 bajas lógicas', 'La baja lógica sí se permite',
    $q$UPDATE usuario SET activo = FALSE WHERE id = 11; UPDATE suscripcion SET activa = FALSE WHERE id = 8$q$,
    p_verif => $q$NOT (SELECT activo FROM usuario WHERE id = 11) AND NOT (SELECT activa FROM suscripcion WHERE id = 8)$q$);
CALL pg_temp.caso('RN-17 fecha_modificacion', 'Se actualiza sola en un UPDATE',
    $q$UPDATE usuario SET fecha_modificacion = fecha_registro WHERE id = 12;
       UPDATE usuario SET telefono = '+57 300 000 0000' WHERE id = 12$q$,
    p_verif => $q$(SELECT fecha_modificacion > fecha_registro AND fecha_modificacion >= CURRENT_TIMESTAMP::timestamp
                     FROM usuario WHERE id = 12)$q$);
CALL pg_temp.caso('RN-17 fecha_modificacion', 'Un UPDATE que no cambia nada no la mueve',
    $q$UPDATE usuario SET fecha_modificacion = fecha_registro WHERE id = 12;
       UPDATE usuario SET telefono = telefono WHERE id = 12$q$,
    p_verif => $q$(SELECT fecha_modificacion = fecha_registro FROM usuario WHERE id = 12)$q$);
CALL pg_temp.caso('RN-17 fecha_modificacion', 'Respeta el valor que trae la sentencia',
    $q$UPDATE usuario SET telefono = '1', fecha_modificacion = '2026-11-20 10:00' WHERE id = 12$q$,
    p_verif => $q$(SELECT fecha_modificacion = '2026-11-20 10:00' FROM usuario WHERE id = 12)$q$);
-- Cheques: se liquida octubre y se usa la comisión de Hostlatam (distribuidor 1)
CALL pg_temp.caso('RN-18 cheque', 'Cheque correcto',
    $q$CALL pr_calcular_comisiones('2026-10-01');
       INSERT INTO cheque (id_comision, numero, beneficiario, monto, fecha_emision)
       SELECT c.id, 'CHQ-PRUEBA-1', u.nombre, round(sum(p.monto) * c.porcentaje, 2), '2026-11-05'
         FROM comision c JOIN usuario u ON u.id = c.id_beneficiario JOIN pago p ON p.id_comision = c.id
        WHERE c.id_beneficiario = 1 AND c.fecha_inicio = '2026-10-01'
        GROUP BY c.id, u.nombre$q$,
    p_verif => $q$EXISTS (SELECT 1 FROM cheque WHERE numero = 'CHQ-PRUEBA-1')$q$);
CALL pg_temp.caso('RN-18 cheque', 'Monto distinto al de la comisión',
    $q$CALL pr_calcular_comisiones('2026-10-01');
       INSERT INTO cheque (id_comision, numero, beneficiario, monto, fecha_emision)
       SELECT c.id, 'CHQ-PRUEBA-2', 'Hostlatam S.A.S.', 999.99, '2026-11-05'
         FROM comision c WHERE c.id_beneficiario = 1 AND c.fecha_inicio = '2026-10-01'$q$,
    p_error => 'El monto del cheque');
CALL pg_temp.caso('RN-18 cheque', 'Beneficiario distinto al distribuidor',
    $q$CALL pr_calcular_comisiones('2026-10-01');
       INSERT INTO cheque (id_comision, numero, beneficiario, monto, fecha_emision)
       SELECT c.id, 'CHQ-PRUEBA-3', 'Otra empresa', round(sum(p.monto) * c.porcentaje, 2), '2026-11-05'
         FROM comision c JOIN pago p ON p.id_comision = c.id
        WHERE c.id_beneficiario = 1 AND c.fecha_inicio = '2026-10-01' GROUP BY c.id$q$,
    p_error => 'debe girarse a nombre');
CALL pg_temp.caso('RN-18 cheque', 'Fecha de emisión antes del fin del mes',
    $q$CALL pr_calcular_comisiones('2026-10-01');
       INSERT INTO cheque (id_comision, numero, beneficiario, monto, fecha_emision)
       SELECT c.id, 'CHQ-PRUEBA-4', u.nombre, round(sum(p.monto) * c.porcentaje, 2), '2026-10-20'
         FROM comision c JOIN usuario u ON u.id = c.id_beneficiario JOIN pago p ON p.id_comision = c.id
        WHERE c.id_beneficiario = 1 AND c.fecha_inicio = '2026-10-01' GROUP BY c.id, u.nombre$q$,
    p_error => 'no puede emitirse');
CALL pg_temp.caso('RN-18 cheque', 'Cambiar el monto de un cheque ya emitido',
    $q$UPDATE cheque SET monto = monto + 1 WHERE id = 1$q$,
    p_error => 'El monto del cheque');
CALL pg_temp.caso('RN-19 pago comisionado', 'Cambiar el monto de un pago comisionado',
    $q$UPDATE pago SET monto = monto + 1 WHERE id = (SELECT min(id) FROM pago WHERE id_comision IS NOT NULL)$q$,
    p_error => 'ya está incluido en la comisión');
CALL pg_temp.caso('RN-19 pago comisionado', 'Quitarle la comisión a un pago',
    $q$UPDATE pago SET id_comision = NULL, comisionado = FALSE WHERE id = (SELECT min(id) FROM pago WHERE id_comision IS NOT NULL)$q$,
    p_error => 'ya está incluido en la comisión');
CALL pg_temp.caso('RN-19 pago comisionado', 'Borrar un pago comisionado',
    $q$DELETE FROM pago WHERE id = (SELECT min(id) FROM pago WHERE id_comision IS NOT NULL)$q$,
    p_error => 'No se puede borrar el pago');
CALL pg_temp.caso('RN-19 pago comisionado', 'Un pago sin comisión sí se puede corregir',
    $q$UPDATE pago SET monto = 7.77 WHERE id = (SELECT min(id) FROM pago WHERE id_comision IS NULL)$q$,
    p_verif => $q$EXISTS (SELECT 1 FROM pago WHERE monto = 7.77)$q$);

-- =====================================================================
-- RNF-03 · roles (SET LOCAL ROLE se deshace con la subtransacción)
-- =====================================================================
CALL pg_temp.caso('RNF-03 roles', 'rol_soporte no lee tarjeta_credito',
    $q$SET LOCAL ROLE rol_soporte; CREATE TEMP TABLE x AS SELECT * FROM tarjeta_credito$q$, p_error => '42501');
CALL pg_temp.caso('RNF-03 roles', 'rol_soporte no lee pago',
    $q$SET LOCAL ROLE rol_soporte; CREATE TEMP TABLE x AS SELECT * FROM pago$q$, p_error => '42501');
CALL pg_temp.caso('RNF-03 roles', 'rol_soporte lee los tickets',
    $q$SET LOCAL ROLE rol_soporte; CREATE TEMP TABLE x AS SELECT * FROM ticket$q$,
    p_verif => $q$(SELECT count(*) > 0 FROM x)$q$);
CALL pg_temp.caso('RNF-03 roles', 'rol_soporte escala un ticket',
    $q$SET LOCAL ROLE rol_soporte; CALL pr_escalar_ticket(2, 8, 'Escalar como soporte')$q$);
CALL pg_temp.caso('RNF-03 roles', 'rol_soporte resuelve un ticket (RF-15)',
    $q$SET LOCAL ROLE rol_soporte;
       INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, observacion, estado_resultante)
       SELECT 4, 8, id_nivel_actual, 'Resuelto', 'RESUELTO' FROM ticket WHERE id = 4$q$);
CALL pg_temp.caso('RNF-03 roles', 'rol_cliente no ejecuta pr_calcular_comisiones',
    $q$SET LOCAL ROLE rol_cliente; CALL pr_calcular_comisiones('2026-10-01')$q$, p_error => '42501');
CALL pg_temp.caso('RNF-03 roles', 'rol_cliente contrata hosting',
    $q$UPDATE tarjeta_credito SET vencimiento = current_date + 365 WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = 16);
       SET LOCAL ROLE rol_cliente; CALL pr_contratar_hosting(16, 'rol-cliente.chibchaweb.co', 'UNIX', 1, 1, 'REF-ROL')$q$);
CALL pg_temp.caso('RNF-03 roles', 'rol_distribuidor no registra cheques',
    $q$SET LOCAL ROLE rol_distribuidor; INSERT INTO cheque (id_comision, numero, beneficiario, monto, fecha_emision) VALUES (1, 'X', 'X', 1, current_date)$q$,
    p_error => '42501');
CALL pg_temp.caso('RNF-03 roles', 'rol_administrativo calcula comisiones',
    $q$SET LOCAL ROLE rol_administrativo; CALL pr_calcular_comisiones('2026-10-01')$q$);
CALL pg_temp.caso('RNF-03 roles', 'rol_tareas registra una renovación',
    $q$SET LOCAL ROLE rol_tareas; CALL pr_registrar_renovacion(1, 'REF-TAREAS', '2026-11-10', NULL)$q$);
CALL pg_temp.caso('RNF-03 roles', 'rol_tareas no ejecuta pr_escalar_ticket',
    $q$SET LOCAL ROLE rol_tareas; CALL pr_escalar_ticket(2, 8, 'x')$q$, p_error => '42501');

-- =====================================================================
-- T04 · Índices de rendimiento (ver docs/bd/rendimiento.md)
-- =====================================================================
CALL pg_temp.caso('T04 índices', 'Existen los índices de T04',
    $q$SELECT 1$q$,
    p_verif => $q$(SELECT count(*) = 4 FROM pg_indexes
                   WHERE schemaname = 'public'
                     AND indexname IN ('idx_pago_por_comisionar', 'idx_pago_comision',
                                       'idx_suscripcion_titular', 'idx_movimiento_ticket'))$q$);
CALL pg_temp.caso('T04 índices', 'La base de una comisión usa idx_pago_comision',
    $q$SET LOCAL enable_seqscan = off$q$,
    p_verif => $q$(SELECT pg_temp.plan_usa('SELECT sum(monto) FROM pago WHERE id_comision = 1', 'idx_pago_comision'))$q$);
CALL pg_temp.caso('T04 índices', 'Los pagos por comisionar usan idx_pago_por_comisionar',
    $q$SET LOCAL enable_seqscan = off$q$,
    p_verif => $q$(SELECT pg_temp.plan_usa($s$SELECT count(*) FROM pago WHERE estado = 'EXITOSO' AND NOT comisionado
                                             AND fecha >= DATE '2026-10-01' AND fecha < DATE '2026-11-01'$s$,
                                          'idx_pago_por_comisionar'))$q$);

-- =====================================================================
-- T05 · Función fn_monto_periodo y vistas de consulta
-- =====================================================================
CALL pg_temp.caso('T05 fn_monto_periodo', 'Coincide con la fórmula en los 3 paquetes × 4 planes',
    $q$SELECT 1$q$,
    p_verif => $q$(SELECT count(*) = 12 AND bool_and(fn_monto_periodo(pq.id, pl.id)
                                                   = round(pq.tarifa_mensual * pl.meses * (1 - pl.descuento), 2))
                   FROM paquete_hosting pq CROSS JOIN plan_pago pl)$q$);
CALL pg_temp.caso('T05 fn_monto_periodo', 'Paquete que no existe',
    $q$SELECT fn_monto_periodo(999, 1)$q$, p_error => 'El paquete 999 no existe');
CALL pg_temp.caso('T05 fn_monto_periodo', 'Plan que no existe',
    $q$SELECT fn_monto_periodo(1, 999)$q$, p_error => 'El plan de pago 999 no existe');
CALL pg_temp.caso('T05 fn_monto_periodo', 'pr_contratar_hosting cobra fn_monto_periodo',
    $q$UPDATE tarjeta_credito SET vencimiento = current_date + 365 WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = 16);
       CALL pr_contratar_hosting(16, 'monto-t05.chibchaweb.co', 'UNIX', 3, 4, 'REF-T05')$q$,
    p_verif => $q$(SELECT p.monto = fn_monto_periodo(3, 4)
                     FROM pago p JOIN suscripcion s ON s.id = p.id_suscripcion
                     JOIN sitio_web w ON w.id = s.id_sitio
                    WHERE w.subdominio = 'monto-t05.chibchaweb.co')$q$);
CALL pg_temp.caso('T05 fn_monto_periodo', 'pr_registrar_renovacion cobra fn_monto_periodo',
    $q$CALL pr_registrar_renovacion(1, 'REF-T05-R', '2026-11-10', NULL)$q$,
    p_verif => $q$(SELECT p.monto = fn_monto_periodo(s.id_paquete, s.id_plan)
                     FROM pago p JOIN suscripcion s ON s.id = p.id_suscripcion
                    WHERE p.referencia_franquicia = 'REF-T05-R')$q$);

CALL pg_temp.caso('T05 vistas', 'v_comision_detalle: base y monto iguales a la consulta original',
    $q$SELECT 1$q$,
    p_verif => $q$(SELECT count(*) = (SELECT count(*) FROM comision)
                      AND bool_and(v.base = o.base AND v.monto = round(o.base * o.porcentaje, 2)
                                   AND v.pagada = (o.numero IS NOT NULL))
                     FROM v_comision_detalle v
                     JOIN (SELECT c.id, c.porcentaje, coalesce(sum(p.monto), 0) AS base, ch.numero
                             FROM comision c
                             LEFT JOIN pago p ON p.id_comision = c.id
                             LEFT JOIN cheque ch ON ch.id_comision = c.id
                            GROUP BY c.id, ch.numero) o ON o.id = v.id)$q$);
CALL pg_temp.caso('T05 vistas', 'v_comision_detalle: el cheque tiene el monto de la vista (RN-18)',
    $q$SELECT 1$q$,
    p_verif => $q$(SELECT bool_and(cheque_monto = monto) FROM v_comision_detalle WHERE pagada)$q$);
CALL pg_temp.caso('T05 vistas', 'v_bandeja_tickets: solo ABIERTO o ESCALADO, todos los que hay',
    $q$SELECT 1$q$,
    p_verif => $q$(SELECT count(*) = (SELECT count(*) FROM ticket WHERE estado <> 'RESUELTO')
                      AND bool_and(estado IN ('ABIERTO', 'ESCALADO'))
                     FROM v_bandeja_tickets)$q$);
CALL pg_temp.caso('T05 vistas', 'v_bandeja_tickets: un ticket resuelto sale de la bandeja',
    $q$INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, observacion, estado_resultante)
       SELECT id, 8, id_nivel_actual, 'Resuelto en la prueba', 'RESUELTO' FROM v_bandeja_tickets ORDER BY id LIMIT 1$q$,
    p_verif => $q$(SELECT count(*) = (SELECT count(*) FROM ticket WHERE estado <> 'RESUELTO') FROM v_bandeja_tickets)$q$);
CALL pg_temp.caso('T05 vistas', 'v_suscripciones_por_vencer: solo activas, con el monto de renovación',
    $q$SELECT 1$q$,
    p_verif => $q$(SELECT count(*) = (SELECT count(*) FROM suscripcion WHERE activa)
                      AND bool_and(v.monto_renovacion = fn_monto_periodo(s.id_paquete, s.id_plan))
                     FROM v_suscripciones_por_vencer v JOIN suscripcion s ON s.id = v.id)$q$);
CALL pg_temp.caso('T05 vistas', 'v_suscripciones_por_vencer: una suscripción renovada sale del corte',
    $q$CALL pr_registrar_renovacion(1, 'REF-T05-V', '2026-11-10', NULL)$q$,
    p_verif => $q$NOT EXISTS (SELECT 1 FROM v_suscripciones_por_vencer WHERE id = 1 AND fecha_corte <= DATE '2026-11-10')$q$);
CALL pg_temp.caso('T05 vistas', 'mv_resumen_mensual: suma lo mismo que los pagos EXITOSO',
    $q$SELECT 1$q$,
    p_verif => $q$(SELECT sum(ingresos) = (SELECT sum(monto) FROM pago WHERE estado = 'EXITOSO') FROM mv_resumen_mensual)$q$);
CALL pg_temp.caso('T05 vistas', 'mv_resumen_mensual: REFRESH CONCURRENTLY toma un pago nuevo',
    $q$CALL pr_registrar_renovacion(1, 'REF-T05-M', '2026-11-10', NULL);
       REFRESH MATERIALIZED VIEW CONCURRENTLY mv_resumen_mensual$q$,
    p_verif => $q$(SELECT sum(ingresos) = (SELECT sum(monto) FROM pago WHERE estado = 'EXITOSO') FROM mv_resumen_mensual)$q$);

CALL pg_temp.caso('T05 vistas', 'rol_soporte lee v_bandeja_tickets',
    $q$SET LOCAL ROLE rol_soporte; CREATE TEMP TABLE x AS SELECT * FROM v_bandeja_tickets$q$,
    p_verif => $q$(SELECT count(*) > 0 FROM x)$q$);
CALL pg_temp.caso('T05 vistas', 'rol_soporte no lee v_comision_detalle',
    $q$SET LOCAL ROLE rol_soporte; CREATE TEMP TABLE x AS SELECT * FROM v_comision_detalle$q$, p_error => '42501');
CALL pg_temp.caso('T05 vistas', 'rol_distribuidor lee v_comision_detalle',
    $q$SET LOCAL ROLE rol_distribuidor; CREATE TEMP TABLE x AS SELECT * FROM v_comision_detalle$q$,
    p_verif => $q$(SELECT count(*) > 0 FROM x)$q$);
CALL pg_temp.caso('T05 vistas', 'rol_tareas lee v_suscripciones_por_vencer',
    $q$SET LOCAL ROLE rol_tareas; CREATE TEMP TABLE x AS SELECT * FROM v_suscripciones_por_vencer$q$,
    p_verif => $q$(SELECT count(*) > 0 FROM x)$q$);
CALL pg_temp.caso('T05 vistas', 'rol_cliente no lee mv_resumen_mensual',
    $q$SET LOCAL ROLE rol_cliente; CREATE TEMP TABLE x AS SELECT * FROM mv_resumen_mensual$q$, p_error => '42501');

-- =====================================================================
-- Resultado
-- =====================================================================
-- Casos que fallaron (no devuelve filas si todo pasó)
SELECT grupo, caso, detalle FROM resultado WHERE NOT ok ORDER BY n;

SELECT grupo, count(*) FILTER (WHERE ok) AS pasaron, count(*) FILTER (WHERE NOT ok) AS fallaron
  FROM resultado GROUP BY grupo ORDER BY min(n);

SELECT count(*) AS total, count(*) FILTER (WHERE ok) AS pasaron, count(*) FILTER (WHERE NOT ok) AS fallaron
  FROM resultado;

DO $$
DECLARE
    v_fallas INTEGER;
BEGIN
    SELECT count(*) INTO v_fallas FROM resultado WHERE NOT ok;
    IF v_fallas > 0 THEN
        RAISE EXCEPTION '% caso(s) de prueba fallaron', v_fallas;
    END IF;
    RAISE NOTICE 'Todas las pruebas pasaron';
END; $$;

ROLLBACK;
