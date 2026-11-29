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

-- Agregados en T04 (ver docs/bd/rendimiento.md y D-42)
-- Pagos aprobados del mes que aún no se comisionan (pr_calcular_comisiones)
CREATE INDEX idx_pago_por_comisionar     ON pago (fecha) WHERE estado = 'EXITOSO' AND NOT comisionado;
-- Pagos de una comisión: base del cheque (trg_validar_cheque, RN-18) y listado RF-09
CREATE INDEX idx_pago_comision           ON pago (id_comision) WHERE id_comision IS NOT NULL;
-- Suscripciones de un titular: sitios del cliente y conteo de RN-11
CREATE INDEX idx_suscripcion_titular     ON suscripcion (id_titular);
-- Historial de un ticket en orden
CREATE INDEX idx_movimiento_ticket       ON movimiento_ticket (id_ticket, fecha);

-- ---------------------------------------------------------------------
-- Diccionario de datos (COMMENT ON). El mismo texto aparece en
-- docs/bd/diccionario-datos.md, que se genera a partir de estos comentarios.
-- ---------------------------------------------------------------------

-- Catálogos
COMMENT ON TABLE  rol IS 'Catálogo de roles de empleado (Administrador, Gestión, Soporte, Facturación, Comercial).';
COMMENT ON COLUMN rol.id IS 'Identificador del rol.';
COMMENT ON COLUMN rol.nombre IS 'Nombre del rol; único.';

COMMENT ON TABLE  rol_operacion IS 'Operaciones que habilita cada rol de empleado (relación 1:N con rol).';
COMMENT ON COLUMN rol_operacion.id_rol IS 'Rol al que pertenece la operación.';
COMMENT ON COLUMN rol_operacion.operacion IS 'Código de la operación, por ejemplo CALCULAR_COMISIONES o ATENDER_TICKETS.';

COMMENT ON TABLE  franquicia IS 'Catálogo de franquicias de tarjeta aceptadas (RN-07).';
COMMENT ON COLUMN franquicia.id IS 'Identificador de la franquicia.';
COMMENT ON COLUMN franquicia.nombre IS 'VISA, MASTERCARD o DINERS (RN-07).';
COMMENT ON COLUMN franquicia.patron_numero IS 'Expresión regular que valida el número de tarjeta de la franquicia.';

COMMENT ON TABLE  paquete_hosting IS 'Catálogo de paquetes de hosting (RN-03).';
COMMENT ON COLUMN paquete_hosting.id IS 'Identificador del paquete.';
COMMENT ON COLUMN paquete_hosting.nombre IS 'Chibcha-Platino, Chibcha-Plata o Chibcha-Oro (RN-03).';
COMMENT ON COLUMN paquete_hosting.tarifa_mensual IS 'Tarifa mensual en USD; mayor que cero.';
COMMENT ON COLUMN paquete_hosting.descripcion IS 'Descripción comercial del paquete.';

COMMENT ON TABLE  plan_pago IS 'Catálogo de planes de pago (RN-06).';
COMMENT ON COLUMN plan_pago.id IS 'Identificador del plan.';
COMMENT ON COLUMN plan_pago.nombre IS 'Mensual, Trimestral, Semestral o Anual.';
COMMENT ON COLUMN plan_pago.meses IS 'Duración del periodo: 1, 3, 6 o 12 meses (RN-06).';
COMMENT ON COLUMN plan_pago.descuento IS 'Descuento del plan como fracción entre 0 y 1 (0.15 = 15 %).';

COMMENT ON TABLE  nivel_servicio IS 'Catálogo de los tres niveles de soporte técnico (RN-10).';
COMMENT ON COLUMN nivel_servicio.id IS 'Identificador del nivel.';
COMMENT ON COLUMN nivel_servicio.nombre IS 'Nombre del nivel: Soporte, Gestión o Desarrollo.';
COMMENT ON COLUMN nivel_servicio.orden IS 'Posición del nivel, de 1 a 3; única (RN-10).';
COMMENT ON COLUMN nivel_servicio.es_ultimo IS 'Verdadero en el último nivel: desde allí no se escala.';

-- Cuentas y perfiles
COMMENT ON TABLE  usuario IS 'Datos comunes de todo usuario. Superclase de cliente, empleado y distribuidor (herencia por tabla de clase).';
COMMENT ON COLUMN usuario.id IS 'Identificador del usuario; lo comparten cliente, empleado o distribuidor.';
COMMENT ON COLUMN usuario.tipo IS 'Discriminador de la herencia: CLIENTE, EMPLEADO o DISTRIBUIDOR.';
COMMENT ON COLUMN usuario.nombre IS 'Nombre completo o razón social.';
COMMENT ON COLUMN usuario.correo IS 'Correo electrónico; único entre todos los usuarios (RN-01).';
COMMENT ON COLUMN usuario.telefono IS 'Teléfono de contacto (opcional).';
COMMENT ON COLUMN usuario.activo IS 'Baja lógica: falso cuando el usuario se da de baja. Nunca se borra la fila.';
COMMENT ON COLUMN usuario.fecha_registro IS 'Fecha y hora de creación del registro.';
COMMENT ON COLUMN usuario.fecha_modificacion IS 'Fecha y hora de la última modificación.';

COMMENT ON TABLE  distribuidor IS 'Subclase de usuario: distribuidor que refiere clientes y recibe comisiones.';
COMMENT ON COLUMN distribuidor.id IS 'Mismo id del usuario (herencia por tabla de clase).';
COMMENT ON COLUMN distribuidor.documento IS 'NIT o documento del distribuidor; único.';
COMMENT ON COLUMN distribuidor.codigo IS 'Código de referido que usan sus clientes al registrarse; obligatorio y único (RN-02).';

COMMENT ON TABLE  empleado IS 'Subclase de usuario: empleado de ChibchaWeb con un rol.';
COMMENT ON COLUMN empleado.id IS 'Mismo id del usuario (herencia por tabla de clase).';
COMMENT ON COLUMN empleado.documento IS 'Documento de identidad del empleado; único.';
COMMENT ON COLUMN empleado.id_rol IS 'Rol del empleado, que define sus operaciones.';

COMMENT ON TABLE  cuenta_acceso IS 'Vínculo 1:1 entre un usuario y su identidad en el proveedor externo de autenticación.';
COMMENT ON COLUMN cuenta_acceso.id IS 'Identificador de la cuenta.';
COMMENT ON COLUMN cuenta_acceso.id_titular IS 'Usuario dueño de la cuenta; único (una cuenta por usuario).';
COMMENT ON COLUMN cuenta_acceso.identificador_externo IS 'Identificador del usuario en el proveedor (sub); único junto con el proveedor.';
COMMENT ON COLUMN cuenta_acceso.proveedor IS 'Proveedor de identidad, por ejemplo google.';
COMMENT ON COLUMN cuenta_acceso.fecha_vinculacion IS 'Fecha y hora en que se vinculó la cuenta.';
COMMENT ON COLUMN cuenta_acceso.ultimo_acceso IS 'Fecha y hora del último inicio de sesión.';

COMMENT ON TABLE  direccion IS 'Dirección postal. Cada cliente tiene una de residencia y otra de facturación.';
COMMENT ON COLUMN direccion.id IS 'Identificador de la dirección.';
COMMENT ON COLUMN direccion.linea IS 'Calle, número y complemento.';
COMMENT ON COLUMN direccion.ciudad IS 'Ciudad.';
COMMENT ON COLUMN direccion.codigo_postal IS 'Código postal.';
COMMENT ON COLUMN direccion.pais IS 'País.';

COMMENT ON TABLE  medio_pago IS 'Medio de pago del cliente. Superclase de tarjeta_credito (herencia por tabla de clase).';
COMMENT ON COLUMN medio_pago.id IS 'Identificador del medio de pago; lo comparte tarjeta_credito.';
COMMENT ON COLUMN medio_pago.tipo IS 'Discriminador de la herencia; hoy solo TARJETA.';

COMMENT ON TABLE  tarjeta_credito IS 'Subclase de medio_pago: tarjeta de crédito con el número cifrado (RNF-02). El código de seguridad no se guarda.';
COMMENT ON COLUMN tarjeta_credito.id IS 'Mismo id del medio de pago (herencia por tabla de clase).';
COMMENT ON COLUMN tarjeta_credito.numero_cifrado IS 'Número cifrado con pgcrypto: base64(pgp_sym_encrypt(numero, clave, ''cipher-algo=aes256'')) (RNF-02).';
COMMENT ON COLUMN tarjeta_credito.algoritmo_cifrado IS 'Algoritmo con que se cifró el número, por ejemplo AES-256.';
COMMENT ON COLUMN tarjeta_credito.ultimos_digitos IS 'Últimos 4 dígitos en claro, para mostrar la tarjeta enmascarada.';
COMMENT ON COLUMN tarjeta_credito.vencimiento IS 'Fecha de vencimiento; no se registran pagos posteriores a ella (RN-12).';
COMMENT ON COLUMN tarjeta_credito.id_franquicia IS 'Franquicia de la tarjeta (RN-07).';

COMMENT ON TABLE  cliente IS 'Subclase de usuario: cliente que contrata hosting.';
COMMENT ON COLUMN cliente.id IS 'Mismo id del usuario (herencia por tabla de clase).';
COMMENT ON COLUMN cliente.id_residencia IS 'Dirección de residencia (composición 1:1); distinta de la de facturación.';
COMMENT ON COLUMN cliente.id_facturacion IS 'Dirección de facturación (composición 1:1); distinta de la de residencia.';
COMMENT ON COLUMN cliente.id_medio_pago IS 'Medio de pago del cliente (composición 1:1).';
COMMENT ON COLUMN cliente.id_distribuidor IS 'Distribuidor que lo refirió (opcional). Es la base de las comisiones (RN-11).';

-- Hospedaje
COMMENT ON TABLE  sitio_web IS 'Sitio web alojado en ChibchaWeb.';
COMMENT ON COLUMN sitio_web.id IS 'Identificador del sitio.';
COMMENT ON COLUMN sitio_web.subdominio IS 'Subdominio completo asignado, <sitio>.chibchaweb.co; único y en minúsculas.';
COMMENT ON COLUMN sitio_web.dominio_propio IS 'Dominio propio del cliente (opcional); único.';
COMMENT ON COLUMN sitio_web.plataforma IS 'Plataforma del servidor: WINDOWS o UNIX (RN-04).';

COMMENT ON TABLE  suscripcion IS 'Contrato de hosting de un cliente para un sitio, con su paquete y su plan (RN-08).';
COMMENT ON COLUMN suscripcion.id IS 'Identificador de la suscripción.';
COMMENT ON COLUMN suscripcion.id_titular IS 'Cliente titular de la suscripción (RN-08).';
COMMENT ON COLUMN suscripcion.id_sitio IS 'Sitio contratado; único: un sitio tiene una sola suscripción (RN-08).';
COMMENT ON COLUMN suscripcion.id_paquete IS 'Paquete de hosting contratado.';
COMMENT ON COLUMN suscripcion.id_plan IS 'Plan de pago contratado.';
COMMENT ON COLUMN suscripcion.fecha_inicio IS 'Fecha de inicio de la suscripción.';
COMMENT ON COLUMN suscripcion.fecha_corte IS 'Próxima fecha de cobro; no puede ser anterior a fecha_inicio.';
COMMENT ON COLUMN suscripcion.activa IS 'Baja lógica: falso si se canceló o no se pudo renovar (RN-05).';

-- Facturación y comisiones
COMMENT ON TABLE  comision IS 'Comisión mensual de un distribuidor; una por distribuidor y mes (RN-09). Categoría y porcentaje los asigna el trigger RN-11.';
COMMENT ON COLUMN comision.id IS 'Identificador de la comisión.';
COMMENT ON COLUMN comision.id_beneficiario IS 'Distribuidor que recibe la comisión.';
COMMENT ON COLUMN comision.fecha_inicio IS 'Primer día del mes liquidado (RN-09).';
COMMENT ON COLUMN comision.fecha_fin IS 'Último día del mes liquidado.';
COMMENT ON COLUMN comision.clientes_referidos IS 'Clientes activos referidos por el distribuidor al liquidar (trigger RN-11).';
COMMENT ON COLUMN comision.nombre_categoria IS 'BASICO o PREMIUM, según las suscripciones activas de sus referidos (trigger RN-11).';
COMMENT ON COLUMN comision.porcentaje IS 'Porcentaje de comisión como fracción: 0.10 BASICO o 0.15 PREMIUM (trigger RN-11).';

COMMENT ON TABLE  pago IS 'Cobro de un periodo de una suscripción, exitoso o fallido. Es la tabla de mayor movimiento.';
COMMENT ON COLUMN pago.id IS 'Identificador del pago.';
COMMENT ON COLUMN pago.id_suscripcion IS 'Suscripción cobrada.';
COMMENT ON COLUMN pago.monto IS 'Monto en USD: round(tarifa_mensual × meses × (1 − descuento), 2); mayor que cero.';
COMMENT ON COLUMN pago.fecha IS 'Fecha y hora del cobro; no puede ser posterior al vencimiento de la tarjeta (RN-12).';
COMMENT ON COLUMN pago.estado IS 'Resultado del cobro: EXITOSO o FALLIDO.';
COMMENT ON COLUMN pago.referencia_franquicia IS 'Autorización de la franquicia; solo en pagos EXITOSO.';
COMMENT ON COLUMN pago.comisionado IS 'Verdadero cuando el pago ya se incluyó en una comisión.';
COMMENT ON COLUMN pago.id_comision IS 'Comisión que incluyó el pago; solo en pagos EXITOSO y comisionados.';

COMMENT ON TABLE  cheque IS 'Cheque con que se paga una comisión (RF-10); uno por comisión.';
COMMENT ON COLUMN cheque.id IS 'Identificador del cheque.';
COMMENT ON COLUMN cheque.id_comision IS 'Comisión pagada; única (un cheque por comisión).';
COMMENT ON COLUMN cheque.numero IS 'Número del cheque; único.';
COMMENT ON COLUMN cheque.beneficiario IS 'Nombre del distribuidor a cuyo nombre se gira.';
COMMENT ON COLUMN cheque.monto IS 'Monto en USD: round(base × porcentaje, 2) de la comisión; mayor que cero.';
COMMENT ON COLUMN cheque.fecha_emision IS 'Fecha de emisión del cheque.';

-- Soporte técnico
COMMENT ON TABLE  ticket IS 'Novedad o problema reportado por un usuario (RF-12). Nivel y estado solo cambian con un movimiento (RN-14).';
COMMENT ON COLUMN ticket.id IS 'Identificador del ticket.';
COMMENT ON COLUMN ticket.id_reportante IS 'Usuario (cliente o empleado) que reportó el ticket.';
COMMENT ON COLUMN ticket.id_sitio_afectado IS 'Sitio afectado (opcional).';
COMMENT ON COLUMN ticket.id_nivel_actual IS 'Nivel de servicio actual; lo actualiza el trigger RN-14 y nunca baja (RN-13).';
COMMENT ON COLUMN ticket.descripcion IS 'Descripción del problema.';
COMMENT ON COLUMN ticket.fecha_creacion IS 'Fecha y hora de creación; ordena la bandeja (RF-13).';
COMMENT ON COLUMN ticket.categoria IS 'RENDIMIENTO, CORREO, BASE_DATOS, DOMINIO u OTRA.';
COMMENT ON COLUMN ticket.estado IS 'ABIERTO, ESCALADO o RESUELTO; lo actualiza el trigger RN-14.';

COMMENT ON TABLE  movimiento_ticket IS 'Historial de atención de un ticket: cada escalamiento o resolución (RF-14, RF-15).';
COMMENT ON COLUMN movimiento_ticket.id IS 'Identificador del movimiento.';
COMMENT ON COLUMN movimiento_ticket.id_ticket IS 'Ticket al que pertenece el movimiento.';
COMMENT ON COLUMN movimiento_ticket.id_responsable IS 'Empleado que registró el movimiento.';
COMMENT ON COLUMN movimiento_ticket.id_nivel_resultante IS 'Nivel en que queda el ticket; no puede ser menor que el actual (RN-13).';
COMMENT ON COLUMN movimiento_ticket.fecha IS 'Fecha y hora del movimiento.';
COMMENT ON COLUMN movimiento_ticket.observacion IS 'Motivo del escalamiento o solución aplicada.';
COMMENT ON COLUMN movimiento_ticket.estado_resultante IS 'Estado en que queda el ticket: ABIERTO, ESCALADO o RESUELTO.';
