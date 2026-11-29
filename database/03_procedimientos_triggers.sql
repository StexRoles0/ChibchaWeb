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
-- Triggers de integridad (T02):
--   RN-15  trg_proteger_ticket        BEFORE UPDATE OF id_nivel_actual, estado ON ticket
--   RN-16  trg_baja_logica_*          BEFORE DELETE ON usuario, cliente, empleado,
--                                     distribuidor y suscripcion
--   RN-17  trg_fecha_modificacion     BEFORE UPDATE ON usuario
--   RN-18  trg_validar_cheque         BEFORE INSERT OR UPDATE ON cheque
--   RN-19  trg_proteger_pago_comisionado  BEFORE UPDATE OR DELETE ON pago
--
-- Funciones y vistas de consulta (T05):
--   fn_monto_periodo(paquete, plan)   monto de un periodo (RF-07, RF-08)
--   v_comision_detalle                comisiones con base, monto y cheque (RF-09, RF-10, RF-11)
--   v_bandeja_tickets                 tickets abiertos o escalados (RF-13)
--   v_suscripciones_por_vencer        suscripciones activas y su próximo cobro (RF-08)
--   mv_resumen_mensual                ingresos por mes, paquete y plan (vista materializada)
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
-- La marca de sesión chibcha.movimiento_ticket le indica a trg_proteger_ticket
-- (RN-15) que el cambio viene de un movimiento; se borra apenas termina el UPDATE.
CREATE OR REPLACE FUNCTION fn_actualizar_ticket()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    PERFORM set_config('chibcha.movimiento_ticket', NEW.id::text, true);
    UPDATE ticket
       SET id_nivel_actual = NEW.id_nivel_resultante,
           estado          = NEW.estado_resultante
     WHERE id = NEW.id_ticket;
    PERFORM set_config('chibcha.movimiento_ticket', '', true);
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_actualizar_ticket
    AFTER INSERT ON movimiento_ticket
    FOR EACH ROW EXECUTE FUNCTION fn_actualizar_ticket();

-- =====================================================================
-- TRIGGERS DE INTEGRIDAD (T02)
-- =====================================================================

-- RN-15 · El nivel y el estado de un ticket solo cambian al registrar un
-- movimiento (RN-14). Un UPDATE directo de esas columnas se rechaza.
CREATE OR REPLACE FUNCTION fn_proteger_ticket()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF (NEW.id_nivel_actual IS DISTINCT FROM OLD.id_nivel_actual
        OR NEW.estado IS DISTINCT FROM OLD.estado)
       AND coalesce(current_setting('chibcha.movimiento_ticket', true), '') = '' THEN
        RAISE EXCEPTION 'El nivel y el estado del ticket % solo cambian registrando un movimiento en movimiento_ticket',
            OLD.id;
    END IF;
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_proteger_ticket
    BEFORE UPDATE OF id_nivel_actual, estado ON ticket
    FOR EACH ROW EXECUTE FUNCTION fn_proteger_ticket();

-- RN-16 · Las bajas son lógicas: no se borran usuarios (ni sus perfiles de
-- cliente, empleado o distribuidor) ni suscripciones.
CREATE OR REPLACE FUNCTION fn_impedir_borrado()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'suscripcion' THEN
        RAISE EXCEPTION 'No se puede borrar la suscripción %: las bajas son lógicas, use activa = false', OLD.id;
    END IF;
    RAISE EXCEPTION 'No se puede borrar el registro % de %: las bajas son lógicas, use usuario.activo = false',
        OLD.id, TG_TABLE_NAME;
END; $$;

CREATE OR REPLACE TRIGGER trg_baja_logica_usuario
    BEFORE DELETE ON usuario
    FOR EACH ROW EXECUTE FUNCTION fn_impedir_borrado();

CREATE OR REPLACE TRIGGER trg_baja_logica_cliente
    BEFORE DELETE ON cliente
    FOR EACH ROW EXECUTE FUNCTION fn_impedir_borrado();

CREATE OR REPLACE TRIGGER trg_baja_logica_empleado
    BEFORE DELETE ON empleado
    FOR EACH ROW EXECUTE FUNCTION fn_impedir_borrado();

CREATE OR REPLACE TRIGGER trg_baja_logica_distribuidor
    BEFORE DELETE ON distribuidor
    FOR EACH ROW EXECUTE FUNCTION fn_impedir_borrado();

CREATE OR REPLACE TRIGGER trg_baja_logica_suscripcion
    BEFORE DELETE ON suscripcion
    FOR EACH ROW EXECUTE FUNCTION fn_impedir_borrado();

-- RN-17 · usuario.fecha_modificacion se actualiza cuando cambia la fila. Si la
-- sentencia ya trae un valor nuevo para la columna, se respeta. Se usa la hora
-- real (clock_timestamp, en la zona de la sesión, igual que el DEFAULT) y nunca
-- queda antes de fecha_registro.
CREATE OR REPLACE FUNCTION fn_fecha_modificacion()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.fecha_modificacion IS NOT DISTINCT FROM OLD.fecha_modificacion
       AND NEW IS DISTINCT FROM OLD THEN
        NEW.fecha_modificacion := greatest(clock_timestamp()::timestamp, NEW.fecha_registro);
    END IF;
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_fecha_modificacion
    BEFORE UPDATE ON usuario
    FOR EACH ROW EXECUTE FUNCTION fn_fecha_modificacion();

-- RN-18 · El cheque de una comisión (RF-10) se emite después de que termina el
-- mes liquidado, por el monto exacto de la comisión, round(base × porcentaje, 2),
-- donde la base es la suma de los pagos con ese id_comision, y a nombre del
-- distribuidor.
CREATE OR REPLACE FUNCTION fn_validar_cheque()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_fin         DATE;
    v_porcentaje  NUMERIC(4,2);
    v_nombre      VARCHAR(120);
    v_monto       NUMERIC(12,2);
BEGIN
    SELECT c.fecha_fin, c.porcentaje, u.nombre
      INTO v_fin, v_porcentaje, v_nombre
      FROM comision c
      JOIN usuario u ON u.id = c.id_beneficiario
     WHERE c.id = NEW.id_comision;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'La comisión % no existe', NEW.id_comision;
    END IF;

    IF NEW.fecha_emision < v_fin THEN
        RAISE EXCEPTION 'El cheque de la comisión % no puede emitirse el %: el periodo liquidado termina el %',
            NEW.id_comision, NEW.fecha_emision, v_fin;
    END IF;

    SELECT round(coalesce(sum(p.monto), 0) * v_porcentaje, 2) INTO v_monto
      FROM pago p
     WHERE p.id_comision = NEW.id_comision;
    IF NEW.monto <> v_monto THEN
        RAISE EXCEPTION 'El monto del cheque de la comisión % debe ser % USD (se recibió %)',
            NEW.id_comision, v_monto, NEW.monto;
    END IF;

    IF NEW.beneficiario <> v_nombre THEN
        RAISE EXCEPTION 'El cheque de la comisión % debe girarse a nombre de % (se recibió %)',
            NEW.id_comision, v_nombre, NEW.beneficiario;
    END IF;
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_validar_cheque
    BEFORE INSERT OR UPDATE ON cheque
    FOR EACH ROW EXECUTE FUNCTION fn_validar_cheque();

-- RN-19 · Un pago que ya entró en una comisión no cambia: no se modifican su
-- monto, estado, suscripción ni su comisión, y no se borra.
CREATE OR REPLACE FUNCTION fn_proteger_pago_comisionado()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.id_comision IS NOT NULL THEN
            RAISE EXCEPTION 'No se puede borrar el pago %: ya está incluido en la comisión %',
                OLD.id, OLD.id_comision;
        END IF;
        RETURN OLD;
    END IF;

    IF OLD.id_comision IS NOT NULL
       AND (NEW.monto          IS DISTINCT FROM OLD.monto
         OR NEW.estado         IS DISTINCT FROM OLD.estado
         OR NEW.id_suscripcion IS DISTINCT FROM OLD.id_suscripcion
         OR NEW.id_comision    IS DISTINCT FROM OLD.id_comision
         OR NEW.comisionado    IS DISTINCT FROM OLD.comisionado) THEN
        RAISE EXCEPTION 'El pago % ya está incluido en la comisión %: no se puede cambiar su monto, estado, suscripción ni comisión',
            OLD.id, OLD.id_comision;
    END IF;
    RETURN NEW;
END; $$;

CREATE OR REPLACE TRIGGER trg_proteger_pago_comisionado
    BEFORE UPDATE OR DELETE ON pago
    FOR EACH ROW EXECUTE FUNCTION fn_proteger_pago_comisionado();

-- =====================================================================
-- FUNCIÓN DE CONSULTA (T05)
-- =====================================================================

-- Monto de un periodo de suscripción: tarifa mensual del paquete × meses del
-- plan × (1 − descuento del plan), redondeado a 2 decimales. Es la única
-- copia de la fórmula: la usan pr_contratar_hosting, pr_registrar_renovacion
-- y v_suscripciones_por_vencer. STABLE porque lee los catálogos.
CREATE OR REPLACE FUNCTION fn_monto_periodo(p_paquete INTEGER, p_plan INTEGER)
RETURNS NUMERIC(10,2) LANGUAGE plpgsql STABLE AS $$
DECLARE
    v_tarifa     NUMERIC(10,2);
    v_meses      SMALLINT;
    v_descuento  NUMERIC(4,2);
BEGIN
    SELECT tarifa_mensual INTO v_tarifa FROM paquete_hosting WHERE id = p_paquete;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El paquete % no existe', p_paquete;
    END IF;
    SELECT meses, descuento INTO v_meses, v_descuento FROM plan_pago WHERE id = p_plan;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El plan de pago % no existe', p_plan;
    END IF;
    RETURN round(v_tarifa * v_meses * (1 - v_descuento), 2);
END; $$;

COMMENT ON FUNCTION fn_monto_periodo(INTEGER, INTEGER) IS
    'Monto de un periodo de suscripción: round(tarifa_mensual × meses × (1 − descuento), 2). La usan pr_contratar_hosting, pr_registrar_renovacion y v_suscripciones_por_vencer (T05).';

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
LANGUAGE plpgsql 
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_activo       BOOLEAN;
    v_vencimiento  DATE;
    v_digitos      CHAR(4);
    v_paquete      VARCHAR(40);
    v_meses        SMALLINT;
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
    SELECT nombre INTO v_paquete
      FROM paquete_hosting WHERE id = p_paquete;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El paquete % no existe', p_paquete;
    END IF;

    SELECT meses INTO v_meses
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
    v_monto := fn_monto_periodo(p_paquete, p_plan);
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
    v_paquete      INTEGER;
    v_plan         INTEGER;
    v_meses        SMALLINT;
    v_vencimiento  DATE;
    v_digitos      CHAR(4);
    v_monto        NUMERIC(10,2);
    v_fecha_pago   TIMESTAMP;
BEGIN
    IF p_fecha IS NULL THEN
        p_fecha := current_date;
    END IF;

    -- Bloquea la suscripción: dos corridas simultáneas no la cobran dos veces
    SELECT s.activa, s.fecha_corte, s.id_paquete, s.id_plan, pl.meses,
           t.vencimiento, t.ultimos_digitos
      INTO v_activa, v_corte, v_paquete, v_plan, v_meses, v_vencimiento, v_digitos
      FROM suscripcion s
      JOIN plan_pago pl       ON pl.id = s.id_plan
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

    v_monto := fn_monto_periodo(v_paquete, v_plan);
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
LANGUAGE plpgsql 
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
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

-- =====================================================================
-- VISTAS DE CONSULTA (T05)
-- Las vistas no llevan ORDER BY: el orden lo pone la consulta que las usa.
-- 01_create.sql las borra con DROP TABLE ... CASCADE, así que este script
-- las vuelve a crear en cada reinicio. Los GRANT están en 05_roles.sql.
-- =====================================================================

-- RF-09, RF-10, RF-11 · Comisiones con su base, su monto y su cheque. Tiene la
-- forma de ComisionBD (docs/bd/adaptacion-bd.md §3.2). La base es la suma de
-- los pagos que pr_calcular_comisiones asoció a la comisión, y el monto es
-- round(base × porcentaje, 2), el mismo que exige el trigger RN-18.
CREATE OR REPLACE VIEW v_comision_detalle WITH (security_invoker = true) AS
SELECT c.id,
       c.id_beneficiario                       AS id_distribuidor,
       u.nombre                                AS distribuidor,
       d.codigo,
       to_char(c.fecha_inicio, 'YYYY-MM')      AS mes,
       c.fecha_inicio,
       c.fecha_fin,
       c.clientes_referidos,
       c.nombre_categoria                      AS categoria,
       c.porcentaje,
       b.base,
       round(b.base * c.porcentaje, 2)         AS monto,
       ch.id IS NOT NULL                       AS pagada,
       ch.numero                               AS cheque_numero,
       ch.fecha_emision                        AS cheque_fecha_emision,
       ch.monto                                AS cheque_monto
  FROM comision c
  JOIN distribuidor d ON d.id = c.id_beneficiario
  JOIN usuario u      ON u.id = d.id
  CROSS JOIN LATERAL (SELECT coalesce(sum(p.monto), 0)::NUMERIC(12,2) AS base
                        FROM pago p
                       WHERE p.id_comision = c.id) b
  LEFT JOIN cheque ch ON ch.id_comision = c.id;

COMMENT ON VIEW v_comision_detalle IS
    'Comisiones con distribuidor, mes, base (suma de sus pagos), monto (round(base × porcentaje, 2)) y cheque si lo tiene. Forma de ComisionBD (RF-09, RF-10, RF-11). T05.';
COMMENT ON COLUMN v_comision_detalle.mes    IS 'Mes liquidado en formato AAAA-MM.';
COMMENT ON COLUMN v_comision_detalle.base   IS 'Suma de pago.monto de los pagos con este id_comision.';
COMMENT ON COLUMN v_comision_detalle.monto  IS 'Monto a pagar: round(base × porcentaje, 2). Es el monto que exige el trigger RN-18 al cheque.';
COMMENT ON COLUMN v_comision_detalle.pagada IS 'Verdadero si la comisión ya tiene cheque (RF-10).';

-- RF-13 · Bandeja de soporte: tickets ABIERTO o ESCALADO con su nivel, quién
-- lo reportó y el sitio afectado. La bandeja de un nivel es
--   SELECT * FROM v_bandeja_tickets WHERE orden_nivel = 1 ORDER BY fecha_creacion;
CREATE OR REPLACE VIEW v_bandeja_tickets WITH (security_invoker = true) AS
SELECT t.id,
       t.descripcion,
       t.categoria,
       t.estado,
       t.fecha_creacion,
       t.id_nivel_actual,
       n.nombre        AS nivel,
       n.orden         AS orden_nivel,
       t.id_reportante,
       u.nombre        AS reportante,
       u.tipo          AS tipo_reportante,
       t.id_sitio_afectado,
       w.subdominio    AS sitio
  FROM ticket t
  JOIN nivel_servicio n ON n.id = t.id_nivel_actual
  JOIN usuario u        ON u.id = t.id_reportante
  LEFT JOIN sitio_web w ON w.id = t.id_sitio_afectado
 WHERE t.estado IN ('ABIERTO', 'ESCALADO');

COMMENT ON VIEW v_bandeja_tickets IS
    'Tickets ABIERTO o ESCALADO con nivel, orden del nivel, reportante y sitio afectado (RF-13). Se filtra por orden_nivel y se ordena por fecha_creacion. T05.';
COMMENT ON COLUMN v_bandeja_tickets.orden_nivel IS 'Orden del nivel actual del ticket (1 a 3).';
COMMENT ON COLUMN v_bandeja_tickets.sitio       IS 'Subdominio del sitio afectado; nulo si el ticket no es de un sitio.';

-- RF-08 · Suscripciones activas con su fecha de corte y lo que se les va a
-- cobrar. La tarea programada toma las que ya vencieron:
--   SELECT * FROM v_suscripciones_por_vencer WHERE fecha_corte <= DATE '2026-11-10';
-- No incluye el número de la tarjeta, solo sus últimos dígitos y su vencimiento.
CREATE OR REPLACE VIEW v_suscripciones_por_vencer WITH (security_invoker = true) AS
SELECT s.id,
       s.id_titular,
       u.nombre                                  AS titular,
       w.subdominio                              AS sitio,
       pq.nombre                                 AS paquete,
       pl.nombre                                 AS plan,
       pl.meses,
       s.fecha_corte,
       s.fecha_corte - current_date              AS dias_para_corte,
       fn_monto_periodo(s.id_paquete, s.id_plan) AS monto_renovacion,
       t.ultimos_digitos,
       t.vencimiento                             AS vencimiento_tarjeta,
       t.vencimiento < s.fecha_corte             AS tarjeta_vencida_al_corte
  FROM suscripcion s
  JOIN usuario u          ON u.id = s.id_titular
  JOIN sitio_web w        ON w.id = s.id_sitio
  JOIN paquete_hosting pq ON pq.id = s.id_paquete
  JOIN plan_pago pl       ON pl.id = s.id_plan
  JOIN cliente c          ON c.id = s.id_titular
  JOIN tarjeta_credito t  ON t.id = c.id_medio_pago
 WHERE s.activa;

COMMENT ON VIEW v_suscripciones_por_vencer IS
    'Suscripciones activas con fecha de corte, días que faltan, monto de la renovación (fn_monto_periodo) y si la tarjeta estará vencida al corte (RF-08). Se filtra por fecha_corte. T05.';
COMMENT ON COLUMN v_suscripciones_por_vencer.dias_para_corte          IS 'fecha_corte − hoy. Negativo si ya venció.';
COMMENT ON COLUMN v_suscripciones_por_vencer.monto_renovacion         IS 'Monto del próximo periodo: fn_monto_periodo(paquete, plan).';
COMMENT ON COLUMN v_suscripciones_por_vencer.tarjeta_vencida_al_corte IS 'Verdadero si la tarjeta vence antes de la fecha de corte; pr_registrar_renovacion la inactivará (RN-12).';

-- Ingresos por mes, paquete y plan (pagos EXITOSO). Es una vista
-- materializada: guarda el resultado y se actualiza a mano, sin bloquear
-- las lecturas, con
--   REFRESH MATERIALIZED VIEW CONCURRENTLY mv_resumen_mensual;
-- CONCURRENTLY necesita el índice único idx_mv_resumen_mensual. Solo el
-- propietario de la vista puede refrescarla.
DROP MATERIALIZED VIEW IF EXISTS mv_resumen_mensual;
CREATE MATERIALIZED VIEW mv_resumen_mensual AS
SELECT date_trunc('month', p.fecha)::date AS mes,
       s.id_paquete,
       pq.nombre                          AS paquete,
       s.id_plan,
       pl.nombre                          AS plan,
       count(*)                           AS pagos,
       sum(p.monto)                       AS ingresos
  FROM pago p
  JOIN suscripcion s      ON s.id = p.id_suscripcion
  JOIN paquete_hosting pq ON pq.id = s.id_paquete
  JOIN plan_pago pl       ON pl.id = s.id_plan
 WHERE p.estado = 'EXITOSO'
 GROUP BY 1, 2, 3, 4, 5;

CREATE UNIQUE INDEX idx_mv_resumen_mensual ON mv_resumen_mensual (mes, id_paquete, id_plan);

COMMENT ON MATERIALIZED VIEW mv_resumen_mensual IS
    'Ingresos de pagos EXITOSO por mes, paquete y plan. Se actualiza con REFRESH MATERIALIZED VIEW CONCURRENTLY mv_resumen_mensual. T05.';
COMMENT ON COLUMN mv_resumen_mensual.mes      IS 'Primer día del mes del pago.';
COMMENT ON COLUMN mv_resumen_mensual.pagos    IS 'Cantidad de pagos EXITOSO.';
COMMENT ON COLUMN mv_resumen_mensual.ingresos IS 'Suma de pago.monto de esos pagos.';
