# Modelo de datos — MVP de NEXOTECH

Versión 0.2 (borrador para revisar) · 17 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/000-mvp/data-model.md`
Deriva de: `rf.md` §8 (entidades) y `rnf-backend.md` (RNF-BE-03, 05, 07, 23).
Implementación: `backend/app/models/` y `backend/migrations/versions/`.

## 1. Decisiones generales

| # | Decisión | Por qué |
|---|---|---|
| M1 | **Claves primarias UUID** (`gen_random_uuid()`, nativo desde Postgres 13) en todas las tablas | Los IDs de vacantes y postulaciones salen en URLs públicas: un UUID no se puede enumerar. Un único tipo de ID simplifica las reglas de los agentes |
| M2 | **Enums como `VARCHAR` + `CHECK`**, no tipos `ENUM` nativos | Añadir un valor es cambiar un `CHECK` en una migración. Con `ENUM` nativo hace falta `ALTER TYPE` y Alembic autogenerate no lo detecta |
| M3 | **Valores de enum en inglés y estables** (`semi_senior`, `rejected`) | Son códigos: los textos en español e inglés viven en los archivos de idioma del frontend (convención bilingüe) |
| M4 | **Fechas `timestamptz`** en UTC; `created_at`/`updated_at` los rellena la base | El frontend formatea según el idioma |
| M5 | **Reglas de una fila → `CHECK` en la base**; reglas entre filas → capa de servicio | La base protege los invariantes aunque falle el código; lo que un `CHECK` no puede expresar (p. ej. "al menos un requisito obligatorio") se valida en el servicio y se prueba |
| M6 | **Nombres de restricciones e índices por convención** (`ck_<tabla>_<regla>`, `uq_…`, `fk_…`, `ix_…`) | Migraciones estables y `downgrade` fiable. El backend puede traducir una violación a un código de error (RNF-BE-22) |
| M7 | **Relaciones con `lazy="raise"`** | Con SQLAlchemy async, una carga perezosa implícita es un error. Se carga explícitamente con `selectinload()` |
| M8 | **Nada derivado se guarda**, salvo la caché de F3 | El nivel de evidencia (fuerte/débil) y la explicación del matching se calculan con funciones puras (RNF-BE-20). La puntuación se cachea porque la lista se ordena y filtra por ella (RF-F3-03) |

## 2. Diagrama

```mermaid
erDiagram
    recruiters ||--o{ job_openings : "crea"
    recruiters ||--o{ recruiter_sessions : "abre"
    job_openings ||--o{ job_opening_requirements : "exige"
    skills ||--o{ job_opening_requirements : "es requisito"
    job_openings ||--o{ applications : "recibe"
    applications ||--o{ skill_evidence : "tiene"
    skills ||--o{ skill_evidence : "se prueba con"
```

## 3. Tablas

Tipos: `uuid`, `varchar(n)`, `text`, `bool`, `numeric`, `timestamptz`, `jsonb`, `varchar[]`.
**NN** = `NOT NULL`. Todas las tablas con `created_at` lo tienen NN con `now()` por defecto.

### 3.1 `recruiters` — reclutadores (RF-B-01)

| Columna | Tipo | Reglas |
|---|---|---|
| `id` | uuid | PK |
| `email` | varchar(254) | NN, único, en minúsculas (`CHECK`) |
| `password_hash` | varchar(255) | NN. `CHECK`: empieza por `$argon2id$` o `$2b$` (RNF-BE-03) |
| `full_name` | varchar(100) | NN |
| `is_active` | bool | NN, `true` |
| `created_at`, `updated_at` | timestamptz | NN |

### 3.2 `skills` — catálogo de habilidades (RF-B-02)

| Columna | Tipo | Reglas |
|---|---|---|
| `id` | uuid | PK |
| `slug` | varchar(60) | NN, único, `^[a-z0-9][a-z0-9-]*$`. Clave estable para los datos semilla (`fastapi`, `postgresql`) |
| `name` | varchar(60) | NN, único. Nombre propio de la tecnología, no se traduce |
| `category` | varchar | NN: `language`, `framework`, `database`, `tool`, `cloud` |
| `detection_aliases` | varchar(80)[] | NN, `{}`. Tokens en minúsculas que busca F1 |
| `learning_resources` | jsonb | NN. Array de **1 a 3** objetos `{title, url, language}` (`language` = `es` o `en`). La base comprueba la longitud; Pydantic, la forma |
| `created_at`, `updated_at` | timestamptz | NN |

### 3.3 `job_openings` — vacantes (RF-B-03, RF-B-04)

| Columna | Tipo | Reglas |
|---|---|---|
| `id` | uuid | PK |
| `title` | varchar(150) | NN |
| `description` | varchar(5000) | NN |
| `seniority_level` | varchar | NN: `junior`, `semi_senior`, `senior` |
| `work_mode` | varchar | NN: `remote`, `onsite`, `hybrid` |
| `location` | varchar(120) | opcional |
| `status` | varchar | NN, `draft` por defecto: `draft` → `published` → `closed` |
| `created_by_recruiter_id` | uuid | NN, FK `recruiters` (`RESTRICT`) |
| `published_at` | timestamptz | `CHECK`: obligatoria si no es `draft` |
| `closed_at` | timestamptz | `CHECK`: presente si y solo si es `closed` |
| `created_at`, `updated_at` | timestamptz | NN |

Índice `(status, published_at DESC)` para la landing (RF-B-05).
**En el servicio:** al menos un requisito `required`; solo se pasa de `draft` a `published` y de `published` a `closed`.

### 3.4 `job_opening_requirements` — requisitos de la vacante (N:M)

| Columna | Tipo | Reglas |
|---|---|---|
| `job_opening_id` | uuid | PK, FK `job_openings` (`CASCADE`) |
| `skill_id` | uuid | PK, FK `skills` (`RESTRICT`) |
| `requirement_type` | varchar | NN: `required`, `preferred` |

La PK compuesta impide repetir una habilidad en la misma vacante.

### 3.5 `applications` — postulaciones (RF-B-07 a RF-B-09, F1, F3, F6)

Por la regla de `rf.md` §8, el análisis, la caché del matching y la retroalimentación son columnas de la postulación.

| Columna | Tipo | Reglas |
|---|---|---|
| `id` | uuid | PK |
| `job_opening_id` | uuid | NN, FK `job_openings` (`RESTRICT`: cerrar una vacante conserva sus postulaciones) |
| `candidate_name` | varchar(100) | NN. **Nunca al LLM ni a los logs** (RNF-BE-08, 29) |
| `candidate_email` | varchar(254) | NN, en minúsculas. Único por vacante (`uq_applications_job_opening_id_candidate_email`) |
| `github_username` | varchar(39) | opcional (máximo de GitHub) |
| `repo_analysis_consent` | bool | NN, `false`. `CHECK`: `true` si hay `github_username` |
| `preferred_language` | varchar | NN: `es`, `en` |
| `stage` | varchar | NN, `received`: `received`, `in_review`, `interview`, `offer`, `rejected`. Solo la etapa actual |
| `tracking_token_hash` | varchar(64) | NN, único. SHA-256 en hex del token (`CHECK ^[0-9a-f]{64}$`); el token nunca se guarda (RNF-BE-05) |
| `analysis_status` | varchar | NN: `pending`, `running`, `completed`, `failed`, `not_applicable`. `CHECK`: `not_applicable` si y solo si no hay `github_username` |
| `analysis_error` | varchar | `no_public_repos`, `rate_limited`, `network_error`, `unexpected_error`. `CHECK`: presente si y solo si `failed` |
| `analysis_started_at`, `analysis_finished_at` | timestamptz | opcionales. Sirven para medir RNF-BE-11. `analysis_started_at` identifica además cada ejecución: al guardar, un análisis comprueba que sigue siendo el suyo (spec 003 §6.1) |
| `analysis_attempts` | integer | NN, 0. Veces que ha empezado el análisis desde el último relanzamiento manual; el barrido automático no relanza uno que haya empezado 3 veces (spec 003 §6.2). Llega con la spec 003 |
| `profile_summary` | text | opcional. Resumen del LLM o de plantilla (RF-F1-05, deseable) |
| `ownership_challenge_code` | varchar(16) | NN. Código que el candidato pega en su bio (RF-F1-06). **Lo genera la base** con un valor por defecto aleatorio a partir de `gen_random_uuid()` (10 caracteres hexadecimales en grupos, p. ej. `7f3a-9c0d-a2`), también en filas sin cuenta, donde la API lo devuelve como `null`. Sin `CHECK`, para que el código anterior pueda seguir insertando (regla de §5). No es secreto. Llega con la spec 003 |
| `github_ownership_verified_at` | timestamptz | opcional. `CHECK`: solo si existe `github_username`. Fecha en que se verificó la propiedad de la cuenta; no caduca (RF-F1-06). Llega con la spec 003 |
| `fit_score` | numeric(5,2) | 0–100 (`CHECK`). `NULL` hasta el primer cálculo |
| `covers_all_required_skills` | bool | caché para el filtro de RF-F3-03 |
| `fit_computed_at` | timestamptz | cuándo se calculó la caché |
| `rejection_reasons` | varchar(40)[] | NN, `{}`. Valores: `missing_required_skills`, `seniority_mismatch`, `position_filled`, `other`. `CHECK`: no vacío si y solo si `stage = rejected` (RF-F6-01) |
| `rejection_internal_note` | varchar(2000) | opcional. Nunca se muestra al candidato |
| `rejected_at` | timestamptz | opcional. La fija `/reject`; la migración de la 005 la rellena con `updated_at` en las ya descartadas. Base del plazo de RF-F6-05. Llega con la spec 005 |
| `feedback_text` | text | borrador editable mientras `feedback_published_at` sea `NULL` |
| `feedback_source` | varchar | `llm` / `template`; `NULL` si no se ha generado. Sin `CHECK` (spec 005 §6). Llega con la spec 005 |
| `feedback_fallback_reason` | varchar | `no_llm_configured` / `llm_error` / `llm_timeout` / `output_rejected`; solo con `template`. Sin `CHECK`. Llega con la spec 005 |
| `feedback_generated_without_analysis` | bool | NN, `false`. El borrador se generó sin datos de F1 (H-34). Llega con la spec 005 |
| `feedback_learning_path_shortened` | bool | NN, `false`. Se recortó la ruta de aprendizaje para no pasar de 8 000 caracteres. Llega con la spec 005 |
| `feedback_generated_at` | timestamptz | opcional. Fecha de la última generación. Llega con la spec 005 |
| `feedback_edited` | bool | NN, `false`. El reclutador cambió el texto generado. Llega con la spec 005 |
| `feedback_published_at` | timestamptz | `CHECK`: solo con `stage = rejected` y `feedback_text` presente. Una vez fijada, el servicio no permite editar (RF-F6-04) |
| `created_at`, `updated_at` | timestamptz | NN. `created_at` es la fecha de postulación |

Índices `(job_opening_id, fit_score DESC NULLS LAST)` para RF-B-09 y RF-F3-03, y `(job_opening_id, covers_all_required_skills, fit_score DESC NULLS LAST)` para el filtro combinado de la spec 004 (M-37).
**En el servicio:** una cuenta de GitHub o al menos una habilidad declarada (RF-B-07); máximo 15 declaradas (RF-F1-07); las transiciones de etapa de RF-B-09.

### 3.6 `skill_evidence` — evidencias de habilidad (RF-F1-02, RF-F1-07)

| Columna | Tipo | Reglas |
|---|---|---|
| `id` | uuid | PK |
| `application_id` | uuid | NN, FK `applications` (`CASCADE`) |
| `skill_id` | uuid | NN, FK `skills` (`RESTRICT`) |
| `source` | varchar | NN: `detected`, `declared` |
| `provider` | varchar | `github` (`gitlab` hasta la spec 002 v0.5) |
| `repository_full_name` | varchar(255) | p. ej. `laura/api` |
| `repository_url` | varchar(500) | |
| `file_path` | varchar(500) | `NULL` si la prueba es el lenguaje que informa la API |
| `evidence_url` | varchar(1000) | enlace directo a la prueba |
| `last_activity_at` | timestamptz | actividad más reciente del repo (RF-F1-03) |
| `created_at` | timestamptz | NN |

- `CHECK`: `detected` si y solo si `provider`, `repository_full_name`, `repository_url` y `evidence_url` están presentes; `declared` no lleva datos de repo.
- Único parcial: una habilidad se declara una sola vez por postulación.
- Único parcial: el mismo archivo del mismo repo prueba una habilidad una sola vez (`NULLS NOT DISTINCT`, Postgres 15+).
- "Prevalece la detectada" (RF-F1-07) lo resuelve la función de matching; las dos filas pueden convivir.
- Al relanzar el análisis (RF-F1-01), el servicio borra las filas `detected` de esa postulación y las vuelve a crear en la misma transacción.

### 3.7 `recruiter_sessions` — sesiones del reclutador (RF-B-01)

Una fila por sesión abierta. El token de sesión es opaco (256 bits de `secrets`) y **nunca se guarda**: solo su SHA-256 (constitución V, CA-B-01-06). El logout borra la fila.

| Columna | Tipo | Reglas |
|---|---|---|
| `id` | uuid | PK |
| `recruiter_id` | uuid | NN, FK `recruiters` (`CASCADE`), índice |
| `token_hash` | varchar(64) | NN, único. SHA-256 en hex (`CHECK ^[0-9a-f]{64}$`) |
| `expires_at` | timestamptz | NN. Como máximo 8 horas después del login (RNF-BE-04) |
| `created_at` | timestamptz | NN |

**En el servicio:** una sesión vale si su `expires_at` no ha pasado y su reclutador sigue activo. Las filas caducadas de un reclutador se borran cuando vuelve a iniciar sesión.

## 4. Seguridad en Supabase (RNF-BE-07)

La segunda migración (`lock down supabase api roles`):

1. Activa **RLS sin políticas** en todas las tablas, incluida `alembic_version`. El backend se conecta como propietario de las tablas, así que no le afecta; cualquier otro rol no ve nada. También deja limpio el *security advisor*.
2. **Revoca** los permisos de `anon` y `authenticated` sobre esas tablas y quita los permisos por defecto para tablas futuras.

Los pasos que nombran roles de Supabase solo se ejecutan si esos roles existen, así que la misma migración funciona en Docker y en el CI.
Sigue pendiente desactivar la Data API desde el panel (doble barrera).

**Regla para migraciones futuras:** toda tabla nueva lleva `ENABLE ROW LEVEL SECURITY` en su migración.

## 5. Migraciones (RNF-BE-23)

| Revisión | Contenido |
|---|---|
| `c79478762e23` | `create mvp schema`: las 6 tablas, restricciones e índices |
| `64185226bddd` | `lock down supabase api roles` |
| `1fac88b50e12` | `create recruiter sessions`: tabla `recruiter_sessions` con RLS y sin permisos para `anon` ni `authenticated` |
| `d968fa97e96f` | `drop gitlab username`: GitLab sale del MVP (spec 002 v0.5). Borra `applications.gitlab_username`, los `CHECK` de consentimiento y `not_applicable` miran solo `github_username`, y `skill_evidence.provider` solo admite `github`. Un solo paso: la versión anterior (`main`) no lee ni escribe `applications` |
| `a3c5e7f19b24` | `add verified profile columns` (spec 003): `applications.ownership_challenge_code` (`NOT NULL`, con valor por defecto aleatorio en la base), `github_ownership_verified_at` con su `CHECK` (`ck_applications_github_ownership_requires_username`) y `analysis_attempts` (`NOT NULL`, 0). Un solo paso: las `NOT NULL` tienen valor por defecto en la base y el `CHECK` se cumple con `NULL` (`github_ownership_verified_at` queda `NULL`), así que el `INSERT` de la versión anterior sigue valiendo (H-01) |
| `b7d2f4a68c13` | `add fit filter index` (spec 004, M-37): índice `ix_applications_job_opening_id_covers_fit` sobre `applications (job_opening_id, covers_all_required_skills, fit_score DESC NULLS LAST)` para el filtro `only_covering_required_skills` combinado con el orden `best_fit`. Sin cambios de columnas, así que la regla de despliegue no se ve afectada |
| `c4e8a1b25d97` | `add feedback columns` (spec 005): `applications.rejected_at` (rellenada con `updated_at` en las ya descartadas, sin tocar `updated_at`), `feedback_source`, `feedback_fallback_reason`, `feedback_generated_without_analysis`, `feedback_learning_path_shortened`, `feedback_generated_at` y `feedback_edited`. Las booleanas son `NOT NULL` con valor por defecto en la base y no hay `CHECK`, así que el código anterior sigue insertando |

- `DATABASE_URL` sale solo del entorno; `alembic.ini` no guarda ninguna URL. En Supabase: session pooler (puerto 5432) con `?ssl=require`.
- Nombres de archivo con fecha (`2026_11_16_2041-<rev>_<slug>.py`) para que el orden se lea en el árbol.
- Toda migración debe pasar `upgrade` → `alembic check` (sin diferencias con los modelos) → `downgrade base` → `upgrade`.
- **Una columna nueva `NOT NULL` o con `CHECK` tiene que poder cumplirla el código de la versión anterior.** El job `deploy` ejecuta `alembic upgrade head` antes de desplegar, así que durante unos minutos, y en una vuelta atrás, ese código sigue escribiendo en el esquema nuevo. Si no puede cumplirla, la columna lleva un valor por defecto en la base o se añade en dos pasos (spec 003, H-01).
- Los datos semilla (catálogo, reclutadores de demo) **no** van en migraciones: los carga un script idempotente (RNF-BE-27).

## 6. Fuera de esta versión

- GitLab (salió del MVP el 23 nov, spec 002 v0.5): sin columnas ni verificación de GitLab.
- F2 (mini-reto): sus tablas tendrán su propio documento.
