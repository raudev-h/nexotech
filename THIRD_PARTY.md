# Componentes de terceros

Lista de librerías, frameworks, imágenes y recursos de terceros usados en NEXOTECH, según las reglas del AvanCode Challenge 2026.

**Regla del equipo:** antes de añadir una dependencia, revisa su licencia. No se permiten licencias copyleft que obliguen a publicar el código (GPL, AGPL, LGPL en ciertos usos, SSPL). El job `licencias` del CI falla si detecta alguna.

## Backend

Python 3.12. Dependencias directas: `fastapi[standard]` y `asyncpg`; grupo de desarrollo (`dev`): `ruff`, `pytest` y `pip-licenses` (ver `backend/pyproject.toml`); el resto sale de `backend/uv.lock`. Licencias leídas de los metadatos de los paquetes instalados. `certifi` es MPL-2.0 (copyleft débil a nivel de archivo, se usa sin modificar y no obliga a publicar el código propio). Las dependencias `colorama` (solo Windows) y `httpx2-jsfetch` (solo emscripten) están en el lock pero no se instalan en la imagen Linux.

| Componente | Versión | Titular | Licencia | Uso |
|---|---|---|---|---|
| agent-detector | 2.0.0 | Patrick Arminio | MIT | Dependencia transitiva de `fastapi[standard]` |
| annotated-doc | 0.0.5 | Sebastián Ramírez | MIT | Dependencia transitiva de `fastapi[standard]` |
| annotated-types | 0.8.0 | Adrian Garcia Badaracco | MIT | Dependencia transitiva de `fastapi[standard]` |
| anyio | 4.16.0 | Alex Grönholm | MIT | Dependencia transitiva de `fastapi[standard]` |
| asyncpg | 0.32.0 | MagicStack Inc | Apache-2.0 | **Directa.** Driver asíncrono de PostgreSQL |
| certifi | 2026.10.23 | Kenneth Reitz | MPL-2.0 | Dependencia transitiva de `fastapi[standard]` |
| charset-normalizer | 3.5.2 | Ahmed R. TAHRI | MIT | Dependencia transitiva de `fastapi[standard]` |
| click | 8.5.0 | Pallets | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| detect-installer | 0.2.1 | Patrick Arminio | 0BSD | Dependencia transitiva de `fastapi[standard]` |
| dnspython | 2.9.2 | Bob Halley | ISC | Dependencia transitiva de `fastapi[standard]` |
| email-validator | 2.3.0 | Joshua Tauberer | Unlicense | Dependencia transitiva de `fastapi[standard]` |
| fastapi | 0.162.0 | Sebastián Ramírez | MIT | **Directa.** Framework web de la API |
| fastapi-cli | 0.0.32 | Sebastián Ramírez | MIT | Dependencia transitiva de `fastapi[standard]` |
| fastapi-cloud-cli | 0.26.0 | Sebastián Ramírez | MIT | Dependencia transitiva de `fastapi[standard]` |
| fastar | 0.12.0 | Jonathan Ehwald | MIT | Dependencia transitiva de `fastapi[standard]` |
| googleapis-common-protos | 1.76.0 | Google LLC | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| h11 | 0.16.0 | Nathaniel J. Smith | MIT | Dependencia transitiva de `fastapi[standard]` |
| httpcore | 1.0.9 | Encode / Tom Christie | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| httpcore2 | 2.16.0 | Encode / Tom Christie | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| httptools | 0.9.0 | Yury Selivanov | MIT | Dependencia transitiva de `fastapi[standard]` |
| httpx | 0.28.1 | Encode / Tom Christie | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| httpx2 | 2.16.0 | Encode / Tom Christie | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| idna | 3.20 | Kim Davies | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| iniconfig | 2.3.1 | Ronny Pfannschmidt | MIT | **Desarrollo.** Transitiva de pytest. Solo desarrollo/CI (no va en la imagen) |
| Jinja2 | 3.1.6 | Pallets | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| markdown-it-py | 4.2.0 | Chris Sewell | MIT | Dependencia transitiva de `fastapi[standard]` |
| MarkupSafe | 3.0.4 | Pallets | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| mdurl | 0.1.2 | Taneli Hukkinen | MIT | Dependencia transitiva de `fastapi[standard]` |
| opentelemetry-api | 1.45.2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| opentelemetry-exporter-http-transport | 0.66b2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| opentelemetry-exporter-otlp-common | 0.66b2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| opentelemetry-exporter-otlp-proto-common | 1.45.2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| opentelemetry-exporter-otlp-proto-http | 1.45.2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| opentelemetry-proto | 1.45.2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| opentelemetry-sdk | 1.45.2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| opentelemetry-semantic-conventions | 0.66b2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| packaging | 26.3 | Donald Stufft | Apache-2.0 OR BSD-2-Clause | **Desarrollo.** Transitiva de pytest. Solo desarrollo/CI (no va en la imagen) |
| pip-licenses | 5.5.5 | raimon49 | MIT | **Desarrollo.** Revisión de licencias en el CI. Solo desarrollo/CI (no va en la imagen) |
| pluggy | 1.7.0 | Holger Krekel | MIT | **Desarrollo.** Transitiva de pytest. Solo desarrollo/CI (no va en la imagen) |
| prettytable | 3.18.0 | Luke Maurits | BSD-3-Clause | **Desarrollo.** Transitiva de pip-licenses. Solo desarrollo/CI (no va en la imagen) |
| protobuf | 7.36.2 | Google LLC | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| pydantic | 2.14.2 | Pydantic (Samuel Colvin et al.) | MIT | Dependencia transitiva de `fastapi[standard]` |
| pydantic_core | 2.50.2 | Pydantic (Samuel Colvin et al.) | MIT | Dependencia transitiva de `fastapi[standard]` |
| pydantic-extra-types | 2.11.1 | Pydantic (Samuel Colvin et al.) | MIT | Dependencia transitiva de `fastapi[standard]` |
| pydantic-settings | 2.16.2 | Pydantic (Samuel Colvin et al.) | MIT | Dependencia transitiva de `fastapi[standard]` |
| Pygments | 2.21.0 | Georg Brandl | BSD-2-Clause | Dependencia transitiva de `fastapi[standard]` |
| pytest | 9.2.0 | Holger Krekel y colaboradores | MIT | **Desarrollo.** Tests del backend. Solo desarrollo/CI (no va en la imagen) |
| python-dotenv | 1.2.4 | Saurabh Kumar | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| python-multipart | 0.0.33 | Andrew Dunham | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| PyYAML | 6.0.3 | Kirill Simonov | MIT | Dependencia transitiva de `fastapi[standard]` |
| requests | 2.34.2 | Kenneth Reitz | Apache-2.0 | Dependencia transitiva de `fastapi[standard]` |
| rich | 15.0.0 | Will McGugan | MIT | Dependencia transitiva de `fastapi[standard]` |
| rich-toolkit | 0.20.6 | Mantenedores del proyecto | MIT | Dependencia transitiva de `fastapi[standard]` |
| rignore | 0.8.1 | Patrick Arminio | MIT | Dependencia transitiva de `fastapi[standard]` |
| ruff | 0.17.4 | Astral | MIT | **Desarrollo.** Linter y formateador. Solo desarrollo/CI (no va en la imagen) |
| sentry-sdk | 2.73.0 | Sentry | MIT | Dependencia transitiva de `fastapi[standard]` |
| shellingham | 1.5.4 | Tzu-ping Chung | ISC | Dependencia transitiva de `fastapi[standard]` |
| starlette | 1.10.0 | Encode / Tom Christie | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| truststore | 0.10.5 | Seth Michael Larson | MIT | Dependencia transitiva de `fastapi[standard]` |
| typer | 0.27.3 | Sebastián Ramírez | MIT | Dependencia transitiva de `fastapi[standard]` |
| typing_extensions | 4.16.0 | Guido van Rossum | PSF-2.0 | Dependencia transitiva de `fastapi[standard]` |
| typing-inspection | 0.4.5 | Victorien Plot | MIT | Dependencia transitiva de `fastapi[standard]` |
| urllib3 | 2.8.0 | Andrey Petrov | MIT | Dependencia transitiva de `fastapi[standard]` |
| uvicorn | 0.54.0 | Encode / Tom Christie | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| uvloop | 0.23.0 | Yury Selivanov | MIT | Dependencia transitiva de `fastapi[standard]` |
| watchfiles | 1.3.0 | Samuel Colvin | MIT | Dependencia transitiva de `fastapi[standard]` |
| wcwidth | 0.9.4 | Jeff Quast | MIT | **Desarrollo.** Transitiva de prettytable. Solo desarrollo/CI (no va en la imagen) |
| websockets | 17.4 | Aymeric Augustin | BSD-3-Clause | Dependencia transitiva de `fastapi[standard]` |
| uv (solo build, no va en runtime) | 0.13.6 | Astral | MIT OR Apache-2.0 | Gestor de dependencias; versiones fijadas en `backend/uv.lock` |

## Frontend

| Componente | Versión | Titular | Licencia | Uso |
|---|---|---|---|---|
| React | 19.3.1 | Meta Platforms, Inc. | MIT | Producción: biblioteca de interfaz |
| React DOM | 19.3.1 | Meta Platforms, Inc. | MIT | Producción: renderizado de React en el navegador |
| Tailwind CSS | 4.3.5 | Tailwind Labs, Inc. | MIT | Producción: estilos con clases utilitarias |
| @tailwindcss/vite | 4.3.5 | Tailwind Labs, Inc. | MIT | Compilación: plugin de Tailwind para Vite |
| Lightning CSS (transitiva de Tailwind) | 1.33.0 | Devon Govett y colaboradores | MPL-2.0 | Compilación: procesa el CSS. Solo se ejecuta al compilar, no se modifica y no forma parte de `dist/` |
| Vite | 8.3.6 | VoidZero Inc. y colaboradores de Vite | MIT | Desarrollo y compilación: servidor de desarrollo y empaquetado |
| @vitejs/plugin-react | 6.2.1 | VoidZero Inc. y colaboradores de Vite | MIT | Compilación: soporte de React en Vite |
| TypeScript | 6.0.3 | Microsoft Corporation | Apache-2.0 | Desarrollo: tipado estático |
| ESLint | 10.14.0 | OpenJS Foundation y colaboradores | MIT | Desarrollo: análisis estático del código |
| @eslint/js | 10.0.1 | OpenJS Foundation y colaboradores | MIT | Desarrollo: reglas base de ESLint |
| typescript-eslint | 8.72.1 | Colaboradores de typescript-eslint | MIT | Desarrollo: ESLint para TypeScript |
| eslint-plugin-react-hooks | 7.1.1 | Meta Platforms, Inc. | MIT | Desarrollo: reglas de los hooks de React |
| eslint-plugin-react-refresh | 0.5.7 | Arnaud Barré | MIT | Desarrollo: reglas para la recarga en caliente |
| globals | 17.14.0 | Sindre Sorhus | MIT | Desarrollo: variables globales para ESLint |
| @types/react | 19.3.0 | Colaboradores de DefinitelyTyped | MIT | Desarrollo: tipos de React |
| @types/react-dom | 19.3.0 | Colaboradores de DefinitelyTyped | MIT | Desarrollo: tipos de React DOM |
| @types/node | 24.19.2 | Colaboradores de DefinitelyTyped | MIT | Desarrollo: tipos de Node.js |

## Infraestructura e imágenes Docker

| Componente | Versión | Titular | Licencia | Uso |
|---|---|---|---|---|
| python:3.12-slim | 3.12 | Python Software Foundation / Docker Official Images | PSF-2.0 (Python); paquetes Debian con licencias propias | Imagen base del backend (`backend/Dockerfile`) |
| postgres:17 | 17 | PostgreSQL Global Development Group / Docker Official Images | PostgreSQL License (permisiva); paquetes Debian con licencias propias | Base de datos (`docker-compose.yml`, servicio `db`) |
| ghcr.io/astral-sh/uv | 0.13.6 | Astral | MIT OR Apache-2.0 | Se copia solo el binario `uv` en la etapa de build |

## Recursos (fuentes, íconos, imágenes)

| Recurso | Titular | Licencia | Uso |
|---|---|---|---|
| | | | |

## Herramientas de IA utilizadas

| Herramienta | Proveedor | Uso en el proyecto |
|---|---|---|
| Claude Code | Anthropic | Generación de código a partir de especificaciones (spec-driven development); participa en la creación de los commits |
| <!-- otras --> | | |

## Código propio creado antes del evento

<!-- Declarar aquí cualquier código, plantilla o spec reutilizada de proyectos anteriores. Si no se declara, queda incluido en la cesión de derechos. -->

Ninguno hasta la fecha.
