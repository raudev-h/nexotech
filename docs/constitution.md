# Constitución de NEXOTECH

Versión 0.6 (borrador para revisar) · 22 de noviembre de 2026 · Raúl y Aniel
Ruta en el repo: `docs/constitution.md`

Este documento recoge los principios que no se negocian en ninguna feature. Si una spec, un plan o una tarea contradice la constitución, manda la constitución. Lo que no está aquí lo decide la spec de cada feature.

**Orden de precedencia:** constitución → `docs/producto.md` y RNF → `spec.md` de la feature → `plan.md` → `tasks.md` → código.

---

## I. La spec manda

- Ningún código se escribe sin una `spec.md` aprobada por los dos. El flujo es siempre **spec → plan → tareas → código → MR**.
- La `spec.md` dice **qué** y **por qué**, con criterios de aceptación comprobables. El `plan.md` dice **cómo**. El `tasks.md` divide el plan en pasos pequeños, que se puedan revisar uno a uno.
- Si al implementar aparece algo que la spec no cubre o contradice, el agente **se detiene y pregunta**. No improvisa. Primero se corrige la spec y después el código.
- Cada cambio en el código se puede rastrear hasta un requisito (`RF-…` o `RNF-…`).

## II. Alcance cerrado

- El MVP es lo que aparece en el recorrido de la demo (`docs/producto.md`). Si un requisito no aparece en la demo, no entra.
- Lo que la sección "Fuera del alcance" excluye no se construye, aunque parezca útil o sencillo. Tampoco se dejan "preparadas" extensiones que nadie pidió (abstracciones, flags o tablas para el futuro).
- Primero se terminan los requisitos imprescindibles (I) de una feature y después sus deseables (D).

## III. Núcleo determinista, LLM como redactor

- La detección de habilidades (F1) y el matching (F3) son **funciones puras**: la misma entrada da siempre la misma salida, sin red, sin base de datos y sin LLM.
- El LLM **solo redacta texto** a partir de datos ya calculados. Nunca decide, puntúa, clasifica ni inventa datos ni enlaces.
- Todo uso del LLM pasa por `LLMProvider` y tiene un respaldo de plantilla (`TemplateProvider`). Si el LLM falla o tarda, el producto sigue funcionando.

## IV. La decisión es humana

- El sistema nunca descarta ni hace avanzar a un candidato por sí mismo. La puntuación ordena y explica; la etapa solo la cambia un reclutador.
- Ninguna retroalimentación llega al candidato sin que un reclutador la revise y la apruebe.
- La interfaz dice "sin evidencia", nunca "no sabe": que no haya código público no prueba que el candidato no tenga la habilidad.

## V. Privacidad y datos

- **Solo datos sintéticos o públicos** (regla del evento). En las semillas solo se usan cuentas de GitHub/GitLab del equipo o creadas para la demo.
- Al LLM nunca se envían el nombre ni el email del candidato, solo datos derivados.
- Ningún secreto entra en el repositorio ni en los logs. Toda la configuración sale de variables de entorno, y `.env.example` las documenta sin valores reales.
- Se guarda solo lo necesario: los tokens se guardan como hash, y las contraseñas, con Argon2id o bcrypt.

## VI. Seguro por defecto

- Todo endpoint de reclutador exige autenticación. Lo público es la excepción y se declara explícitamente.
- Toda entrada se valida con límites (Pydantic en el backend). Ningún error expone trazas ni detalles internos al cliente.
- CORS solo admite los orígenes configurados, nunca `"*"`.
- Solo el backend accede a la base de datos.

## VII. Calidad comprobable

- Cada criterio de aceptación de una spec tiene al menos un test. Una tarea no está terminada hasta que sus tests pasan.
- La lógica de F1, F3 y F6 se prueba sin red: lo externo (APIs de GitHub/GitLab, LLM) se sustituye por dobles de prueba (`FakeProvider`, respuestas simuladas).
- Nada se integra en `main` con el pipeline en rojo. El lint y el formato no se discuten: los decide la herramienta (ruff en el backend, el linter configurado en el frontend).
- Todo cambio de esquema va en una migración versionada y compatible con la versión anterior.

## VIII. Código legible: los identificadores en inglés

- **Todo identificador está en inglés y se describe a sí mismo**: variables, funciones, clases, módulos, tablas, columnas, endpoints, valores de enums y códigos de error. Se prefiere `calculate_fit_score(application, job_opening)` a `calc(a, j)`. Nada de abreviaturas salvo las universales (`id`, `url`, `api`, `db`).
- Convenciones: en Python, `snake_case` para funciones y variables y `PascalCase` para clases. En TypeScript, `camelCase` para funciones y variables y `PascalCase` para componentes y tipos. En la base de datos, tablas y columnas en `snake_case`.
- Los códigos de error son identificadores estables en inglés (p. ej. `job_opening_not_found`).
- Las specs, los planes, la documentación y los mensajes de commit se escriben en español.
- Los comentarios explican el **porqué**, no el qué. Si un comentario hace falta para entender qué hace el código, primero se mejoran los nombres.
- Las palabras del dominio se traducen siempre igual, según el glosario del final.

## IX. Bilingüe desde el primer día: español e inglés

- La aplicación está disponible en **español e inglés** desde la primera feature. El idioma por defecto es el español, y el usuario puede cambiarlo en cualquier pantalla.
- **Ningún texto visible se escribe en el código.** Cada texto se identifica con una clave (p. ej. `jobOpening.closedNotice`) y su contenido vive en un archivo por idioma (p. ej. `locales/es.json` y `locales/en.json`). El código solo usa claves.
- Cada idioma se **redacta**, no se traduce palabra por palabra. Lo que importa es que el texto suene natural en cada idioma, aunque las frases no coincidan.
- Una clave que existe en un idioma tiene que existir en el otro. Un test lo comprueba, y una clave que falte hace fallar el pipeline.
- **Backend:** los errores de la API devuelven un código estable (`code`) y, si hacen falta, sus parámetros. El frontend muestra el texto que corresponde a ese código en el idioma activo. El campo `message` es solo una ayuda para desarrolladores y nunca se muestra al usuario.
- Los textos que genera el backend para el usuario, como la retroalimentación de F6 y sus plantillas de respaldo, existen en los dos idiomas y se eligen según el idioma preferido del candidato.
- Las fechas y los números se formatean según el idioma activo, con las APIs de internacionalización de la plataforma (`Intl` en el frontend).
- El contenido que escriben los usuarios (títulos y descripciones de vacantes, notas, retroalimentación ya editada) **no se traduce**: se muestra tal como se escribió.
- Cómo se cargan los archivos de idioma en el frontend (con código propio o con una librería) lo decide el plan de la primera feature, respetando el principio X.

## X. Dependencias mínimas

- **No se instala ninguna dependencia sin preguntar antes**, ya sea de producción o de desarrollo, en el backend o en el frontend.
- Antes de proponer una, el agente comprueba si el problema se resuelve con la biblioteca estándar, con las dependencias que ya están instaladas o con poco código propio. **Solo pregunta si la dependencia es estrictamente necesaria.**
- Al preguntar, explica: qué problema resuelve, por qué no basta con lo que ya hay, qué alternativas descartó y su licencia.
- Solo se aceptan licencias permisivas (MIT, BSD, Apache 2.0…). Toda dependencia aprobada se fija en el lockfile (`uv.lock` o `package-lock.json`) y se declara en `THIRD_PARTY.md`.
- Excepción: se acepta MPL-2.0 (copyleft débil, a nivel de archivo) para componentes que se usan **sin modificar**. Su obligación solo afecta a los archivos de ese componente que se modifiquen y distribuyan, así que no alcanza al código propio. Se declaran en `THIRD_PARTY.md` con su licencia.

## XI. El contrato de la API es la frontera

- El backend y el frontend se comunican solo a través del contrato publicado en `/openapi.json`. Todos los endpoints declaran sus modelos de entrada y salida.
- Los tipos del frontend se generan a partir del contrato, no se escriben a mano.
- Un cambio que rompa el contrato necesita la aprobación de los dos en el MR.

## XII. Siempre desplegable

- `main` está siempre en un estado que se puede desplegar y demostrar. Todo entra por MR, nunca por push directo.
- Cada merge a `main` se despliega solo y se verifica con `smoke-prod`.
- La ejecución local con `docker compose up` funciona en todo momento: es el plan B que aceptan las reglas.
- Los cambios en archivos compartidos (esta constitución, `AGENTS.md`, `docs/` y la `spec.md` de cada feature) van en MRs propios, separados del código.

## XIII. Propiedad del código

- El código pertenece a Avangenio y Yarey Tech, que reconocen la autoría del equipo. Se mantiene en repositorios privados y solo se sube a servicios autorizados por los organizadores.
- Todo uso de IA y todo servicio de terceros queda declarado en el README.

---

## Gobernanza

- Cambiar esta constitución requiere un MR propio aprobado por los dos. Cada cambio sube la versión y se anota en el historial.
- Un cambio acotado, acordado por los dos, puede ir en un commit propio dentro del MR de docs de una feature, en lugar de un MR aparte. El commit solo toca la constitución y su mensaje explica el cambio.
- Cuando un agente detecta que una regla le impide cumplir una spec, lo señala; no se salta la regla.

## Historial

| Versión | Fecha | Cambio |
|---|---|---|
| 0.6 | 22 nov 2026 | Glosario: términos nuevos de la spec 003 (F1): nivel de evidencia con cuentas verificadas (`verified_evidence_level`), propiedad de la cuenta (`OwnershipStatus`: `verified` / `not_verified`), código de verificación (`ownership_challenge_code`) y repo fijado (`pinned_repository`) (hallazgo H-35 de la spec 003). |
| 0.5 | 19 nov 2026 | Glosario alineado con el código y la migración ya existentes: `match_score` → `fit_score` y `in_progress` → `running` (hallazgo H-10 de la spec 002). El ejemplo del principio VIII pasa a `calculate_fit_score`. |
| 0.4 | 19 nov 2026 | Principio X: se acepta MPL-2.0 para componentes sin modificar (lo necesita `httpx`, que depende de `certifi`; hallazgo H-07 de la spec 002). Gobernanza: los cambios acotados y acordados pueden ir en un commit propio dentro del MR de docs de una feature. |
| 0.3 | 17 nov 2026 | Versión anterior a este historial; las versiones hasta la 0.3 no tienen el cambio detallado (ver `git log -- docs/constitution.md`). |

## Glosario del dominio (español → código)

| Español | En el código |
|---|---|
| Reclutador | `Recruiter` |
| Candidato | `Candidate` |
| Habilidad / catálogo de habilidades | `Skill` / `skill_catalog` |
| Vacante | `JobOpening` (tabla `job_openings`) |
| Requisito de la vacante (obligatorio / deseable) | `JobRequirement` (`required` / `preferred`) |
| Estado de la vacante (borrador / publicada / cerrada) | `draft` / `published` / `closed` |
| Nivel (junior / semi-senior / senior) | `junior` / `semi_senior` / `senior` |
| Modalidad (remoto / presencial / híbrido) | `remote` / `onsite` / `hybrid` |
| Postulación | `Application` |
| Etapa (recibida / en revisión / entrevista / oferta / descartada) | `Stage`: `received` / `in_review` / `interview` / `offer` / `rejected` |
| Enlace / token de seguimiento | `tracking_link` / `tracking_token` |
| Perfil verificado | `VerifiedProfile` |
| Evidencia de habilidad (detectada / declarada) | `SkillEvidence` (`detected` / `declared`) |
| Nivel de evidencia (fuerte / débil) | `EvidenceLevel`: `strong` / `weak` |
| Nivel de evidencia con cuentas verificadas | `verified_evidence_level` |
| Propiedad de la cuenta (verificada / no verificada) | `OwnershipStatus`: `verified` / `not_verified` |
| Código de verificación de la propiedad | `ownership_challenge_code` |
| Repo fijado (en el perfil de GitHub) | `pinned_repository` |
| Estado del análisis (pendiente / en curso / completado / fallido / no aplica) | `AnalysisStatus`: `pending` / `running` / `completed` / `failed` / `not_applicable` |
| Puntuación de encaje | `fit_score` |
| Explicación del encaje (cumple / parcial / declarada / sin evidencia) | `MatchExplanation`: `met` / `partial` / `declared` / `no_evidence` |
| Motivo del descarte | `RejectionReason` |
| Retroalimentación | `Feedback` |
| Ruta de aprendizaje | `LearningPath` |
