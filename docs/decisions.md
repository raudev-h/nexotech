# Decisiones técnicas

Registro de las decisiones técnicas del proyecto. Una entrada por decisión: fecha, qué se decidió y por qué. Las más recientes van al final.

| Fecha | Decisión | Motivo |
|---|---|---|
| 2026-11-02 | Trabajar solo en el repo de GitLab del evento, sin espejo en GitHub. | Los organizadores ven el repo y su historial durante el evento; mantener dos repos duplica trabajo y añade riesgo de desincronización. |
| 2026-11-02 | FastAPI como framework del backend. | Es la tecnología que mejor domina el equipo, lo que reduce el riesgo en un plazo de tres semanas. |
| 2026-11-04 | Runners propios con executor Docker, uno en el equipo de Raúl y otro en el de Aniel. | La instancia de GitLab no ofrece runners de instancia ni de grupo. Con dos runners, el CI funciona mientras cualquiera de los dos equipos esté encendido. |
| 2026-11-04 | El runner corre como contenedor (`gitlab/gitlab-runner:alpine-v19.5.2`). | No requiere instalar nada en el sistema y funciona igual con Docker Desktop en Linux, Windows o macOS. La variante Alpine pesa mucho menos, algo importante con nuestra conexión. |
| 2026-11-04 | Helper del runner desde Docker Hub (`gitlab/gitlab-runner-helper`) en lugar de `registry.gitlab.com`. | La descarga desde `registry.gitlab.com` se quedaba colgada desde Cuba; Docker Hub sí responde. |
| 2026-11-04 | `pull_policy = ["if-not-present"]` en los runners. | Reutiliza las imágenes ya descargadas en lugar de bajarlas en cada job. Con nuestra conexión, los jobs pasan de minutos a segundos. |
| 2026-11-16 | La entidad vacante se llama `job_opening` (`JobOpening`) y el nivel intermedio `semi_senior`, en código, tablas, rutas y códigos de error. | Es lo que ya usaban las tablas, los modelos y las migraciones de `main`; cambiar a `job_posting` y `mid` habría exigido renombrar el esquema. Se corrigió el glosario de la constitución. |
| 2026-11-16 | Sesiones de reclutador con token opaco de 256 bits; en la base solo se guarda su SHA-256 (tabla `recruiter_sessions`). | La spec exige que el logout invalide el token en el servidor, así que cada petición consulta la base de todos modos. Frente a JWT, no añade dependencias ni un secreto de firma que custodiar. |
| 2026-11-16 | Contraseñas con `argon2-cffi` (Argon2id) y emails con `EmailStr` (`pydantic[email]`). | La tabla `recruiters` solo admite hashes Argon2id o bcrypt y la biblioteca estándar no implementa ninguno; validar emails a mano es frágil. |
| 2026-11-16 | API versionada con el prefijo `/v1`; `/health` queda sin prefijo. | El proxy de Vite quita `/api`, así que el frontend llama a `/api/v1/…`. `smoke` y `smoke-prod` siguen llamando a `/health`. |
| 2026-11-16 | Backend por capas: router → service → repository → model, con `AppException` como base de todos los errores y un solo manejador global. | Las reglas de negocio se prueban sin HTTP y el formato de los errores vive en un único sitio. |
| 2026-11-16 | Los tests del backend corren contra Postgres real (`TEST_DATABASE_URL`, base con sufijo `_test`) y el job `backend-test` del CI levanta `postgres:17`. | Las reglas que dependen de la base (`CHECK`, FK, bloqueos de fila) no se pueden probar con mocks. El runner ya tiene la imagen por el job de migraciones, así que no hay descarga nueva. |
| 2026-11-17 | Límite de intentos de login en memoria, por proceso. | Suficiente para el MVP. Riesgo pendiente de verificar en producción: detrás del proxy de FastAPI Cloud la IP del cliente puede ser la del proxy (`FORWARDED_ALLOW_IPS`). |
