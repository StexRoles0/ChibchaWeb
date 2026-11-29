# Seguridad de la Base de Datos (RNF-03 · Tarea T07)

## 1. Modelo de Roles y Usuarios de Conexión

El acceso sigue el principio de **mínimo privilegio** mediante roles de grupo (`NOLOGIN`) y usuarios de conexión dedicados (`LOGIN`) con límite de conexiones concurrentes y autenticación obligatoria `scram-sha-256`:

| Rol de grupo (`NOLOGIN`) | Usuario `LOGIN` | `CONNECTION LIMIT` | Propósito |
|---|---|---|---|
| `rol_cliente` | `app_cliente` | 50 | Portal del cliente (registro, contratación y tickets). |
| `rol_distribuidor` | `app_distribuidor` | 20 | Portal del distribuidor (consulta de referidos y comisiones). |
| `rol_administrativo` | `app_administrativo` | 15 | Gestión de personal, liquidación de comisiones y cheques. |
| `rol_soporte` | `app_soporte` | 20 | Atención y escalamiento de tickets. |
| `rol_tareas` | `app_tareas` | 5 | Procesos batch automatizados (renovaciones diarias). |

## 2. Matriz Rol × Objeto × Privilegio

| Objeto | `rol_cliente` | `rol_distribuidor` | `rol_administrativo` | `rol_soporte` | `rol_tareas` |
|---|---|---|---|---|---|
| **Catálogos** (`rol`, `franquicia`, `paquete_hosting`, `plan_pago`, `nivel_servicio`) | `SELECT` | `SELECT` | `SELECT` | `SELECT` | `SELECT` |
| `usuario` | `SELECT, INSERT, UPDATE` *(RLS: propio)* | `SELECT` *(RLS: propio + referidos)* | `SELECT, INSERT, UPDATE` | `SELECT` | `SELECT` |
| `cliente` | `SELECT, INSERT, UPDATE` *(RLS: propio)* | `SELECT` *(RLS: referidos)* | `SELECT` | — | `SELECT` |
| `distribuidor` | `SELECT` | `SELECT` | `SELECT, INSERT, UPDATE` | — | — |
| `empleado` | — | — | `SELECT, INSERT, UPDATE` | `SELECT` | — |
| `direccion` / `medio_pago` / `cuenta_acceso` | `SELECT, INSERT, UPDATE` | — | `SELECT` (`INSERT/UPDATE` en `cuenta_acceso`) | — | — |
| `tarjeta_credito` | `SELECT (id, algoritmo_cifrado, ultimos_digitos, vencimiento, id_franquicia)`, `INSERT`, `UPDATE` *(sin SELECT en `numero_cifrado`)* | — | — | — | `SELECT` |
| `sitio_web` | `SELECT` | — | `SELECT` | `SELECT` | `SELECT` |
| `suscripcion` | `SELECT` *(RLS: propias)* | `SELECT` *(RLS: referidos)* | `SELECT` | — | `SELECT, UPDATE` |
| `pago` | `SELECT` *(RLS: propios)* | `SELECT` *(RLS: referidos)* | `SELECT, UPDATE` | — | `SELECT, INSERT` |
| `comision` / `cheque` | — | `SELECT` *(RLS: propios)* | `SELECT, INSERT` | — | — |
| `ticket` | `SELECT, INSERT` *(RLS: propios)* | — | — | `SELECT` | — |
| `movimiento_ticket` | `SELECT` | — | — | `SELECT, INSERT` | — |
| `v_comision_detalle` *(security_invoker)* | — | `SELECT` *(filtrado por RLS)* | `SELECT` | — | — |
| `v_bandeja_tickets` *(security_invoker)* | — | — | — | `SELECT` | — |
| `v_suscripciones_por_vencer` *(security_invoker)* | — | — | `SELECT` | — | `SELECT` |
| `mv_resumen_mensual` | — | — | `SELECT` | — | — |
| `pr_contratar_hosting` *(SECURITY DEFINER)* | `EXECUTE` | — | — | — | — |
| `pr_calcular_comisiones` | — | — | `EXECUTE` | — | — |
| `pr_registrar_renovacion` | — | — | — | — | `EXECUTE` |
| `pr_escalar_ticket` *(SECURITY DEFINER)* | — | — | — | `EXECUTE` | — |

## 3. Comprobación en `psql`

```sql
-- 1. Protección de columnas de tarjeta para rol_cliente
SET ROLE rol_cliente;
SELECT id, ultimos_digitos, vencimiento FROM tarjeta_credito; -- OK
SELECT numero_cifrado FROM tarjeta_credito; -- ERROR: permission denied for table tarjeta_credito
RESET ROLE;

-- 2. Aislamiento RLS por cliente (ejemplo: cliente id = 12)
SET ROLE rol_cliente;
SET chibcha.id_usuario = '12';
SELECT id, nombre FROM usuario; -- Devuelve únicamente la fila id = 12
SELECT id, id_titular FROM suscripcion; -- Devuelve solo suscripciones del cliente 12
RESET chibcha.id_usuario;
RESET ROLE;

-- 3. Aislamiento RLS por distribuidor (ejemplo: distribuidor id = 1)
SET ROLE rol_distribuidor;
SET chibcha.id_usuario = '1';
SELECT id, mes, monto FROM v_comision_detalle; -- Devuelve solo comisiones del distribuidor 1
RESET chibcha.id_usuario;
RESET ROLE;

-- 4. Encapsulamiento de soporte (sin UPDATE directo sobre ticket)
SET ROLE rol_soporte;
UPDATE ticket SET estado = 'RESUELTO' WHERE id = 1; -- ERROR: permission denied for table ticket
RESET ROLE;

-- 5. La tarea programada lee la vista de renovaciones (RF-08)
SET ROLE rol_tareas;
SELECT count(*) FROM v_suscripciones_por_vencer; -- OK
RESET ROLE;
```

