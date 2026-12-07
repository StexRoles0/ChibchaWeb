# Cómo usar este contexto con Claude Code (VS Code)

Versión 2: alineada con el modelo estructural corregido (revisión RevHAD6) y la especificación funcional corregida. Si ya habías empezado con la versión anterior, lee primero `docs/correcciones-revhad6.md`.

1. Descomprime el zip en la raíz del repositorio (donde van a quedar `backend/` y `frontend/`). Haz `git init` y un primer commit.
2. Abre la carpeta en VS Code con la extensión de Claude Code. Al iniciar, Claude carga `CLAUDE.md`; los de `backend/` y `frontend/` se cargan al trabajar en esas carpetas.
3. Elige el modelo de la sesión principal con `/model`; esa sesión orquesta. Los subagentes traen su modelo en el campo `model:` de `.claude/agents/*.md` (Sonnet para desarrollo y pruebas, Opus para el revisor).
4. Primer mensaje sugerido:
   > Lee CLAUDE.md, docs/plan-implementacion.md y docs/pendientes-modelo.md. Ejecuta la Fase 0 (andamiaje) delegando en backend-dev y frontend-dev en paralelo, y luego la Fase 1 (dominio completo con pruebas, interfaces de servicio y DTO) en backend-dev. Al final pide a revisor-arquitectura que revise la conformidad del dominio con docs/modelo/.
5. Después, un caso de uso a la vez, en el orden del plan: `/implementar-cu CU-AUTH-02`, `/implementar-cu CU-AUTH-03`, …
6. Cuando Claude llegue a un punto de `docs/pendientes-modelo.md` marcado *pendiente* (P-01, P-03, P-04), te va a preguntar. Responde y pídele que anote la decisión.
7. Comandos útiles: `/verificar-capas` y `/revisar-conformidad` (genera `docs/reporte-conformidad.md`).

## Contenido

```
CLAUDE.md                      reglas globales, arquitectura, definición de terminado, modo orquestador
backend/CLAUDE.md              estructura Django, traducción modelo→Python, pruebas
backend/.importlinter          contratos de capas
frontend/CLAUDE.md             estructura Angular, reglas, modo simulado
.claude/settings.json          permisos (permite pytest/ng/docker; bloquea .env, schema.sql, git push)
.claude/agents/                backend-dev, frontend-dev, qa-pruebas, revisor-arquitectura
.claude/skills/                implementar-cu, verificar-capas, revisar-conformidad
docs/modelo/                   112 clases (dominio, servicio, persistencia, adaptadores) + relaciones y patrones
docs/diagramas/                DC-MDO-01, DC-SRV-01, DC-PER-01 (PDF y SVG) y ER-PER-01
docs/*.md                      arquitectura, reglas, casos de uso, API, UI, BD, decisiones, pendientes, plan, correcciones
docs/schema.sql, seed_dev.sql  esquema ER-PER-01 y datos de desarrollo (probados en PostgreSQL 16)
docs/ui/mockups/               M01…M20 (M16 ahora es Consultas)
```
