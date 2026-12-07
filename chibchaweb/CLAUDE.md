# ChibchaWEB: contexto del proyecto

ChibchaWEB es una empresa ficticia de hosting web. Este repositorio tiene el **prototipo funcional** del proyecto semestral de Fundamentos de Ingeniería de Software (Universidad Distrital, 2026-III). Lo hace Steven Navarro Parrales y lo revisa el docente Henry Alberto Diosa.

El alcance está **cerrado**: 25 casos de uso y 4 requerimientos técnicos (`docs/casos-de-uso.md`). No se agregan ni se quitan casos de uso. La nota se pone comparando el código con el modelado estructural **corregido** (revisión RevHAD6), así que **el código tiene que coincidir con el modelo**: mismos nombres de clases, atributos, métodos, tipos de retorno y relaciones. El modelo final está en `docs/modelo/` y en `docs/diagramas/`.

Idioma de trabajo: **español** (código del dominio, mensajes, commits y documentación).

## Estructura del monorepo

```
backend/     Django 5 + DRF + PostgreSQL 16 → ver backend/CLAUDE.md
frontend/    Angular 18+ (standalone) → ver frontend/CLAUDE.md
docs/        modelo y contratos (fuente de verdad) → ver índice abajo
docker-compose.yml   db, backend, frontend, tareas
```

## Arquitectura: la regla que no se rompe

```
frontend (Angular) ──HTTP/JSON──▶ web (vistas DRF) ──DTO──▶ servicio ──▶ dominio ◀── persistencia (mapeadores)
                                                                         ▲
                                                        adaptadores ─────┘ (realizan Integraciones Externas)
```

1. **El servicio solo habla con el dominio.** El modelo define 11 interfaces `ServicioX`; el código las implementa en `ServicioXImpl`. Cada implementación recibe por constructor **interfaces del dominio**: repositorios (`RepositorioUsuario`, …), integraciones (`PasarelaPago`, `Notificador`, …) y `UnidadDeTrabajo`. **Nunca importa un mapeador, un modelo ORM, `django.db` ni DRF.**
2. **El dominio es puro.** No importa Django, DRF ni otras capas. Define las interfaces que otras capas realizan (paquetes *Integraciones Externas* y *Repositorios*). La única excepción es `dominio.respaldo`, que puede usar `cryptography` y `twofish`.
3. **La persistencia realiza los repositorios.** Cada `MapeadorX` hereda de `Mapeador[T]` y realiza `RepositorioX`. `Mapeador` tiene el gestor de contingencia y respalda toda escritura que falle.
4. **Los adaptadores realizan las integraciones.** En el modelo están dentro del dominio; en el código viven en `chibchaweb.adaptadores` para aislar las bibliotecas externas.
5. **La capa web solo conoce interfaces de servicio y DTO.**
6. **Solo `backend/config/contenedor.py` conoce todas las capas** y arma las dependencias.

`lint-imports` (`backend/.importlinter`) hace cumplir estas reglas. Detalle en `docs/arquitectura.md`.

## Reglas de nombrado

- **Python:** las clases conservan el nombre exacto del modelo. Métodos y atributos pasan a `snake_case` de forma mecánica (`fechaProximoIntento` → `fecha_proximo_intento`). Los atributos privados (`-`) llevan `_` y se exponen con `@property` solo si alguien los necesita leer. Las enumeraciones son `enum.Enum` con los literales exactos.
- **Retornos:** se respeta el tipo del modelo. Una operación del dominio que devuelve `Boolean` devuelve `False` cuando una regla de negocio impide la acción (no lanza excepción). Las que devuelven `void` no fallan por reglas de negocio. Ver `docs/reglas-negocio.md`, sección *Convenciones*.
- **TypeScript:** las interfaces DTO conservan el nombre del modelo (`DatosRegistro`, `ResultadoOperacion`). Los campos JSON van en `camelCase`, igual que en el modelo.
- **BD:** tablas y columnas de `docs/schema.sql` (ER-PER-01). No se cambia sin actualizar el documento.
- No inventes clases ni operaciones públicas en dominio o servicio. Si de verdad hace falta una, **detente y pregunta** (ver `docs/pendientes-modelo.md`).

## Documentación (leer antes de implementar)

| Archivo | Para qué |
|---|---|
| `docs/arquitectura.md` | capas, dependencias, flujo de una petición, contenedor, transacciones, contingencia |
| `docs/modelo/dominio.md` | las 65 clases del dominio (incluye Integraciones y Repositorios) con atributos, métodos y descripciones |
| `docs/modelo/relaciones.md` | herencias, realizaciones, asociaciones y patrones |
| `docs/modelo/servicio.md` | 11 interfaces de servicio y 21 DTO |
| `docs/modelo/persistencia.md` | `Mapeador<T>`, 7 mapeadores, `UnidadDeTrabajoBD` |
| `docs/modelo/adaptadores.md` | los 6 adaptadores |
| `docs/diagramas/` | DC-MDO-01, DC-SRV-01, DC-PER-01 (PDF y SVG) y ER-PER-01 |
| `docs/reglas-negocio.md` | tarifas, cobro con reintentos, liquidación, estados, validaciones |
| `docs/casos-de-uso.md` | los 25 CU con actor, flujo, operaciones de servicio, endpoint y pantalla |
| `docs/api.md` | contrato REST entre backend y frontend |
| `docs/ui.md` + `docs/ui/mockups/` | pantallas M-01…M-20, rutas, navegación por rol, tokens de diseño |
| `docs/base-de-datos.md` + `schema.sql` + `seed_dev.sql` | modelo relacional y datos de desarrollo |
| `docs/decisiones.md` | decisiones técnicas y de modelado, con su motivo |
| `docs/pendientes-modelo.md` | huecos conocidos entre modelo e interfaz: **preguntar antes de resolverlos** |
| `docs/plan-implementacion.md` | fases, orden y tabla de avance por CU |

Prioridad si dos documentos se contradicen: `docs/modelo/` > `reglas-negocio.md` > `api.md` > `ui.md`. Si la contradicción no se resuelve con esa regla, para y pregunta.

## Modo orquestador

La sesión principal coordina y delega en subagentes (`.claude/agents/`):

- `backend-dev`: dominio, persistencia, servicios, API y pruebas del backend.
- `frontend-dev`: Angular, consume `docs/api.md`.
- `qa-pruebas`: pruebas de integración y e2e por caso de uso.
- `revisor-arquitectura`: solo lectura. Revisa capas, nombres contra el modelo y cobertura del CU. **Interviene antes de dar un CU por terminado.**

Cómo trabajar:

1. Usa `/implementar-cu CU-XXX-NN` para cada caso de uso.
2. Backend y frontend avanzan en paralelo porque el contrato está fijado en `docs/api.md`. El frontend usa datos simulados mientras el endpoint no exista.
3. Si un subagente encuentra una contradicción o un hueco, para y lo reporta. No elige por su cuenta.
4. Actualiza la tabla de avance de `docs/plan-implementacion.md` al cerrar cada CU.

## Definición de terminado (por CU)

- [ ] Las operaciones de servicio existen con la firma del modelo y la lógica de negocio vive en el dominio.
- [ ] Pruebas unitarias del dominio (sin BD), pruebas del servicio con repositorios en memoria y prueba de integración del endpoint con PostgreSQL.
- [ ] El endpoint cumple `docs/api.md`.
- [ ] La pantalla se parece al mockup, respeta la navegación del rol y maneja los errores.
- [ ] `lint-imports`, `ruff`, `pytest`, `ng lint` y `ng test` pasan.
- [ ] `revisor-arquitectura` aprobó el CU.

## Comandos

```bash
docker compose up -d db                                    # postgres con schema.sql + seed_dev.sql
cd backend && pytest && lint-imports && ruff check .       # backend
cd backend && python manage.py runserver                   # API en :8000
cd backend && python manage.py cargar_pagos --fecha 2026-12-01        # CU-FAC-01 (tarea diaria)
cd backend && python manage.py liquidar_comisiones --fecha 2026-12-01 # CU-COM-01/02 (tarea diaria)
cd frontend && npm start                                    # :4200 con proxy a /api
cd frontend && ng test --watch=false && ng lint
```

## Prohibido

- Que el servicio importe algo de `persistencia`, `adaptadores` o `web`, o algo de Django ORM o DRF.
- Meter lógica de negocio en vistas, serializers, mapeadores o en la implementación del servicio. Validaciones, cálculos y transiciones de estado van en el dominio.
- Guardar o respaldar `codigoSeguridad`. Guardar el número de tarjeta sin cifrar. Registrar en logs datos de la tarjeta.
- Borrar físicamente usuarios. Las bajas son lógicas.
- Cambiar `docs/schema.sql` o `docs/api.md` sin decirlo y sin anotarlo en `docs/decisiones.md`.
- Leer o escribir `.env` con secretos reales.
