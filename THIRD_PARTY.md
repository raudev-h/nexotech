# Componentes de terceros

Lista de librerías, frameworks, imágenes y recursos de terceros usados en NEXOTECH, según las reglas del AvanCode Challenge 2026.

**Regla del equipo:** antes de añadir una dependencia, revisa su licencia. No se permiten licencias copyleft que obliguen a publicar el código (GPL, AGPL, LGPL en ciertos usos, SSPL). El job `licencias` del CI falla si detecta alguna.

## Backend

Python 3.12. Dependencias directas: `fastapi`, `uvicorn[standard]` y `asyncpg`; grupo de desarrollo (`dev`): `httpx`, `ruff`, `pytest` y `pip-licenses` (ver `backend/pyproject.toml`); el resto sale de `backend/uv.lock`. Versiones y licencias obtenidas con `uv run pip-licenses --format=markdown --with-urls` (en `backend/`); las de `pip-licenses` y sus dependencias (`prettytable`, `wcwidth`), que la herramienta se excluye a sí misma, con `--with-system`. La separación entre ejecución y desarrollo sale de `uv export --no-dev` y `uv export --only-dev`. Ninguna es GPL, AGPL ni LGPL. `certifi` es MPL-2.0 (copyleft débil a nivel de archivo, se usa sin modificar y no obliga a publicar el código propio); solo se usa en los tests. `colorama` (solo Windows, transitiva de pytest) está en el lock pero no se instala en Linux.

### Dependencias de ejecución

Se instalan en la imagen de la API (`uv sync --locked --no-dev`).

| Componente | Versión | Titular | Licencia | Uso |
|---|---|---|---|---|
| annotated-doc | 0.0.5 | Sebastián Ramírez | MIT | Transitiva de `fastapi` |
| annotated-types | 0.8.0 | Adrian Garcia Badaracco | MIT | Transitiva de `fastapi` (vía pydantic) |
| anyio | 4.16.0 | Alex Grönholm | MIT | Transitiva de `fastapi` (vía starlette) y de `uvicorn[standard]` (vía watchfiles) |
| asyncpg | 0.32.0 | MagicStack Inc | Apache-2.0 | **Directa.** Driver asíncrono de PostgreSQL |
| click | 8.5.1 | Pallets | BSD-3-Clause | Transitiva de `uvicorn[standard]` |
| fastapi | 0.162.0 | Sebastián Ramírez | MIT | **Directa.** Framework web de la API |
| h11 | 0.16.0 | Nathaniel J. Smith | MIT | Transitiva de `uvicorn[standard]` |
| httptools | 0.9.0 | Yury Selivanov | MIT | Transitiva de `uvicorn[standard]` |
| idna | 3.20 | Kim Davies | BSD-3-Clause | Transitiva de `fastapi` y `uvicorn[standard]` (vía anyio) |
| opentelemetry-api | 1.45.2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Transitiva de `fastapi` |
| pydantic | 2.14.3 | Pydantic (Samuel Colvin et al.) | MIT | Transitiva de `fastapi` |
| pydantic_core | 2.50.4 | Pydantic (Samuel Colvin et al.) | MIT | Transitiva de `fastapi` (vía pydantic) |
| python-dotenv | 1.2.4 | Saurabh Kumar | BSD-3-Clause | Transitiva de `uvicorn[standard]` |
| PyYAML | 6.0.3 | Kirill Simonov | MIT | Transitiva de `uvicorn[standard]` |
| starlette | 1.10.0 | Encode / Tom Christie | BSD-3-Clause | Transitiva de `fastapi` |
| typing_extensions | 4.16.0 | Guido van Rossum | PSF-2.0 | Transitiva de `fastapi` |
| typing-inspection | 0.4.5 | Victorien Plot | MIT | Transitiva de `fastapi` |
| uvicorn | 0.54.0 | Encode / Tom Christie | BSD-3-Clause | **Directa** (`uvicorn[standard]`). Servidor ASGI que ejecuta la API |
| uvloop | 0.23.0 | Yury Selivanov | MIT OR Apache-2.0 | Transitiva de `uvicorn[standard]` (no se instala en Windows) |
| watchfiles | 1.3.0 | Samuel Colvin | MIT | Transitiva de `uvicorn[standard]` (recarga con `--reload` en desarrollo) |
| websockets | 17.4 | Aymeric Augustin | BSD-3-Clause | Transitiva de `uvicorn[standard]` |

### Dependencias de desarrollo

Grupo `dev` de `backend/pyproject.toml` y sus transitivas. Solo se usan en local y en el CI; no van en la imagen.

| Componente | Versión | Titular | Licencia | Uso |
|---|---|---|---|---|
| certifi | 2026.10.23 | Kenneth Reitz | MPL-2.0 | Transitiva de httpx |
| httpcore | 1.0.9 | Encode / Tom Christie | BSD-3-Clause | Transitiva de httpx |
| httpx | 0.28.1 | Encode / Tom Christie | BSD-3-Clause | Cliente HTTP que necesita el `TestClient` de FastAPI en los tests |
| iniconfig | 2.3.1 | Ronny Pfannschmidt | MIT | Transitiva de pytest |
| packaging | 26.3 | Donald Stufft | Apache-2.0 OR BSD-2-Clause | Transitiva de pytest |
| pip-licenses | 5.5.5 | raimon49 | MIT | Revisión de licencias en el CI |
| pluggy | 1.7.0 | Holger Krekel | MIT | Transitiva de pytest |
| prettytable | 3.18.0 | Luke Maurits | BSD-3-Clause | Transitiva de pip-licenses |
| Pygments | 2.21.0 | Georg Brandl | BSD-2-Clause | Transitiva de pytest |
| pytest | 9.2.0 | Holger Krekel y colaboradores | MIT | Tests del backend |
| ruff | 0.17.4 | Astral | MIT | Linter y formateador |
| wcwidth | 0.9.4 | Jeff Quast | MIT | Transitiva de prettytable |
| uv | 0.13.6 | Astral | MIT OR Apache-2.0 | Gestor de dependencias: `uv sync` en la etapa `builder` de la imagen y en el CI. No va en la imagen final; versiones fijadas en `backend/uv.lock` |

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

## Sistema base de las imágenes Docker

Las imágenes base utilizadas son las oficiales y se usan sin modificar. Su software principal tiene licencia permisiva. Como cualquier distribución Linux, incluyen utilidades del sistema operativo con licencias copyleft (por ejemplo, BusyBox en Alpine o bash y coreutils en Debian, bajo GPL-2.0/GPL-3.0). Estas utilidades son programas independientes: el código de NEXOTECH no las importa, no las enlaza ni las modifica, por lo que su licencia no se extiende a nuestro código (agregación de obras independientes). El código fuente de esos paquetes lo publican Debian y Alpine en sus repositorios oficiales.

| Imagen | Software principal | Licencia principal | Uso en el proyecto |
|---|---|---|---|
| python:3.12-slim (Debian trixie) | Python | PSF-2.0 | Base de la imagen de la API |
| postgres:17 (Debian) | PostgreSQL | PostgreSQL License | Servicio de base de datos, sin modificar |
| ghcr.io/astral-sh/uv:0.13.6 | uv | MIT / Apache-2.0 | Solo build: `backend/Dockerfile` copia el binario `uv` en la etapa `builder`; no llega a la imagen final |
| ghcr.io/astral-sh/uv:0.13.6-python3.12-trixie-slim | uv | MIT / Apache-2.0 | Solo CI (lint, licencias, tests) |
| docker:27-cli (Alpine) | Docker CLI | Apache-2.0 | Solo CI (smoke test y publicación) |
| alpine:3.20 | Alpine Linux | Varias (BusyBox GPL-2.0) | Solo CI (job de documentación) |

La verificación automática de licencias del pipeline (`pip-licenses`, `license-checker`) se aplica a las dependencias del código, que son las que se integran en el producto.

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
