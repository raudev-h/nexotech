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