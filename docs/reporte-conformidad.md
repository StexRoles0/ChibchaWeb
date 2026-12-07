# Reporte de conformidad con el modelo (RevHAD6)

Fecha: 2026-12-07. Revisor: `revisor-arquitectura` (solo lectura). **Veredicto: aprobado con observaciones menores.** Ningún CU quedó rechazado.

## Verificaciones
- `lint-imports`: 7 contratos cumplidos, 0 rotos. `ruff check .`: sin hallazgos. `pytest`: 558 pruebas pasan (incluye integración con PostgreSQL y caída real de la BD).
- Un script de introspección cruzó las tablas de `docs/modelo/*.md` con las clases Python: nombres, parámetros, retornos, abstracción, herencia y públicos que sobran.

## Conformidad
| Capa | Resultado |
|---|---|
| Dominio | 65/65 clases. Sin faltantes ni públicos de más (salvo `CreadorRegistroLegado.TIPOS`, D-25). Los `Boolean` devuelven `bool`. Herencias, realizaciones y literales de enum coinciden con `relaciones.md`. Las colecciones `[0..*]` devuelven `tuple` (convención de `backend/CLAUDE.md`). Getters y setters según D-21. |
| Servicio | Las 11 interfaces y los 21 DTO coinciden con DC-SRV-01. Las `ServicioXImpl` no tienen públicos de más. |
| Persistencia | `Mapeador[T]` con `_nombre_tabla`, `_gestor`, `_existe` y `_respaldar`. Los 6 `MapeadorX(Mapeador[X], RepositorioX)`, `MapeadorCatalogo(RepositorioCatalogo)` y `UnidadDeTrabajoBD` coinciden. |
| Adaptadores | Los 6 existen con su interfaz y sus atributos del modelo. Los simulados están cubiertos por D-06. |
| Patrones | Strategy (cifrado y categoría), Adapter, Builder, Factory Method parametrizado, Data Mapper + Layer Supertype + Repository. |
| Lo retirado | No queda código que lo use. |
| Seguridad | El código de seguridad no se persiste ni se respalda. La tarjeta se guarda cifrada con AES. No hay datos de tarjeta en los logs. Hay CSRF y `state` de OAuth. |

## Observaciones y qué se hizo
| # | Observación | Estado |
|---|---|---|
| 1 | `calcular_comision` no comprobaba `requiere_liquidacion` | Corregido |
| 2 | `sincronizar_respaldo` ignoraba el retorno de `confirmar_sincronizacion` | Corregido (responde `exito=false`) |
| 3 | El código `DIS-XXXXXX` y el número de cheque se generan en el servicio | Aceptado (D-25) |
| 4 | Estados de suscripción comparados como texto en el servicio | Corregido (`EstadoSuscripcion`) |
| 5 | El mensaje decía "3 dígitos" aunque el dominio acepta 3 o 4 | Corregido |
| 6 | El límite de 4000 caracteres del ticket estaba repetido en el servicio | Corregido (solo en el dominio) |
| 7 | RN-14 (una parte por operación) se valida en el servicio | Aceptado: es la forma del DTO |
| 8 | Conteos de la migración salen del log; regla de reporte en el servicio | Aceptado: los registros legados no se persisten |
| 9 | Docstring de comandos desactualizado | Corregido |

## Cobertura por CU
| CU | Veredicto |
|---|---|
| AUTH-01, AUTH-02, AUTH-03 | Aprobado |
| CLI-01, CLI-02, CLI-03 | Aprobado |
| EMP-01 … EMP-04 | Aprobado |
| DIS-01 … DIS-04 | Aprobado (DIS-02: D-25) |
| CON-01, CON-02 | Aprobado |
| FAC-01 | Aprobado |
| DOM-01, DOM-02 | Aprobado (orden de D-19) |
| COM-01, COM-02 | Aprobado (después de la corrección 1; COM-02: D-25) |
| SOP-01, SOP-02, SOP-03 | Aprobado |
| MIG-01 | Aprobado |
| RT04 | Aprobado (después de la corrección 2) |
