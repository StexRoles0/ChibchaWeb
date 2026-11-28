-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas · Entrega 2
-- 01_create.sql — creación de tablas y restricciones (PostgreSQL 16)
--
-- Convenciones:
--   · Nombres en snake_case; cada tabla tiene id SERIAL como llave primaria.
--   · Herencia por tabla de clase: cliente, empleado y distribuidor usan el
--     mismo id de usuario; tarjeta_credito usa el mismo id de medio_pago.
--   · Llaves foráneas id_<rol>, todas con ON DELETE RESTRICT: las bajas son
--     lógicas (usuario.activo, suscripcion.activa), nunca físicas.
--   · Los comentarios -- RN-xx señalan la regla de la Entrega 1 que implementa
--     cada restricción.
-- =====================================================================

-- pgcrypto: pgp_sym_encrypt / pgp_sym_decrypt para el número de tarjeta (RNF-02)
CREATE EXTENSION IF NOT EXISTS pgcrypto;

DROP TABLE IF EXISTS movimiento_ticket, ticket, cheque, pago, comision,
    suscripcion, sitio_web, cliente, tarjeta_credito, medio_pago, direccion,
    cuenta_acceso, empleado, distribuidor, usuario, nivel_servicio, plan_pago,
    paquete_hosting, franquicia, rol_operacion, rol CASCADE;

-- ---------------------------------------------------------------------
-- Catálogos
-- ---------------------------------------------------------------------
CREATE TABLE rol (
    id      SERIAL PRIMARY KEY,
    nombre  VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE rol_operacion (
    id_rol     INTEGER     NOT NULL REFERENCES rol (id) ON DELETE RESTRICT,
    operacion  VARCHAR(60) NOT NULL,
    PRIMARY KEY (id_rol, operacion)
);

CREATE TABLE franquicia (
    id             SERIAL PRIMARY KEY,
    nombre         VARCHAR(20)  NOT NULL UNIQUE
                   CHECK (nombre IN ('VISA', 'MASTERCARD', 'DINERS')),          -- RN-07
    patron_numero  VARCHAR(100) NOT NULL
);

CREATE TABLE paquete_hosting (
    id              SERIAL PRIMARY KEY,
    nombre          VARCHAR(40)   NOT NULL UNIQUE
                    CHECK (nombre IN ('Chibcha-Platino', 'Chibcha-Plata', 'Chibcha-Oro')),  -- RN-03
    tarifa_mensual  NUMERIC(10,2) NOT NULL CHECK (tarifa_mensual > 0),
    descripcion     TEXT
);

CREATE TABLE plan_pago (
    id         SERIAL PRIMARY KEY,
    nombre     VARCHAR(20)  NOT NULL UNIQUE,
    meses      SMALLINT     NOT NULL CHECK (meses IN (1, 3, 6, 12)),          -- RN-06
    descuento  NUMERIC(4,2) NOT NULL CHECK (descuento BETWEEN 0 AND 1)
);

CREATE TABLE nivel_servicio (
    id         SERIAL PRIMARY KEY,
    nombre     VARCHAR(40) NOT NULL UNIQUE,
    orden      SMALLINT    NOT NULL UNIQUE CHECK (orden BETWEEN 1 AND 3),     -- RN-10
    es_ultimo  BOOLEAN     NOT NULL DEFAULT FALSE
);

-- ---------------------------------------------------------------------
-- Cuentas y perfiles
-- ---------------------------------------------------------------------
CREATE TABLE usuario (
    id                  SERIAL PRIMARY KEY,
    tipo                VARCHAR(15)  NOT NULL CHECK (tipo IN ('CLIENTE', 'EMPLEADO', 'DISTRIBUIDOR')),
    nombre              VARCHAR(120) NOT NULL,
    correo              VARCHAR(120) NOT NULL UNIQUE,                         -- RN-01
    telefono            VARCHAR(20),
    activo              BOOLEAN      NOT NULL DEFAULT TRUE,
    fecha_registro      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE distribuidor (
    id         INTEGER     PRIMARY KEY REFERENCES usuario (id) ON DELETE RESTRICT,
    documento  VARCHAR(20) NOT NULL UNIQUE,
    codigo     VARCHAR(20) NOT NULL UNIQUE                                    -- RN-02
);

CREATE TABLE empleado (
    id         INTEGER     PRIMARY KEY REFERENCES usuario (id) ON DELETE RESTRICT,
    documento  VARCHAR(20) NOT NULL UNIQUE,
    id_rol     INTEGER     NOT NULL REFERENCES rol (id) ON DELETE RESTRICT
);

CREATE TABLE cuenta_acceso (
    id                     SERIAL PRIMARY KEY,
    id_titular             INTEGER      NOT NULL UNIQUE REFERENCES usuario (id) ON DELETE RESTRICT,
    identificador_externo  VARCHAR(255) NOT NULL,
    proveedor              VARCHAR(50)  NOT NULL,
    fecha_vinculacion      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ultimo_acceso          TIMESTAMP,
    UNIQUE (proveedor, identificador_externo)
);

CREATE TABLE direccion (
    id             SERIAL PRIMARY KEY,
    linea          VARCHAR(150) NOT NULL,
    ciudad         VARCHAR(80)  NOT NULL,
    codigo_postal  VARCHAR(10)  NOT NULL,
    pais           VARCHAR(60)  NOT NULL
);

CREATE TABLE medio_pago (
    id    SERIAL PRIMARY KEY,
    tipo  VARCHAR(15) NOT NULL CHECK (tipo IN ('TARJETA'))
);

-- El código de seguridad no tiene columna: solo se usa para validar el cobro.
CREATE TABLE tarjeta_credito (
    id                 INTEGER     PRIMARY KEY REFERENCES medio_pago (id) ON DELETE RESTRICT,
    numero_cifrado     TEXT        NOT NULL,
    algoritmo_cifrado  VARCHAR(20) NOT NULL,
    ultimos_digitos    CHAR(4)     NOT NULL CHECK (ultimos_digitos ~ '^[0-9]{4}$'),
    vencimiento        DATE        NOT NULL,
    id_franquicia      INTEGER     NOT NULL REFERENCES franquicia (id) ON DELETE RESTRICT
);

CREATE TABLE cliente (
    id               INTEGER PRIMARY KEY REFERENCES usuario (id) ON DELETE RESTRICT,
    id_residencia    INTEGER NOT NULL UNIQUE REFERENCES direccion (id) ON DELETE RESTRICT,
    id_facturacion   INTEGER NOT NULL UNIQUE REFERENCES direccion (id) ON DELETE RESTRICT,
    id_medio_pago    INTEGER NOT NULL UNIQUE REFERENCES medio_pago (id) ON DELETE RESTRICT,
    id_distribuidor  INTEGER REFERENCES distribuidor (id) ON DELETE RESTRICT,
    CHECK (id_residencia <> id_facturacion)
);

-- ---------------------------------------------------------------------
-- Hospedaje
-- ---------------------------------------------------------------------
CREATE TABLE sitio_web (
    id              SERIAL PRIMARY KEY,
    subdominio      VARCHAR(120) NOT NULL UNIQUE,
    dominio_propio  VARCHAR(255) UNIQUE,
    plataforma      VARCHAR(10)  NOT NULL CHECK (plataforma IN ('WINDOWS', 'UNIX'))  -- RN-04
);

CREATE TABLE suscripcion (
    id            SERIAL PRIMARY KEY,
    id_titular    INTEGER NOT NULL REFERENCES cliente (id) ON DELETE RESTRICT,        -- RN-08
    id_sitio      INTEGER NOT NULL UNIQUE REFERENCES sitio_web (id) ON DELETE RESTRICT, -- RN-08
    id_paquete    INTEGER NOT NULL REFERENCES paquete_hosting (id) ON DELETE RESTRICT,
    id_plan       INTEGER NOT NULL REFERENCES plan_pago (id) ON DELETE RESTRICT,
    fecha_inicio  DATE    NOT NULL,
    fecha_corte   DATE    NOT NULL,
    activa        BOOLEAN NOT NULL DEFAULT TRUE,                                      -- RN-05
    CHECK (fecha_corte >= fecha_inicio)
);

-- ---------------------------------------------------------------------
-- Facturación y comisiones
-- ---------------------------------------------------------------------
CREATE TABLE comision (
    id                  SERIAL PRIMARY KEY,
    id_beneficiario     INTEGER      NOT NULL REFERENCES distribuidor (id) ON DELETE RESTRICT,
    fecha_inicio        DATE         NOT NULL CHECK (EXTRACT(DAY FROM fecha_inicio) = 1),  -- RN-09
    fecha_fin           DATE         NOT NULL,
    clientes_referidos  INTEGER      NOT NULL CHECK (clientes_referidos >= 0),
    nombre_categoria    VARCHAR(20)  NOT NULL CHECK (nombre_categoria IN ('BASICO', 'PREMIUM')),
    porcentaje          NUMERIC(4,2) NOT NULL CHECK (porcentaje BETWEEN 0 AND 1),
    CHECK (fecha_fin >= fecha_inicio),
    UNIQUE (id_beneficiario, fecha_inicio)                                              -- RN-09
);

CREATE TABLE pago (
    id                     SERIAL PRIMARY KEY,
    id_suscripcion         INTEGER       NOT NULL REFERENCES suscripcion (id) ON DELETE RESTRICT,
    monto                  NUMERIC(10,2) NOT NULL CHECK (monto > 0),
    fecha                  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estado                 VARCHAR(10)   NOT NULL CHECK (estado IN ('EXITOSO', 'FALLIDO')),
    referencia_franquicia  VARCHAR(100),
    comisionado            BOOLEAN       NOT NULL DEFAULT FALSE,
    id_comision            INTEGER       REFERENCES comision (id) ON DELETE RESTRICT,
    CHECK (id_comision IS NULL OR (estado = 'EXITOSO' AND comisionado)),
    CHECK (estado = 'EXITOSO' OR referencia_franquicia IS NULL)
);

CREATE TABLE cheque (
    id             SERIAL PRIMARY KEY,
    id_comision    INTEGER       NOT NULL UNIQUE REFERENCES comision (id) ON DELETE RESTRICT,
    numero         VARCHAR(30)   NOT NULL UNIQUE,
    beneficiario   VARCHAR(120)  NOT NULL,
    monto          NUMERIC(12,2) NOT NULL CHECK (monto > 0),
    fecha_emision  DATE          NOT NULL
);

-- ---------------------------------------------------------------------
-- Soporte técnico
-- ---------------------------------------------------------------------
CREATE TABLE ticket (
    id                 SERIAL PRIMARY KEY,
    id_reportante      INTEGER     NOT NULL REFERENCES usuario (id) ON DELETE RESTRICT,
    id_sitio_afectado  INTEGER     REFERENCES sitio_web (id) ON DELETE RESTRICT,
    id_nivel_actual    INTEGER     NOT NULL REFERENCES nivel_servicio (id) ON DELETE RESTRICT,  -- RN-10
    descripcion        TEXT        NOT NULL,
    fecha_creacion     TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    categoria          VARCHAR(15) NOT NULL CHECK (categoria IN ('RENDIMIENTO', 'CORREO', 'BASE_DATOS', 'DOMINIO', 'OTRA')),
    estado             VARCHAR(10) NOT NULL DEFAULT 'ABIERTO'
                       CHECK (estado IN ('ABIERTO', 'ESCALADO', 'RESUELTO'))
);

CREATE TABLE movimiento_ticket (
    id                   SERIAL PRIMARY KEY,
    id_ticket            INTEGER     NOT NULL REFERENCES ticket (id) ON DELETE RESTRICT,
    id_responsable       INTEGER     NOT NULL REFERENCES empleado (id) ON DELETE RESTRICT,
    id_nivel_resultante  INTEGER     NOT NULL REFERENCES nivel_servicio (id) ON DELETE RESTRICT,  -- RN-10
    fecha                TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    observacion          TEXT,
    estado_resultante    VARCHAR(10) NOT NULL CHECK (estado_resultante IN ('ABIERTO', 'ESCALADO', 'RESUELTO'))
);

-- ---------------------------------------------------------------------
-- Índices para las consultas frecuentes
-- ---------------------------------------------------------------------
CREATE INDEX idx_suscripcion_corte       ON suscripcion (fecha_corte) WHERE activa;
CREATE INDEX idx_pago_suscripcion_estado ON pago (id_suscripcion, estado);
CREATE INDEX idx_ticket_estado           ON ticket (estado);
CREATE INDEX idx_ticket_fecha            ON ticket (fecha_creacion);
CREATE INDEX idx_cliente_distribuidor    ON cliente (id_distribuidor);
CREATE INDEX idx_usuario_nombre          ON usuario (lower(nombre));
