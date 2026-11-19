# Requisitos no funcionales — Backend

Versión 0.1 (borrador para revisar) · 11 de noviembre de 2026 · Raúl
Ruta en el repo: `specs/000-mvp/rnf-backend.md` · Mismo formato que `rnf-frontend.md`

Condiciones de medición: los tiempos se miden **en el servidor** (cabecera `Server-Timing` que añade un middleware), no desde el navegador, porque la conexión desde Cuba distorsiona cualquier medición desde el cliente. Se mide con la instancia ya despierta y con los datos de demo cargados (hasta 50 vacantes y 200 postulaciones).

## Seguridad

| ID | Requisito | Criterio medible | Cómo se comprueba |
|---|---|---|---|
| RNF-BE-01 | Secretos | Ningún secreto en el repositorio: claves, contraseñas y tokens se leen de variables de entorno. `.env.example` lista todas las variables sin valores reales | Revisión de cada MR |
| RNF-BE-02 | CORS | Solo se aceptan los orígenes de `CORS_ORIGINS`, nunca `"*"` | `tests/test_cors.py` |
| RNF-BE-03 | Contraseñas | Las contraseñas de los reclutadores se guardan con Argon2id o bcrypt, nunca en texto plano ni con un hash rápido | Test que comprueba que la columna no contiene la contraseña y que el hash tiene el prefijo del algoritmo |
| RNF-BE-04 | Autenticación | Todo endpoint de reclutador responde `401` sin un token válido. El token caduca en 8 horas como máximo | Test parametrizado que recorre todas las rutas de reclutador sin token |
| RNF-BE-05 | Token de seguimiento | Se genera con `secrets` (al menos 256 bits) y se guarda solo su hash SHA-256. Viaja en una cabecera, no en la ruta de la API, para que no quede en los logs de acceso. Un token inválido o inexistente da el mismo `404`. La respuesta lleva `Cache-Control: no-store` | Tests del endpoint de seguimiento |
| RNF-BE-06 | Validación de entrada | Todo dato de entrada se valida con Pydantic, con longitudes máximas (p. ej. nombre ≤ 100 caracteres, descripción ≤ 5000). Un error devuelve `422` con el detalle por campo | Tests con entradas inválidas y demasiado largas |
| RNF-BE-07 | Acceso a la base de datos | Solo el backend accede a la base de datos: la Data API de Supabase está desactivada y se revocan los permisos de `anon` y `authenticated` | Panel de Supabase y *security advisor* sin avisos |
| RNF-BE-08 | Datos personales y LLM | Al LLM nunca se envían el nombre ni el email del candidato, solo datos derivados: habilidades, evidencias y requisitos | Revisión de código y test con un `FakeProvider` que registra lo que recibe |

## Rendimiento

| ID | Requisito | Criterio medible | Cómo se comprueba |
|---|---|---|---|
| RNF-BE-09 | Lecturas | Los endpoints de lectura (listado y detalle de vacantes, seguimiento y postulaciones de una vacante) tardan ≤ 300 ms en el servidor en el 95 % de las peticiones | `Server-Timing` en 50 peticiones seguidas por endpoint |
| RNF-BE-10 | Postulación | Crear una postulación tarda ≤ 2 s, incluida la comprobación del usuario en GitHub/GitLab, y no espera al análisis de F1 | `Server-Timing` |
| RNF-BE-11 | Análisis de F1 | Un análisis de 20 repos termina en ≤ 60 s y hace como máximo 150 peticiones a la API externa | Log del análisis con su duración y número de peticiones |
| RNF-BE-12 | Matching | Calcular la puntuación y la explicación de una postulación tarda ≤ 100 ms, sin red ni LLM | Test de rendimiento con datos de ejemplo |
| RNF-BE-13 | Paginación | Ningún listado devuelve más de 50 elementos por respuesta | Tests de los listados |

**Desviación aceptada de RNF-BE-09 (19 de noviembre de 2026).** En producción, el listado público de vacantes tarda unos 358 ms en el p95 y supera el objetivo de 300 ms. El detalle cumple, con un p95 de 298 ms. La causa es la distancia entre FastAPI Cloud y Supabase (us-west-2): cada ida y vuelta a la base cuesta unos 60 ms y el listado necesita cinco. Se prioriza terminar las funcionalidades del MVP y la optimización queda pendiente. El objetivo de 300 ms se mantiene. Medición, motivo y opciones pendientes: `docs/decisions.md` y `specs/001-vacantes/spec.md`, sección 12.

## Disponibilidad y tolerancia a fallos

| ID | Requisito | Criterio medible | Cómo se comprueba |
|---|---|---|---|
| RNF-BE-14 | Respaldo del LLM | Si el LLM falla o no responde en 15 s, se usa `TemplateProvider`. Ningún requisito imprescindible deja de funcionar sin LLM | Tests con un `FakeProvider` que lanza error y otro que supera el tiempo límite |
| RNF-BE-15 | APIs de GitHub y GitLab | Timeout de 10 s por petición. Un fallo deja el análisis en estado `fallido` con su motivo y nunca devuelve `500` al cliente. Las llamadas a GitHub usan un token (5000 peticiones/h, frente a 60 sin token) | Tests con respuestas simuladas: error, timeout y límite agotado |
| RNF-BE-16 | Errores | Ningún error no controlado expone trazas ni detalles internos: el cliente recibe un mensaje genérico y el detalle va al log | Test que provoca una excepción y revisa la respuesta |
| RNF-BE-17 | Salud del servicio | `/health` y `/health/db` responden `200`. `smoke-prod` lo verifica tras cada despliegue | Pipeline de `main` |

## Mantenibilidad y calidad

| ID | Requisito | Criterio medible | Cómo se comprueba |
|---|---|---|---|
| RNF-BE-18 | Estilo | `ruff check` y `ruff format --check` sin errores | CI (`lint`) |
| RNF-BE-19 | Pruebas | Cada RF imprescindible tiene al menos un test de sus criterios de aceptación. Cobertura ≥ 80 % en la lógica de F1, F3 y F6 | CI (`test`) con `pytest-cov` |
| RNF-BE-20 | Determinismo | La detección de habilidades y el matching son funciones puras, que se prueban sin red, sin base de datos y sin LLM | Revisión de código: esos tests no usan mocks de red |
| RNF-BE-21 | Contrato de la API | Todos los endpoints declaran sus modelos de entrada y salida, y `/openapi.json` los describe completos. Un cambio que rompa el contrato necesita la aprobación de los dos en el MR | Los tipos del frontend se generan sin errores desde `/openapi.json` |
| RNF-BE-22 | Errores traducibles | Cada error de la API incluye un código estable en inglés (p. ej. `job_opening_not_found`) además del mensaje, para que el frontend lo traduzca (RNF-FE-01) | Tests de los errores |
| RNF-BE-23 | Migraciones | Todo cambio de esquema va en una migración versionada (Alembic, salvo que se decida otra cosa con el modelo de datos), compatible con la versión anterior y ejecutada por el CI antes del `deploy` | Pipeline de `main` |
| RNF-BE-24 | Dependencias | Versiones fijadas en `uv.lock`; el CI instala con `--locked` | CI |
| RNF-BE-25 | Licencias | Solo dependencias con licencia permisiva (MIT, BSD, Apache 2.0…). Todas están declaradas en `THIRD_PARTY.md` con nombre, versión, propietario y licencia | CI (job de licencias) y revisión del MR |

## Despliegue y operación

| ID | Requisito | Criterio medible | Cómo se comprueba |
|---|---|---|---|
| RNF-BE-26 | Despliegue continuo | Cada merge a `main` con el pipeline en verde se despliega solo en FastAPI Cloud | Operate → Environments en GitLab |
| RNF-BE-27 | Ejecución local (plan B) | `docker compose up` levanta la API y Postgres, y un único comando carga los datos de demo | Prueba en una máquina limpia antes de la entrega |
| RNF-BE-28 | Configuración | Toda la configuración se lee de variables de entorno; el mismo código corre en local, en el CI y en producción | `.env.example` y revisión de código |
| RNF-BE-29 | Logs | Cada petición deja una línea con método, ruta, estado y duración. Nunca se registran contraseñas, tokens, claves ni el email del candidato | Revisión de los logs de FastAPI Cloud tras una prueba de punta a punta |
| RNF-BE-30 | Base de datos activa | El proyecto de Supabase no se pausa durante el evento: hay un ping periódico a `/health/db`, y el estado se revisa antes de la entrega y de la defensa | Checklist de entrega |

## Datos

| ID | Requisito | Criterio medible | Cómo se comprueba |
|---|---|---|---|
| RNF-BE-31 | Datos sintéticos | Solo datos sintéticos o públicos (regla del evento). Las postulaciones de demo usan cuentas de GitHub/GitLab del equipo o creadas para la demo, nunca de terceros | Revisión de los datos semilla |

## Para añadir a `rnf-frontend.md` (Aniel)

- **Página de seguimiento:** `Referrer-Policy: no-referrer`, para que el token no viaje en la cabecera `Referer` al pulsar un enlace a GitHub, y `noindex`, para que ningún buscador la indexe. En Cloudflare Pages se configura con un archivo `_headers` en `public/`.
- **Errores de la API:** se traducen a partir de su código (RNF-BE-22), no mostrando el mensaje tal cual llega.
