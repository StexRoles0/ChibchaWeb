-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas
-- 06_datos_volumen.sql — datos de volumen para medir rendimiento (T04)
-- (ejecutar después de 01 → 02 → 03 → 05; no se carga en el arranque de
--  Docker para que la BD de desarrollo siga pequeña)
--
--   docker compose exec db psql -U chibcha -d chibchaweb -v ON_ERROR_STOP=1 -f /database/06_datos_volumen.sql
--
-- No usa comandos de psql, así que también corre en DBeaver con Alt+X
-- (ver docs/bd/ejecutar-scripts-dbeaver.md).
--
-- Agrega, con generate_series y una semilla fija (los datos salen iguales
-- en cada corrida sobre una BD recién reiniciada):
--   · 2 000 clientes, con sus direcciones y tarjetas cifradas (pgp_sym_encrypt)
--   · unas 5 000 suscripciones con sus sitios
--   · más de 50 000 pagos mensuales, trimestrales, semestrales y anuales
--   · 3 000 tickets, con escalamientos y resoluciones vía movimiento_ticket
--   · comisiones liquidadas con pr_calcular_comisiones y sus cheques
-- Los distribuidores 1 y 2 quedan con más de 100 suscripciones activas
-- (RN-11 PREMIUM); el 3 queda con pocas (BASICO).
-- La clave de las tarjetas es la de desarrollo, CLAVE_PGP = chibcha-demo-2026.
-- =====================================================================

SET client_min_messages = warning;
DO $$ BEGIN PERFORM setseed(0.2026); END $$;  -- misma semilla: mismos datos en cada corrida

BEGIN;

-- ---------------------------------------------------------------------
-- Clientes: usuario, 2 direcciones, medio de pago, tarjeta y cliente
-- ---------------------------------------------------------------------
CREATE TEMP TABLE vol_cliente ON COMMIT DROP AS
SELECT g,
       CASE WHEN r < 0.40 THEN 1 WHEN r < 0.60 THEN 2 WHEN r < 0.61 THEN 3
            WHEN r < 0.71 THEN 4 WHEN r < 0.76 THEN 5 END AS id_distribuidor,
       (ARRAY['Ana','Luis','María','Carlos','Sofía','Andrés','Camila','Jorge','Valentina','Felipe'])[1 + g % 10]
         || ' ' ||
       (ARRAY['Gómez','Rodríguez','Martínez','López','Pérez','Díaz','Torres','Rojas','Vargas','Castro','Moreno','Ortiz'])[1 + (g / 10) % 12]
         || ' ' || g AS nombre,
       (ARRAY['Bogotá','Medellín','Cali','Tunja','Sogamoso','Quito','Lima','Caracas'])[1 + g % 8] AS ciudad,
       (ARRAY['Colombia','Colombia','Colombia','Colombia','Colombia','Ecuador','Perú','Venezuela'])[1 + g % 8] AS pais,
       1 + g % 3 AS id_franquicia
  FROM (SELECT g, random() AS r FROM generate_series(1, 2000) g) x;

ALTER TABLE vol_cliente ADD COLUMN id_usuario INTEGER, ADD COLUMN id_residencia INTEGER,
                        ADD COLUMN id_facturacion INTEGER, ADD COLUMN id_medio INTEGER;

WITH nuevos AS (
    INSERT INTO usuario (tipo, nombre, correo, telefono, fecha_registro, fecha_modificacion)
    SELECT 'CLIENTE', nombre, 'cliente' || g || '@volumen.chibchaweb.co', '+57 300 ' || lpad(g::text, 7, '0'),
           TIMESTAMP '2024-06-01' + (g || ' hours')::interval, TIMESTAMP '2024-06-01' + (g || ' hours')::interval
      FROM vol_cliente ORDER BY g
    RETURNING id, correo)
UPDATE vol_cliente v SET id_usuario = n.id
  FROM nuevos n WHERE n.correo = 'cliente' || v.g || '@volumen.chibchaweb.co';

-- Dos direcciones por cliente, en orden de g: residencia y luego facturación
CREATE TEMP TABLE vol_base ON COMMIT DROP AS SELECT coalesce(max(id), 0) AS ultima FROM direccion;

INSERT INTO direccion (linea, ciudad, codigo_postal, pais)
SELECT 'Calle ' || (g % 180 + 1) || ' # ' || (g % 90 + 1) || '-' || (g % 50 + 1) || ', ' || t,
       ciudad, lpad((110000 + g)::text, 6, '0'), pais
  FROM vol_cliente, unnest(ARRAY['casa', 'oficina']) WITH ORDINALITY AS u(t, orden)
 ORDER BY g, orden;

WITH dirs AS (
    SELECT id, row_number() OVER (ORDER BY id) AS n
      FROM direccion WHERE id > (SELECT ultima FROM vol_base)
)
UPDATE vol_cliente v
   SET id_residencia  = (SELECT id FROM dirs WHERE n = 2 * v.g - 1),
       id_facturacion = (SELECT id FROM dirs WHERE n = 2 * v.g);

WITH m AS (
    INSERT INTO medio_pago (tipo) SELECT 'TARJETA' FROM vol_cliente ORDER BY g RETURNING id
), mn AS (SELECT id, row_number() OVER (ORDER BY id) AS n FROM m)
UPDATE vol_cliente v SET id_medio = mn.id FROM mn WHERE mn.n = v.g;

-- Números de prueba válidos para cada franquicia (VISA 16, MASTERCARD 16, DINERS 14 dígitos)
INSERT INTO tarjeta_credito (id, numero_cifrado, algoritmo_cifrado, ultimos_digitos, vencimiento, id_franquicia)
SELECT id_medio,
       encode(pgp_sym_encrypt(numero, 'chibcha-demo-2026', 'cipher-algo=aes256'), 'base64'),
       'AES-256', right(numero, 4), DATE '2030-12-31', id_franquicia
  FROM (SELECT id_medio, id_franquicia,
               CASE id_franquicia
                   WHEN 1 THEN '4' || lpad(g::text, 15, '0')
                   WHEN 2 THEN '51' || lpad(g::text, 14, '0')
                   ELSE '36' || lpad(g::text, 12, '0')
               END AS numero
          FROM vol_cliente) t;

INSERT INTO cliente (id, id_residencia, id_facturacion, id_medio_pago, id_distribuidor)
SELECT id_usuario, id_residencia, id_facturacion, id_medio, id_distribuidor FROM vol_cliente;

-- ---------------------------------------------------------------------
-- Suscripciones y sitios: de 1 a 4 por cliente (2,5 en promedio)
-- ---------------------------------------------------------------------
CREATE TEMP TABLE vol_suscripcion ON COMMIT DROP AS
SELECT row_number() OVER (ORDER BY v.g, k) AS n, v.id_usuario AS id_titular,
       1 + floor(random() * 3)::int AS id_paquete,
       CASE WHEN r < 0.70 THEN 1 WHEN r < 0.85 THEN 2 WHEN r < 0.95 THEN 3 ELSE 4 END AS id_plan,
       (DATE '2024-07-01' + floor(random() * 720)::int) AS fecha_inicio,
       random() < 0.92 AS activa,
       CASE WHEN random() < 0.6 THEN 'UNIX' ELSE 'WINDOWS' END AS plataforma
  FROM vol_cliente v
  CROSS JOIN LATERAL generate_series(1, 1 + v.g % 4) k
  CROSS JOIN LATERAL (SELECT random() + 0 * k AS r) x;   -- correlacionada: un valor por fila

ALTER TABLE vol_suscripcion ADD COLUMN id_sitio INTEGER, ADD COLUMN id INTEGER, ADD COLUMN meses SMALLINT;
UPDATE vol_suscripcion s SET meses = p.meses FROM plan_pago p WHERE p.id = s.id_plan;

WITH w AS (
    INSERT INTO sitio_web (subdominio, plataforma)
    SELECT 'sitio' || n || '.chibchaweb.co', plataforma FROM vol_suscripcion ORDER BY n
    RETURNING id, subdominio)
UPDATE vol_suscripcion s SET id_sitio = w.id FROM w WHERE w.subdominio = 'sitio' || s.n || '.chibchaweb.co';

-- Corte: el primer vencimiento después del 2026-11-02 (activas) o uno pasado (inactivas)
WITH ins AS (
    INSERT INTO suscripcion (id_titular, id_sitio, id_paquete, id_plan, fecha_inicio, fecha_corte, activa)
    SELECT id_titular, id_sitio, id_paquete, id_plan, fecha_inicio,
           CASE WHEN activa
                THEN (fecha_inicio + make_interval(months => meses *
                      (ceil((DATE '2026-11-02' - fecha_inicio) / (30.44 * meses)))::int))::date
                ELSE fecha_inicio + 30 * meses END,
           activa
      FROM vol_suscripcion ORDER BY n
    RETURNING id, id_sitio)
UPDATE vol_suscripcion s SET id = ins.id FROM ins WHERE ins.id_sitio = s.id_sitio;

-- ---------------------------------------------------------------------
-- Pagos: uno por periodo desde el inicio hasta octubre de 2026 (o hasta
-- la baja). El 3 % sale FALLIDO. Pasan por el trigger RN-12.
-- ---------------------------------------------------------------------
INSERT INTO pago (id_suscripcion, monto, fecha, estado, referencia_franquicia)
SELECT s.id,
       round(pq.tarifa_mensual * s.meses * (1 - pl.descuento), 2),
       f + TIME '09:00' + (floor(random() * 600) || ' minutes')::interval,
       CASE WHEN x.r < 0.03 THEN 'FALLIDO' ELSE 'EXITOSO' END,
       CASE WHEN x.r < 0.03 THEN NULL ELSE 'VOL-' || s.id || '-' || to_char(f, 'YYYYMMDD') END
  FROM vol_suscripcion s
  JOIN paquete_hosting pq ON pq.id = s.id_paquete
  JOIN plan_pago pl       ON pl.id = s.id_plan
  CROSS JOIN LATERAL generate_series(s.fecha_inicio::timestamp,
                                     CASE WHEN s.activa THEN TIMESTAMP '2026-10-31'
                                          ELSE (s.fecha_inicio + 30 * s.meses - 1)::timestamp END,
                                     make_interval(months => s.meses)) f
  CROSS JOIN LATERAL (SELECT random() + 0 * extract(epoch FROM f) AS r) x;   -- un valor por pago

-- ---------------------------------------------------------------------
-- Tickets: 3 000 abiertos en el nivel 1; luego se escalan y resuelven
-- insertando movimientos (triggers RN-13 y RN-14)
-- ---------------------------------------------------------------------
INSERT INTO ticket (id_reportante, id_sitio_afectado, id_nivel_actual, descripcion, fecha_creacion, categoria)
SELECT s.id_titular, s.id_sitio, (SELECT id FROM nivel_servicio WHERE orden = 1),
       'Ticket de volumen ' || g,
       TIMESTAMP '2026-01-01' + (floor(random() * 300 * 24 * 60) || ' minutes')::interval,
       (ARRAY['RENDIMIENTO','CORREO','BASE_DATOS','DOMINIO','OTRA'])[1 + g % 5]
  FROM generate_series(1, 3000) g
  JOIN vol_suscripcion s ON s.n = 1 + (g * 7) % (SELECT count(*) FROM vol_suscripcion);

CREATE TEMP TABLE vol_ticket ON COMMIT DROP AS
SELECT id, fecha_creacion, random() AS r FROM ticket WHERE descripcion LIKE 'Ticket de volumen %';

-- 40 % sube al nivel 2; de esos, la mitad sube al 3
INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, fecha, observacion, estado_resultante)
SELECT id, 8 + (id % 3), (SELECT id FROM nivel_servicio WHERE orden = 2), fecha_creacion + interval '2 hours',
       'Escalado a Gestión', 'ESCALADO'
  FROM vol_ticket WHERE r < 0.40 ORDER BY vol_ticket.id;
INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, fecha, observacion, estado_resultante)
SELECT id, 8 + (id % 3), (SELECT id FROM nivel_servicio WHERE orden = 3), fecha_creacion + interval '1 day',
       'Escalado a Desarrollo', 'ESCALADO'
  FROM vol_ticket WHERE r < 0.20 ORDER BY vol_ticket.id;
-- 45 % queda resuelto en el nivel en que está
INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, fecha, observacion, estado_resultante)
SELECT v.id, 8 + (v.id % 3), t.id_nivel_actual, v.fecha_creacion + interval '2 days', 'Solucionado', 'RESUELTO'
  FROM vol_ticket v JOIN ticket t ON t.id = v.id
 WHERE v.r >= 0.10 AND v.r < 0.55 ORDER BY v.id;

COMMIT;

-- ---------------------------------------------------------------------
-- Comisiones de los meses que no tiene 02_datos.sql (julio de 2024 a
-- julio de 2026, sin abril de 2026) y sus cheques. Octubre de 2026 queda
-- sin liquidar para medir pr_calcular_comisiones.
-- ---------------------------------------------------------------------
DO $$
DECLARE
    v_mes DATE;
BEGIN
    FOR v_mes IN
        SELECT m::date FROM generate_series(DATE '2024-07-01', DATE '2026-07-01', interval '1 month') m
         WHERE m::date NOT IN (DATE '2026-04-01')
    LOOP
        CALL pr_calcular_comisiones(v_mes);
    END LOOP;
END; $$;

INSERT INTO cheque (id_comision, numero, beneficiario, monto, fecha_emision)
SELECT c.id, 'CHQ-VOL-' || lpad(c.id::text, 6, '0'), u.nombre,
       round(sum(p.monto) * c.porcentaje, 2), c.fecha_fin + 5
  FROM comision c
  JOIN usuario u ON u.id = c.id_beneficiario
  JOIN pago p    ON p.id_comision = c.id
 WHERE NOT EXISTS (SELECT 1 FROM cheque ch WHERE ch.id_comision = c.id)
   AND c.fecha_inicio < DATE '2026-06-01'
 GROUP BY c.id, u.nombre;

-- La vista materializada de T05 se llenó con los datos de 02_datos.sql
REFRESH MATERIALIZED VIEW mv_resumen_mensual;

ANALYZE;

SELECT 'usuario' AS tabla, count(*) AS filas FROM usuario
UNION ALL SELECT 'suscripcion', count(*) FROM suscripcion
UNION ALL SELECT 'pago', count(*) FROM pago
UNION ALL SELECT 'ticket', count(*) FROM ticket
UNION ALL SELECT 'movimiento_ticket', count(*) FROM movimiento_ticket
UNION ALL SELECT 'comision', count(*) FROM comision
UNION ALL SELECT 'cheque', count(*) FROM cheque;
