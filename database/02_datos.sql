-- =====================================================================
-- ChibchaWeb DB · Bases de Datos Avanzadas · Entrega 2
-- 02_datos.sql — datos de prueba (ejecutar después de 01_create.sql)
--
-- Fecha de referencia de los datos: 2 de noviembre de 2026. Valores en USD.
-- Las tablas de catálogo franquicia, paquete_hosting y nivel_servicio tienen
-- 3 filas y plan_pago 4, porque RN-07, RN-03, RN-10 y RN-06 fijan sus valores.
-- Los números de tarjeta están cifrados con AES-256 (pgp_sym_encrypt).
-- =====================================================================

-- ---------------------------------------------------------------------
-- Catálogos
-- ---------------------------------------------------------------------
INSERT INTO rol (nombre) VALUES
    ('Administrador'), ('Gestión'), ('Soporte'), ('Facturación'), ('Comercial');

-- Empleado administrativo = Administrador (registro de personal) y Gestión (comisiones).
-- CONSULTAR_REGISTROS habilita la búsqueda de clientes y distribuidores (RF-06).
INSERT INTO rol_operacion (id_rol, operacion) VALUES
    (1, 'GESTIONAR_EMPLEADOS'),
    (1, 'GESTIONAR_DISTRIBUIDORES'),
    (1, 'CONSULTAR_REGISTROS'),
    (2, 'CALCULAR_COMISIONES'),
    (2, 'REGISTRAR_CHEQUES'),
    (2, 'CONSULTAR_REGISTROS'),
    (3, 'ATENDER_TICKETS'),
    (3, 'ESCALAR_TICKETS'),
    (4, 'CONSULTAR_PAGOS'),
    (5, 'CONSULTAR_CLIENTES'),
    (5, 'CONSULTAR_REGISTROS');

INSERT INTO franquicia (nombre, patron_numero) VALUES
    ('VISA',       '^4[0-9]{12}([0-9]{3})?$'),
    ('MASTERCARD', '^(5[1-5][0-9]{14}|2[2-7][0-9]{14})$'),
    ('DINERS',     '^3(0[0-5]|[68][0-9])[0-9]{11}$');

INSERT INTO paquete_hosting (nombre, tarifa_mensual, descripcion) VALUES
    ('Chibcha-Plata',    5.00, '10 GB de almacenamiento, 5 cuentas de correo y 1 base de datos'),
    ('Chibcha-Oro',     10.00, '50 GB de almacenamiento, 25 cuentas de correo y 5 bases de datos'),
    ('Chibcha-Platino', 20.00, 'Almacenamiento ilimitado, correo ilimitado, SSL dedicado y copias diarias');

INSERT INTO plan_pago (nombre, meses, descuento) VALUES
    ('Mensual',     1, 0.00),
    ('Trimestral',  3, 0.05),
    ('Semestral',   6, 0.10),
    ('Anual',      12, 0.15);

INSERT INTO nivel_servicio (nombre, orden, es_ultimo) VALUES
    ('Soporte',    1, FALSE),
    ('Gestión',    2, FALSE),
    ('Desarrollo', 3, TRUE);

-- ---------------------------------------------------------------------
-- Usuarios: distribuidores (1-5), empleados (6-11), clientes (12-19)
-- ---------------------------------------------------------------------
INSERT INTO usuario (tipo, nombre, correo, telefono, fecha_registro, fecha_modificacion) VALUES
    ('DISTRIBUIDOR', 'Hostlatam S.A.S.',            'contacto@hostlatam.co',         '+57 601 745 2210', '2025-11-04 09:00', '2025-11-04 09:00'),
    ('DISTRIBUIDOR', 'Andina Digital Ltda.',        'alianzas@andinadigital.com.co', '+57 608 742 1188', '2025-12-10 10:30', '2025-12-10 10:30'),
    ('DISTRIBUIDOR', 'Redes del Caribe S.A.S.',     'comercial@redescaribe.co',      '+57 605 368 0071', '2026-01-15 14:00', '2026-01-15 14:00'),
    ('DISTRIBUIDOR', 'Quito Web Partners',          'ventas@quitowebpartners.ec',    '+593 2 394 1020',  '2026-02-02 11:15', '2026-02-02 11:15'),
    ('DISTRIBUIDOR', 'Lima Hosting Group S.A.C.',   'socios@limahosting.pe',         '+51 1 640 3377',   '2026-03-20 16:45', '2026-03-20 16:45'),
    ('EMPLEADO',     'Marcela Rincón Vargas',       'mrincon@chibchaweb.co',         '+57 310 455 2190', '2025-10-01 08:00', '2025-10-01 08:00'),
    ('EMPLEADO',     'Julián Forero Pérez',         'jforero@chibchaweb.co',         '+57 312 870 4421', '2025-10-01 08:00', '2025-10-01 08:00'),
    ('EMPLEADO',     'Paola Cárdenas Niño',         'pcardenas@chibchaweb.co',       '+57 315 233 9087', '2025-10-15 08:00', '2025-10-15 08:00'),
    ('EMPLEADO',     'Andrés Galvis Rojas',         'agalvis@chibchaweb.co',         '+57 318 662 1045', '2026-01-12 08:00', '2026-01-12 08:00'),
    ('EMPLEADO',     'Natalia Pinzón Castro',       'npinzon@chibchaweb.co',         '+57 316 909 7712', '2026-02-02 08:00', '2026-02-02 08:00'),
    ('EMPLEADO',     'Camilo Sáenz Molina',         'csaenz@chibchaweb.co',          '+57 311 540 3398', '2026-03-01 08:00', '2026-03-01 08:00'),
    ('CLIENTE',      'Laura Méndez Ruiz',           'laura.mendez@gmail.com',        '+57 300 612 4589', '2026-03-10 19:20', '2026-03-10 19:20'),
    ('CLIENTE',      'Panadería La Espiga S.A.S.',  'gerencia@panaderialaespiga.com.co', '+57 608 740 2231', '2026-02-15 10:05', '2026-08-03 09:40'),
    ('CLIENTE',      'Diego Alarcón Suárez',        'diego.alarcon@outlook.com',     '+57 321 778 9012', '2026-06-05 21:10', '2026-06-05 21:10'),
    ('CLIENTE',      'Ferretería El Tornillo',      'compras@ferreteriaeltornillo.co', '+57 608 763 5540', '2026-02-20 08:30', '2026-06-25 15:00'),
    ('CLIENTE',      'Valentina Ortiz Gómez',       'vale.ortiz@gmail.com',          '+57 304 221 7765', '2026-07-12 13:45', '2026-07-12 13:45'),
    ('CLIENTE',      'Consultores Andinos S.A.',    'ti@consultoresandinos.ec',      '+593 2 256 8890',  '2026-04-08 09:00', '2026-04-08 09:00'),
    ('CLIENTE',      'Kofi Mensah',                 'kofi@mensahdesign.com.gh',      '+233 24 418 3306', '2026-09-01 07:30', '2026-09-01 07:30'),
    ('CLIENTE',      'Sofía Paredes Quispe',        'sofia.paredes@yahoo.com',       '+51 987 554 120',  '2026-05-18 18:00', '2026-05-18 18:00');

INSERT INTO distribuidor (id, documento, codigo) VALUES
    (1, '901456782-3', 'DIS-HLT01'),
    (2, '900874310-1', 'DIS-AND02'),
    (3, '901223587-6', 'DIS-CAR03'),
    (4, '1792456789001', 'DIS-QWP04'),
    (5, '20601234561', 'DIS-LHG05');

INSERT INTO empleado (id, documento, id_rol) VALUES
    (6,  '52874310', 1),
    (7,  '80456721', 2),
    (8,  '1049632187', 3),
    (9,  '1057588420', 3),
    (10, '1020774512', 3),
    (11, '79844102', 4);

-- El identificador externo de las cuentas de ejemplo es el que usa el proveedor simulado de desarrollo
-- (SIMULAR_EXTERNOS=true, código dev:<correo>), para poder iniciar sesión con estos usuarios.
INSERT INTO cuenta_acceso (id_titular, identificador_externo, proveedor, fecha_vinculacion, ultimo_acceso) VALUES
    (6, 'dev|mrincon@chibchaweb.co', 'Google',    '2025-10-01 08:05', '2026-11-02 07:58'),
    (7, 'dev|jforero@chibchaweb.co', 'Google',    '2025-10-01 08:10', '2026-11-01 17:22'),
    (8, 'dev|pcardenas@chibchaweb.co', 'Microsoft', '2025-10-15 08:02', '2026-11-02 07:45'),
    (9, 'dev|agalvis@chibchaweb.co', 'Microsoft', '2026-01-12 08:03', '2026-11-01 16:10'),
    (10, 'dev|npinzon@chibchaweb.co', 'Google',    '2026-02-02 08:01', '2026-10-31 18:40'),
    (12, 'dev|laura.mendez@gmail.com', 'Google',    '2026-03-10 19:21', '2026-10-20 20:15'),
    (13, 'dev|gerencia@panaderialaespiga.com.co', 'Microsoft', '2026-02-15 10:06', '2026-10-22 08:30'),
    (14, 'dev|diego.alarcon@outlook.com', 'Google',    '2026-06-05 21:11', '2026-11-01 22:05'),
    (15, 'dev|compras@ferreteriaeltornillo.co', 'Microsoft', '2026-02-20 08:31', '2026-10-25 09:12'),
    (16, 'dev|vale.ortiz@gmail.com', 'Google',    '2026-07-12 13:46', '2026-10-12 11:00'),
    (17, 'dev|ti@consultoresandinos.ec', 'Microsoft', '2026-04-08 09:01', '2026-10-27 10:44'),
    (18, 'dev|kofi@mensahdesign.com.gh', 'Google',    '2026-09-01 07:31', '2026-10-28 06:55'),
    (19, 'dev|sofia.paredes@yahoo.com', 'Google',    '2026-05-18 18:01', '2026-11-01 12:30');

-- Dos direcciones por cliente: residencia (impar) y facturación (par)
INSERT INTO direccion (linea, ciudad, codigo_postal, pais) VALUES
    ('Calle 63 # 9-42 Apto 501',        'Bogotá',    '110231', 'Colombia'),
    ('Carrera 7 # 71-21 Of. 1204',      'Bogotá',    '110221', 'Colombia'),
    ('Calle 19 # 10-35',                'Tunja',     '150001', 'Colombia'),
    ('Carrera 11 # 20-48 Local 2',      'Tunja',     '150001', 'Colombia'),
    ('Carrera 12 # 15-60',              'Sogamoso',  '152210', 'Colombia'),
    ('Calle 11 # 9-27 Of. 302',         'Sogamoso',  '152210', 'Colombia'),
    ('Avenida Las Américas # 18-90',    'Duitama',   '150461', 'Colombia'),
    ('Calle 16 # 14-12',                'Duitama',   '150461', 'Colombia'),
    ('Calle 10 Sur # 43A-30 Apto 702',  'Medellín',  '050022', 'Colombia'),
    ('Carrera 43A # 1-50 Of. 815',      'Medellín',  '050021', 'Colombia'),
    ('Av. República de El Salvador N34-127', 'Quito', '170505', 'Ecuador'),
    ('Av. Amazonas N24-03 y Wilson',    'Quito',     '170524', 'Ecuador'),
    ('14 Oxford Street, Osu',           'Accra',     'GA-019',  'Ghana'),
    ('7 Independence Avenue, Ridge',    'Accra',     'GA-011',  'Ghana'),
    ('Av. José Larco 1150, Miraflores', 'Lima',      '15074',   'Perú'),
    ('Calle Las Begonias 441, San Isidro', 'Lima',   '15046',   'Perú');

INSERT INTO medio_pago (tipo) VALUES
    ('TARJETA'), ('TARJETA'), ('TARJETA'), ('TARJETA'),
    ('TARJETA'), ('TARJETA'), ('TARJETA'), ('TARJETA');

INSERT INTO tarjeta_credito (id, numero_cifrado, algoritmo_cifrado, ultimos_digitos, vencimiento, id_franquicia) VALUES
    (1, 'ww0ECQMCrlhYlv1OWutp0kEBXU4jQQ1VmUFE/0yxTbBjeUrBDuKRplze0YFXpbrzOLuBxZhiD2sXK+vKtLonFyiXUNm+DInh5ePeeQ6PddkSXQ==', 'AES-256', '1111', '2028-07-31', 1),
    (2, 'ww0ECQMCVL4vIm5RUvF80kEBIr4Bd1/kM1Phkmc6p1fKo7erpZTgVRFJtC/sOkmVL/KDmIVuzK0+uZ1wW08MYMTyzek6girs0gLre1yAPIQ0Hg==', 'AES-256', '4444', '2027-12-31', 2),
    (3, 'ww0ECQMCbDr7G7OIvgBh0j8BnQSEa45AWmTcuRJamM8Y2doLnFKxH+bwi+GoMkPSzwWDdCj7wgP8JW/dYFx5Z7j/Z+nRr0TjnrR70BqOgys=', 'AES-256', '5904', '2026-10-31', 3),
    (4, 'ww0ECQMCPLevK30r8/9t0kEBPa5hFjIRPYhoQDlDDQCF4bUpeesVDxthOb7l6/cqGAzfOm1iVc8V+eAyU75vgPxFD5baDtda0EHwkCDhGfGWvw==', 'AES-256', '1881', '2029-03-31', 1),
    (5, 'ww0ECQMC+s91EL2Jcohm0kEBjrhTB5iqk3e/A1G9TUFaYC46cbxi8IyynkToxsEB7itd1nzCGctxH42jIDchO2GyMpqwgGm2vLivsLQFMhBdxA==', 'AES-256', '5100', '2028-01-31', 2),
    (6, 'ww0ECQMCeANKRxwV2Mh60kEBHOAmq3P/mhG+YfcSsLyO5Ahb0t/EwEDxz88cBBV2cmUmA7vxEh/vK+Ssf8iVcJvH84djJHwh46B0lBQpuMsyMQ==', 'AES-256', '1486', '2027-09-30', 1),
    (7, 'ww0ECQMCtSlHpdL3pml60kEBgSu25XYvm+1k8T3YiAiE2CpIdCZIsuiLbtRmwDwmUk/nnHYCDEhkRIRRIcbrPNI3n3iMfnB1PG9R5+GV/fWXNg==', 'AES-256', '3222', '2030-05-31', 2),
    (8, 'ww0ECQMC9GMsu0BFZ41o0j8Bq07i1NKsEJaGsxc6UsEQAG32mdV0sgylG/ugNaNaNdu3Nfal3t3cZypOMg7yn1TwU0WRYCSvJTqFtJP4Ik4=', 'AES-256', '3237', '2027-06-30', 3);

INSERT INTO cliente (id, id_residencia, id_facturacion, id_medio_pago, id_distribuidor) VALUES
    (12, 1,  2,  1, 1),
    (13, 3,  4,  2, 1),
    (14, 5,  6,  3, NULL),
    (15, 7,  8,  4, 2),
    (16, 9,  10, 5, 2),
    (17, 11, 12, 6, 4),
    (18, 13, 14, 7, NULL),
    (19, 15, 16, 8, 5);

-- ---------------------------------------------------------------------
-- Hospedaje
-- ---------------------------------------------------------------------
INSERT INTO sitio_web (subdominio, dominio_propio, plataforma) VALUES
    ('lauramendez.chibchaweb.co',        'lauramendez.com',            'UNIX'),
    ('laespiga.chibchaweb.co',           'panaderialaespiga.com.co',   'WINDOWS'),
    ('dalarcon.chibchaweb.co',           NULL,                         'UNIX'),
    ('eltornillo.chibchaweb.co',         'ferreteriaeltornillo.co',    'WINDOWS'),
    ('valeortiz.chibchaweb.co',          NULL,                         'UNIX'),
    ('consultoresandinos.chibchaweb.co', 'consultoresandinos.ec',      'WINDOWS'),
    ('mensahdesign.chibchaweb.co',       'mensahdesign.com.gh',        'UNIX'),
    ('sofiaparedes.chibchaweb.co',       NULL,                         'UNIX'),
    ('laespiga-pedidos.chibchaweb.co',   NULL,                         'UNIX'),
    ('eltornillo-tienda.chibchaweb.co',  NULL,                         'WINDOWS');

-- Paquetes: 1 Plata, 2 Oro, 3 Platino · Planes: 1 Mensual, 2 Trimestral, 3 Semestral, 4 Anual
INSERT INTO suscripcion (id_titular, id_sitio, id_paquete, id_plan, fecha_inicio, fecha_corte, activa) VALUES
    (12, 1,  2, 1, '2026-03-10', '2026-11-10', TRUE),
    (13, 2,  3, 1, '2026-02-15', '2026-11-15', TRUE),
    (14, 3,  1, 1, '2026-06-05', '2026-11-05', TRUE),
    (15, 4,  2, 2, '2026-02-20', '2026-11-20', TRUE),
    (16, 5,  1, 1, '2026-07-12', '2026-11-12', TRUE),
    (17, 6,  3, 3, '2026-04-08', '2027-04-08', TRUE),
    (18, 7,  2, 4, '2026-09-01', '2027-09-01', TRUE),
    (19, 8,  1, 1, '2026-05-18', '2026-11-18', TRUE),
    (13, 9,  1, 1, '2026-08-03', '2026-11-03', TRUE),
    (15, 10, 2, 1, '2026-06-25', '2026-10-25', FALSE);

-- ---------------------------------------------------------------------
-- Comisiones ya liquidadas (abril, agosto y septiembre de 2026)
-- ---------------------------------------------------------------------
INSERT INTO comision (id_beneficiario, fecha_inicio, fecha_fin, clientes_referidos, nombre_categoria, porcentaje) VALUES
    (4, '2026-04-01', '2026-04-30', 1, 'BASICO', 0.10),
    (1, '2026-08-01', '2026-08-31', 2, 'BASICO', 0.10),
    (2, '2026-08-01', '2026-08-31', 2, 'BASICO', 0.10),
    (5, '2026-08-01', '2026-08-31', 1, 'BASICO', 0.10),
    (1, '2026-09-01', '2026-09-30', 2, 'BASICO', 0.10),
    (2, '2026-09-01', '2026-09-30', 2, 'BASICO', 0.10),
    (5, '2026-09-01', '2026-09-30', 1, 'BASICO', 0.10);

-- ---------------------------------------------------------------------
-- Pagos (tabla de mayor movimiento): 26 cargos entre abril y octubre
-- Monto = tarifa mensual × meses del plan × (1 − descuento)
-- ---------------------------------------------------------------------
INSERT INTO pago (id_suscripcion, monto, fecha, estado, referencia_franquicia, comisionado, id_comision) VALUES
    -- abril
    (6, 108.00, '2026-04-08 09:02', 'EXITOSO', 'VISA-AUT-640118', TRUE, 1),
    -- agosto
    (9,   5.00, '2026-08-03 00:15', 'EXITOSO', 'MC-AUT-208311',   TRUE, 2),
    (3,   5.00, '2026-08-05 00:15', 'EXITOSO', 'DIN-AUT-550972',  FALSE, NULL),
    (1,  10.00, '2026-08-10 00:15', 'EXITOSO', 'VISA-AUT-771045', TRUE, 2),
    (5,   5.00, '2026-08-12 00:15', 'EXITOSO', 'MC-AUT-318820',   TRUE, 3),
    (2,  20.00, '2026-08-15 00:15', 'EXITOSO', 'MC-AUT-208877',   TRUE, 2),
    (8,   5.00, '2026-08-18 00:15', 'EXITOSO', 'DIN-AUT-551430',  TRUE, 4),
    (4,  28.50, '2026-08-20 00:15', 'EXITOSO', 'VISA-AUT-772210', TRUE, 3),
    (10, 10.00, '2026-08-25 00:15', 'EXITOSO', 'VISA-AUT-772894', TRUE, 3),
    -- septiembre
    (7, 102.00, '2026-09-01 07:35', 'EXITOSO', 'MC-AUT-319905',   FALSE, NULL),
    (9,   5.00, '2026-09-03 00:15', 'EXITOSO', 'MC-AUT-209456',   TRUE, 5),
    (3,   5.00, '2026-09-05 00:15', 'EXITOSO', 'DIN-AUT-552018',  FALSE, NULL),
    (1,  10.00, '2026-09-10 00:15', 'EXITOSO', 'VISA-AUT-773361', TRUE, 5),
    (5,   5.00, '2026-09-12 00:15', 'EXITOSO', 'MC-AUT-320447',   TRUE, 6),
    (2,  20.00, '2026-09-15 00:15', 'EXITOSO', 'MC-AUT-209981',   TRUE, 5),
    (8,   5.00, '2026-09-18 00:15', 'FALLIDO', NULL,              FALSE, NULL),
    (8,   5.00, '2026-09-19 10:42', 'EXITOSO', 'DIN-AUT-552690',  TRUE, 7),
    (10, 10.00, '2026-09-25 00:15', 'EXITOSO', 'VISA-AUT-774102', TRUE, 6),
    -- octubre (aún sin comisión)
    (9,   5.00, '2026-10-03 00:15', 'EXITOSO', 'MC-AUT-210533',   FALSE, NULL),
    (3,   5.00, '2026-10-05 00:15', 'EXITOSO', 'DIN-AUT-553214',  FALSE, NULL),
    (6, 108.00, '2026-10-08 00:15', 'EXITOSO', 'VISA-AUT-775018', FALSE, NULL),
    (1,  10.00, '2026-10-10 00:15', 'EXITOSO', 'VISA-AUT-775390', FALSE, NULL),
    (5,   5.00, '2026-10-12 00:15', 'EXITOSO', 'MC-AUT-321102',   FALSE, NULL),
    (2,  20.00, '2026-10-15 00:15', 'EXITOSO', 'MC-AUT-210874',   FALSE, NULL),
    (8,   5.00, '2026-10-18 00:15', 'EXITOSO', 'DIN-AUT-553771',  FALSE, NULL),
    (10, 10.00, '2026-10-25 00:15', 'FALLIDO', NULL,              FALSE, NULL);

INSERT INTO cheque (id_comision, numero, beneficiario, monto, fecha_emision) VALUES
    (1, 'CHQ-2026-0041', 'Quito Web Partners',   10.80, '2026-05-06'),
    (2, 'CHQ-2026-0107', 'Hostlatam S.A.S.',      3.50, '2026-09-04'),
    (3, 'CHQ-2026-0108', 'Andina Digital Ltda.',  4.35, '2026-09-04'),
    (4, 'CHQ-2026-0109', 'Lima Hosting Group S.A.C.', 0.50, '2026-09-04'),
    (5, 'CHQ-2026-0132', 'Hostlatam S.A.S.',      3.50, '2026-10-05'),
    (6, 'CHQ-2026-0133', 'Andina Digital Ltda.',  1.50, '2026-10-05');

-- ---------------------------------------------------------------------
-- Soporte técnico (niveles: 1 Soporte, 2 Gestión, 3 Desarrollo)
-- El estado de cada ticket ya refleja sus movimientos.
-- ---------------------------------------------------------------------
INSERT INTO ticket (id_reportante, id_sitio_afectado, id_nivel_actual, descripcion, fecha_creacion, categoria, estado) VALUES
    (12, 1, 2, 'La página principal tarda más de 8 segundos en cargar desde el 18 de octubre.', '2026-10-20 08:14', 'RENDIMIENTO', 'ESCALADO'),
    (13, 2, 1, 'No llegan a ventas@panaderialaespiga.com.co los correos del formulario de pedidos.', '2026-10-22 07:50', 'CORREO', 'ABIERTO'),
    (15, 4, 3, 'Error de conexión a la base de datos MySQL después de la actualización del catálogo.', '2026-10-25 10:31', 'BASE_DATOS', 'ESCALADO'),
    (17, 6, 1, 'El dominio consultoresandinos.ec no resuelve desde redes de Ecuador.', '2026-10-27 09:05', 'DOMINIO', 'ABIERTO'),
    (18, 7, 1, 'Solicito aumentar el límite de subida de archivos a 64 MB para el portafolio.', '2026-10-28 06:58', 'OTRA', 'RESUELTO'),
    (13, 9, 1, 'El certificado SSL del subdominio de pedidos muestra advertencia de vencido.', '2026-10-30 15:20', 'OTRA', 'ABIERTO'),
    (19, 8, 1, 'Las imágenes de la galería no cargan en dispositivos móviles.', '2026-11-01 12:35', 'RENDIMIENTO', 'ABIERTO'),
    (14, NULL, 1, 'El portal no me deja actualizar los datos de mi tarjeta de crédito.', '2026-11-01 22:07', 'OTRA', 'ABIERTO');

INSERT INTO movimiento_ticket (id_ticket, id_responsable, id_nivel_resultante, fecha, observacion, estado_resultante) VALUES
    (1, 8,  2, '2026-10-21 09:30', 'Se descartó caché del navegador; requiere revisar la configuración del servidor web.', 'ESCALADO'),
    (2, 9,  1, '2026-10-23 08:10', 'Se revisó el registro SPF del dominio; pendiente confirmación del cliente.', 'ABIERTO'),
    (3, 9,  2, '2026-10-25 11:00', 'La base de datos responde; el error aparece solo con el usuario de la aplicación.', 'ESCALADO'),
    (3, 10, 3, '2026-10-27 16:45', 'Se requiere intervención de desarrollo para corregir el esquema migrado.', 'ESCALADO'),
    (5, 8,  1, '2026-10-28 08:20', 'Se aumentó upload_max_filesize a 64 MB en la configuración de PHP.', 'RESUELTO');
