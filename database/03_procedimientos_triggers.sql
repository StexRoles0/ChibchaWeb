-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas · Entrega 2
-- 03_procedimientos_triggers.sql — lógica en la base de datos
-- (ejecutar después de 01_create.sql y 02_datos.sql)
--
-- Casos de uso (Entrega 1, sección 4):
--   RF-07  pr_contratar_hosting     (PA + TX)
--   RF-09  pr_calcular_comisiones   (PA + TX)
--   RF-08  pr_registrar_renovacion  (PA + TX)
--   RF-14  pr_escalar_ticket        (PA)
-- Triggers (Entrega 1, sección 6):
--   RN-11  trg_categoria_comision     BEFORE INSERT ON comision
--   RN-12  trg_validar_tarjeta_pago   BEFORE INSERT ON pago
--   RN-13  trg_validar_nivel_ticket   BEFORE INSERT ON movimiento_ticket
--   RN-14  trg_actualizar_ticket      AFTER  INSERT ON movimiento_ticket
-- =====================================================================

-- =====================================================================
-- TRIGGERS
-- =====================================================================

-- RN-11 · La categoría y el porcentaje de cada comisión se determinan
-- automáticamente: PREMIUM (15 %) si los clientes referidos del distribuidor
-- tienen más de 100 sitios con suscripción activa; BASICO (10 %) si no.
CREATE OR REPLACE FUNCTION fn_categoria_comision()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_dominios  INTEGER;
BEGIN
    SELECT count(*) INTO v_dominios
      FROM suscripcion s
      JOIN cliente c ON c.id = s.id_titular
     WHERE c.id_distribuidor = NEW.id_beneficiario
       AND s.activa;

    SELECT count(*) INTO NEW.clientes_referidos
      FROM cliente c
      JOIN usuario u ON u.id = c.id
     WHERE c.id_distribuidor = NEW.id_beneficiario
       AND u.activo;

    IF v_dominios > 100 THEN
        NEW.nombre_categoria := 'PREMIUM';
        NEW.porcentaje       := 0.15;
    ELSE
        NEW.nombre_categoria := 'BASICO';
        NEW.porcentaje       := 0.10;
    END IF;
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_categoria_comision
    BEFORE INSERT ON comision
    FOR EACH ROW EXECUTE FUNCTION fn_categoria_comision();

-- RN-12 · No se puede registrar un pago con una tarjeta cuya fecha de
-- vencimiento es anterior a la fecha del pago (la tarjeta está en otra tabla).
CREATE OR REPLACE FUNCTION fn_validar_tarjeta_pago()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_vencimiento  DATE;
    v_digitos      CHAR(4);
BEGIN
    SELECT t.vencimiento, t.ultimos_digitos
      INTO v_vencimiento, v_digitos
      FROM suscripcion s
      JOIN cliente c         ON c.id = s.id_titular
      JOIN tarjeta_credito t ON t.id = c.id_medio_pago
     WHERE s.id = NEW.id_suscripcion;

    IF FOUND AND NEW.fecha::date > v_vencimiento THEN
        RAISE EXCEPTION 'No se puede registrar el pago del %: la tarjeta terminada en % venció el %',
            NEW.fecha::date, v_digitos, v_vencimiento;
    END IF;
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_validar_tarjeta_pago
    BEFORE INSERT ON pago
    FOR EACH ROW EXECUTE FUNCTION fn_validar_tarjeta_pago();

-- RN-13 · El nivel de un ticket solo puede subir; nunca baja.
CREATE OR REPLACE FUNCTION fn_validar_nivel_ticket()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_orden_actual  SMALLINT;
    v_nombre_actual VARCHAR(40);
    v_orden_nuevo   SMALLINT;
BEGIN
    SELECT n.orden, n.nombre INTO v_orden_actual, v_nombre_actual
      FROM ticket t
      JOIN nivel_servicio n ON n.id = t.id_nivel_actual
     WHERE t.id = NEW.id_ticket;

    SELECT orden INTO v_orden_nuevo
      FROM nivel_servicio WHERE id = NEW.id_nivel_resultante;

    IF v_orden_nuevo < v_orden_actual THEN
        RAISE EXCEPTION 'El ticket % está en el nivel % (%) y no puede bajar al nivel %',
            NEW.id_ticket, v_orden_actual, v_nombre_actual, v_orden_nuevo;
    END IF;
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_validar_nivel_ticket
    BEFORE INSERT ON movimiento_ticket
    FOR EACH ROW EXECUTE FUNCTION fn_validar_nivel_ticket();

-- RN-14 · Todo movimiento registrado de un ticket actualiza automáticamente
-- su nivel y su estado actuales (efecto sobre otra tabla).
CREATE OR REPLACE FUNCTION fn_actualizar_ticket()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    UPDATE ticket
       SET id_nivel_actual = NEW.id_nivel_resultante,
           estado          = NEW.estado_resultante
     WHERE id = NEW.id_ticket;
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_actualizar_ticket
    AFTER INSERT ON movimiento_ticket
    FOR EACH ROW EXECUTE FUNCTION fn_actualizar_ticket();

-- =====================================================================
-- PROCEDIMIENTOS ALMACENADOS
-- =====================================================================

-- RF-07 · Contratar hosting: registra el sitio web, la suscripción y el
-- primer pago en una sola operación. Si cualquier paso falla, no queda nada.
CREATE OR REPLACE PROCEDURE pr_contratar_hosting(
    p_cliente     INTEGER,
    p_subdominio  VARCHAR,
    p_plataforma  VARCHAR,
    p_paquete     INTEGER,
    p_plan        INTEGER,
    p_referencia  VARCHAR   -- autorización de la franquicia; NULL = cobro rechazado
)
LANGUAGE plpgsql AS $$
DECLARE
    v_activo       BOOLEAN;
    v_vencimiento  DATE;
    v_digitos      CHAR(4);
    v_tarifa       NUMERIC(10,2);
    v_paquete      VARCHAR(40);
    v_meses        SMALLINT;
    v_descuento    NUMERIC(4,2);
    v_monto        NUMERIC(10,2);
    v_sitio        INTEGER;
    v_suscripcion  INTEGER;
BEGIN
    -- Cliente activo y su tarjeta (se bloquea la fila del cliente)
    SELECT u.activo, t.vencimiento, t.ultimos_digitos
      INTO v_activo, v_vencimiento, v_digitos
      FROM cliente c
      JOIN usuario u         ON u.id = c.id
      JOIN tarjeta_credito t ON t.id = c.id_medio_pago
     WHERE c.id = p_cliente
       FOR UPDATE OF c;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El cliente % no existe', p_cliente;
    END IF;
    IF NOT v_activo THEN
        RAISE EXCEPTION 'El cliente % está inactivo y no puede contratar', p_cliente;
    END IF;
    IF v_vencimiento < current_date THEN
        RAISE EXCEPTION 'La tarjeta terminada en % del cliente % venció el %: actualícela antes de contratar',
            v_digitos, p_cliente, v_vencimiento;
    END IF;

    -- Paquete, plan, plataforma y subdominio
    SELECT nombre, tarifa_mensual INTO v_paquete, v_tarifa
      FROM paquete_hosting WHERE id = p_paquete;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El paquete % no existe', p_paquete;
    END IF;

    SELECT meses, descuento INTO v_meses, v_descuento
      FROM plan_pago WHERE id = p_plan;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El plan de pago % no existe', p_plan;
    END IF;

    IF p_plataforma IS NULL OR upper(p_plataforma) NOT IN ('WINDOWS', 'UNIX') THEN
        RAISE EXCEPTION 'La plataforma % no es válida: use WINDOWS o UNIX', p_plataforma;
    END IF;

    IF p_subdominio IS NULL OR trim(p_subdominio) = '' THEN
        RAISE EXCEPTION 'Debe indicar el subdominio del sitio';
    END IF;
    IF EXISTS (SELECT 1 FROM sitio_web WHERE subdominio = lower(trim(p_subdominio))) THEN
        RAISE EXCEPTION 'El subdominio % ya está registrado', lower(trim(p_subdominio));
    END IF;

    -- Monto del primer ciclo y resultado del cobro
    v_monto := round(v_tarifa * v_meses * (1 - v_descuento), 2);
    IF p_referencia IS NULL THEN
        RAISE EXCEPTION 'La franquicia rechazó el cobro de % USD a la tarjeta terminada en %: no se crea la suscripción',
            v_monto, v_digitos;
    END IF;

    -- Operaciones
    INSERT INTO sitio_web (subdominio, plataforma)
    VALUES (lower(trim(p_subdominio)), upper(p_plataforma))
    RETURNING id INTO v_sitio;

    INSERT INTO suscripcion (id_titular, id_sitio, id_paquete, id_plan, fecha_inicio, fecha_corte)
    VALUES (p_cliente, v_sitio, p_paquete, p_plan,
            current_date, (current_date + make_interval(months => v_meses))::date)
    RETURNING id INTO v_suscripcion;

    INSERT INTO pago (id_suscripcion, monto, estado, referencia_franquicia)
    VALUES (v_suscripcion, v_monto, 'EXITOSO', p_referencia);   -- trigger RN-12

    RAISE NOTICE 'Suscripción % creada: sitio %, paquete %, % meses, cobro de % USD',
        v_suscripcion, lower(trim(p_subdominio)), v_paquete, v_meses, v_monto;
END; $$;

-- RF-09 · Calcular la comisión de un mes para todos los distribuidores.
-- p_mes es el primer día del mes a liquidar, por ejemplo DATE '2026-10-01'.
CREATE OR REPLACE PROCEDURE pr_calcular_comisiones(p_mes DATE)
LANGUAGE plpgsql AS $$
DECLARE
    v_fin       DATE;
    v_dist      RECORD;
    v_pagos     INTEGER;
    v_base      NUMERIC(12,2);
    v_comision  INTEGER;
    v_categoria VARCHAR(20);
    v_pct       NUMERIC(4,2);
    v_total     INTEGER := 0;
BEGIN
    IF p_mes IS NULL OR EXTRACT(DAY FROM p_mes) <> 1 THEN
        RAISE EXCEPTION 'El mes debe indicarse con su primer día, por ejemplo 2026-10-01 (se recibió %)', p_mes;
    END IF;
    v_fin := (p_mes + INTERVAL '1 month' - INTERVAL '1 day')::date;
    IF v_fin >= current_date THEN
        RAISE EXCEPTION 'El mes de % aún no ha terminado: las comisiones se calculan después del %',
            to_char(p_mes, 'YYYY-MM'), v_fin;
    END IF;

    -- Bloquea a todos los distribuidores activos, en orden de id. Una segunda
    -- ejecución simultánea espera aquí hasta que la primera termine.
    PERFORM d.id
       FROM distribuidor d
       JOIN usuario u ON u.id = d.id
      WHERE u.activo
      ORDER BY d.id
        FOR UPDATE OF d;

    IF EXISTS (SELECT 1 FROM comision WHERE fecha_inicio = p_mes) THEN
        RAISE EXCEPTION 'Las comisiones de % ya fueron calculadas', to_char(p_mes, 'YYYY-MM');
    END IF;

    FOR v_dist IN
        SELECT d.id, u.nombre
          FROM distribuidor d
          JOIN usuario u ON u.id = d.id
         WHERE u.activo
         ORDER BY d.id
    LOOP
        -- Pagos aprobados del mes, de clientes referidos, aún sin comisión
        -- (se bloquean para que nadie los comisione dos veces)
        PERFORM p.id
           FROM pago p
           JOIN suscripcion s ON s.id = p.id_suscripcion
           JOIN cliente c     ON c.id = s.id_titular
          WHERE c.id_distribuidor = v_dist.id
            AND p.estado = 'EXITOSO'
            AND NOT p.comisionado
            AND p.fecha >= p_mes
            AND p.fecha <  p_mes + INTERVAL '1 month'
            FOR UPDATE OF p;

        SELECT count(*), coalesce(sum(p.monto), 0) INTO v_pagos, v_base
          FROM pago p
          JOIN suscripcion s ON s.id = p.id_suscripcion
          JOIN cliente c     ON c.id = s.id_titular
         WHERE c.id_distribuidor = v_dist.id
           AND p.estado = 'EXITOSO'
           AND NOT p.comisionado
           AND p.fecha >= p_mes
           AND p.fecha <  p_mes + INTERVAL '1 month';

        CONTINUE WHEN v_pagos = 0;

        -- clientes_referidos, nombre_categoria y porcentaje los asigna el trigger RN-11
        INSERT INTO comision (id_beneficiario, fecha_inicio, fecha_fin)
        VALUES (v_dist.id, p_mes, v_fin)
        RETURNING id, nombre_categoria, porcentaje INTO v_comision, v_categoria, v_pct;

        UPDATE pago p
           SET comisionado = TRUE, id_comision = v_comision
          FROM suscripcion s, cliente c
         WHERE s.id = p.id_suscripcion
           AND c.id = s.id_titular
           AND c.id_distribuidor = v_dist.id
           AND p.estado = 'EXITOSO'
           AND NOT p.comisionado
           AND p.fecha >= p_mes
           AND p.fecha <  p_mes + INTERVAL '1 month';

        v_total := v_total + 1;
        RAISE NOTICE '%: % pago(s), base % USD, categoría % (% %%) → comisión % USD',
            v_dist.nombre, v_pagos, v_base, v_categoria, v_pct * 100, round(v_base * v_pct, 2);
    END LOOP;

    RAISE NOTICE 'Comisiones de %: % distribuidores liquidados', to_char(p_mes, 'YYYY-MM'), v_total;
END; $$;

-- RF-08 · Registrar el pago de renovación de una suscripción cuya fecha de
-- corte llegó. La tarea programada recorre las suscripciones vencidas, pide la
-- autorización a la franquicia (simulada) y llama este procedimiento por cada
-- una, cada llamada en su propia transacción.
--   · p_referencia: autorización de la franquicia; NULL = cobro rechazado.
--   · p_fecha: día de la corrida (por defecto hoy).
--   · p_resultado (INOUT): EXITOSO, FALLIDO o TARJETA_VENCIDA.
-- Aprobado: pago EXITOSO y la fecha de corte avanza los meses del plan.
-- Rechazado: pago FALLIDO y la suscripción queda inactiva.
-- Tarjeta vencida: no se registra pago (RN-12) y la suscripción queda inactiva.
CREATE OR REPLACE PROCEDURE pr_registrar_renovacion(
    p_suscripcion  INTEGER,
    p_referencia   VARCHAR,
    p_fecha        DATE    DEFAULT current_date,
    INOUT p_resultado VARCHAR DEFAULT NULL
)
LANGUAGE plpgsql AS $$
DECLARE
    v_activa       BOOLEAN;
    v_corte        DATE;
    v_meses        SMALLINT;
    v_descuento    NUMERIC(4,2);
    v_tarifa       NUMERIC(10,2);
    v_vencimiento  DATE;
    v_digitos      CHAR(4);
    v_monto        NUMERIC(10,2);
    v_fecha_pago   TIMESTAMP;
BEGIN
    IF p_fecha IS NULL THEN
        p_fecha := current_date;
    END IF;

    -- Bloquea la suscripción: dos corridas simultáneas no la cobran dos veces
    SELECT s.activa, s.fecha_corte, pl.meses, pl.descuento, pq.tarifa_mensual,
           t.vencimiento, t.ultimos_digitos
      INTO v_activa, v_corte, v_meses, v_descuento, v_tarifa, v_vencimiento, v_digitos
      FROM suscripcion s
      JOIN plan_pago pl       ON pl.id = s.id_plan
      JOIN paquete_hosting pq ON pq.id = s.id_paquete
      JOIN cliente c          ON c.id = s.id_titular
      JOIN tarjeta_credito t  ON t.id = c.id_medio_pago
     WHERE s.id = p_suscripcion
       FOR UPDATE OF s;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'La suscripción % no existe', p_suscripcion;
    END IF;
    IF NOT v_activa THEN
        RAISE EXCEPTION 'La suscripción % está inactiva y no se renueva', p_suscripcion;
    END IF;
    IF v_corte > p_fecha THEN
        RAISE EXCEPTION 'La suscripción % vence el %: aún no corresponde renovarla', p_suscripcion, v_corte;
    END IF;

    -- Tarjeta vencida: la franquicia no autoriza y RN-12 impide registrar el pago
    IF v_vencimiento < p_fecha THEN
        UPDATE suscripcion SET activa = FALSE WHERE id = p_suscripcion;
        p_resultado := 'TARJETA_VENCIDA';
        RAISE NOTICE 'Suscripción %: la tarjeta terminada en % venció el %; queda inactiva',
            p_suscripcion, v_digitos, v_vencimiento;
        RETURN;
    END IF;

    v_monto := round(v_tarifa * v_meses * (1 - v_descuento), 2);
    v_fecha_pago := CASE WHEN p_fecha = current_date THEN localtimestamp ELSE p_fecha::timestamp END;

    IF p_referencia IS NULL OR trim(p_referencia) = '' THEN
        INSERT INTO pago (id_suscripcion, monto, fecha, estado)
        VALUES (p_suscripcion, v_monto, v_fecha_pago, 'FALLIDO');            -- trigger RN-12
        UPDATE suscripcion SET activa = FALSE WHERE id = p_suscripcion;
        p_resultado := 'FALLIDO';
        RAISE NOTICE 'Suscripción %: cobro de % USD rechazado; queda inactiva', p_suscripcion, v_monto;
    ELSE
        INSERT INTO pago (id_suscripcion, monto, fecha, estado, referencia_franquicia)
        VALUES (p_suscripcion, v_monto, v_fecha_pago, 'EXITOSO', trim(p_referencia));   -- trigger RN-12
        UPDATE suscripcion
           SET fecha_corte = (v_corte + make_interval(months => v_meses))::date
         WHERE id = p_suscripcion;
        p_resultado := 'EXITOSO';
        RAISE NOTICE 'Suscripción %: cobro de % USD aprobado; nuevo corte %',
            p_suscripcion, v_monto, (v_corte + make_interval(months => v_meses))::date;
    END IF;
END; $$;

-- RF-14 · Escalar un ticket al siguiente nivel de servicio registrando el
-- motivo. El nivel y el estado del ticket los actualiza el trigger RN-14.
CREATE OR REPLACE PROCEDURE pr_escalar_ticket(
    p_ticket    INTEGER,
    p_empleado  INTEGER,
    p_motivo    TEXT
)
LANGUAGE plpgsql AS $$
DECLARE
    v_rol         VARCHAR(40);
    v_activo      BOOLEAN;
    v_estado      VARCHAR(10);
    v_orden       SMALLINT;
    v_nombre      VARCHAR(40);
    v_es_ultimo   BOOLEAN;
    v_siguiente   INTEGER;
    v_nombre_sig  VARCHAR(40);
BEGIN
    IF p_motivo IS NULL OR trim(p_motivo) = '' THEN
        RAISE EXCEPTION 'Debe indicar el motivo del escalamiento';
    END IF;

    SELECT r.nombre, u.activo INTO v_rol, v_activo
      FROM empleado e
      JOIN usuario u ON u.id = e.id
      JOIN rol r     ON r.id = e.id_rol
     WHERE e.id = p_empleado;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El empleado % no existe', p_empleado;
    END IF;
    IF v_rol <> 'Soporte' OR NOT v_activo THEN
        RAISE EXCEPTION 'El empleado % no es un empleado activo de soporte (rol: %)', p_empleado, v_rol;
    END IF;

    -- Bloquea el ticket antes de validar su nivel
    SELECT t.estado, n.orden, n.nombre, n.es_ultimo
      INTO v_estado, v_orden, v_nombre, v_es_ultimo
      FROM ticket t
      JOIN nivel_servicio n ON n.id = t.id_nivel_actual
     WHERE t.id = p_ticket
       FOR UPDATE OF t;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El ticket % no existe', p_ticket;
    END IF;
    IF v_estado = 'RESUELTO' THEN
        RAISE EXCEPTION 'El ticket % ya está resuelto y no se puede escalar', p_ticket;
    END IF;
    IF v_es_ultimo THEN
        RAISE EXCEPTION 'El ticket % ya está en el nivel % (%), el último nivel de servicio',
            p_ticket, v_orden, v_nombre;
    END IF;

    SELECT id, nombre INTO v_siguiente, v_nombre_sig
      FROM nivel_servicio WHERE orden = v_orden + 1;

    INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, observacion, estado_resultante)
    VALUES (p_ticket, p_empleado, v_siguiente, trim(p_motivo), 'ESCALADO');   -- triggers RN-13 y RN-14

    RAISE NOTICE 'Ticket % escalado del nivel % (%) al nivel % (%)',
        p_ticket, v_orden, v_nombre, v_orden + 1, v_nombre_sig;
END; $$;
