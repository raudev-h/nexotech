# Componentes de terceros

Lista de librerías, frameworks, imágenes y recursos de terceros usados en NEXOTECH, según las reglas del AvanCode Challenge 2026.

**Regla del equipo:** antes de añadir una dependencia, revisa su licencia. No se permiten licencias copyleft que obliguen a publicar el código (GPL, AGPL, LGPL en ciertos usos, SSPL). El job `licencias` del CI falla si detecta alguna.

## Backend

Python 3.12 (fijado en `backend/.python-version`). Dependencias directas: `fastapi`, `fastapi-cli`, `httpx`, `uvicorn[standard]`, `asyncpg`, `sqlalchemy[asyncio]`, `alembic`, `argon2-cffi` y `pydantic[email]`; grupo de desarrollo (`dev`): `fastapi-cloud-cli`, `ruff`, `pytest`, `pytest-xdist` y `pip-licenses` (ver `backend/pyproject.toml`); el resto sale de `backend/uv.lock`.

**Origen de los datos.** Versiones, titulares y licencias obtenidos con `uv run pip-licenses --with-system --with-authors` (en `backend/`), la misma herramienta del job `backend-licencias`; `--with-system` incluye `pip-licenses` y sus dependencias, que la herramienta se excluye a sí misma. Cuando el paquete no declara autor se toma el campo `Maintainer` (`click`, `MarkupSafe`) o el aviso de copyright de su archivo `LICENSE` (`rich-toolkit`). La separación entre ejecución y desarrollo sale de `uv export --no-dev` y `uv export --only-dev`, y quién trae cada transitiva, de `uv tree`.

**Licencias no permisivas.** Ninguna dependencia es GPL, AGPL ni LGPL. La única que no es permisiva es `certifi` (**MPL-2.0**, copyleft débil a nivel de archivo): se usa sin modificar, no obliga a publicar el código propio y **sí va en la imagen de la API** (la trae `httpx`); la constitución 0.4 (principio X) acepta MPL-2.0 para componentes sin modificar. El resto de las dependencias de ejecución tiene licencia permisiva.

### Dependencias de ejecución

Se instalan en la imagen de la API (`uv sync --locked --no-dev`) y son las que usa FastAPI Cloud para ejecutar la aplicación con `fastapi run`.

| Componente | Versión | Titular | Licencia | Uso |
|---|---|---|---|---|
| alembic | 1.20.1 | Mike Bayer | MIT | **Directa.** Migraciones del esquema de la base de datos |
| annotated-doc | 0.0.5 | Sebastián Ramírez | MIT | Transitiva de `fastapi` y de `fastapi-cli` (vía typer) |
| annotated-types | 0.8.0 | Adrian Garcia Badaracco | MIT | Transitiva de `fastapi` (vía pydantic) |
| anyio | 4.16.0 | Alex Grönholm | MIT | Transitiva de `fastapi` (vía starlette) y de `uvicorn[standard]` (vía watchfiles) |
| argon2-cffi | 25.1.0 | Hynek Schlawack | MIT | **Directa.** Hash de contraseñas de los reclutadores con Argon2id (RNF-BE-03) |
| argon2-cffi-bindings | 26.2.0 | Hynek Schlawack | MIT | Transitiva de `argon2-cffi` (enlace con la implementación en C de Argon2) |
| asyncpg | 0.32.0 | MagicStack Inc | Apache-2.0 | **Directa.** Driver asíncrono de PostgreSQL |
| cffi | 2.1.1 | Armin Rigo, Maciej Fijalkowski | MIT-0 | Transitiva de `argon2-cffi` (vía argon2-cffi-bindings) |
| certifi | 2026.10.23 | Kenneth Reitz | ⚠️ MPL-2.0 (copyleft débil) | Transitiva de `httpx` (certificados raíz para las conexiones HTTPS); también la usan los tests y `fastapi-cloud-cli`. Se usa sin modificar |
| click | 8.5.1 | Pallets | BSD-3-Clause | Transitiva de `uvicorn[standard]` y de `fastapi-cli` (vía rich-toolkit) |
| colorama | 0.4.6 | Jonathan Hartley | BSD (según PyPI) | Transitiva de `click`, **solo en Windows**: está en el lock pero no se instala en Linux ni en la imagen |
| dnspython | 2.9.2 | Bob Halley | ISC | Transitiva de `pydantic[email]` (vía email-validator) |
| email-validator | 2.3.0 | Joshua Tauberer | Unlicense (dominio público) | **Directa** (`pydantic[email]`). Validación de emails con `EmailStr` en el login y el script de cuentas |
| fastapi | 0.162.0 | Sebastián Ramírez | MIT | **Directa.** Framework web de la API |
| fastapi-cli | 0.0.32 | Sebastián Ramírez | MIT | **Directa.** Comando `fastapi run` con el que arrancan la imagen y FastAPI Cloud |
| greenlet | 3.5.6 | Alexey Borzenkov | MIT AND PSF-2.0 | Transitiva de `sqlalchemy[asyncio]` (puente entre la API asíncrona y el núcleo síncrono de SQLAlchemy) |
| h11 | 0.16.0 | Nathaniel J. Smith | MIT | Transitiva de `uvicorn[standard]` |
| httptools | 0.9.0 | Yury Selivanov | MIT | Transitiva de `uvicorn[standard]` |
| httpcore | 1.0.9 | Tom Christie | BSD-3-Clause | Transitiva de `httpx` |
| httpx | 0.28.1 | Tom Christie | BSD-3-Clause | **Directa.** Cliente HTTP para comprobar usuarios en GitHub (spec 002); también lo usan los tests (`TestClient` de FastAPI) y `fastapi-cloud-cli` |
| idna | 3.20 | Kim Davies | BSD-3-Clause | Transitiva de `fastapi` (vía anyio) y de `pydantic[email]` (vía email-validator) |
| Mako | 1.4.3 | Mike Bayer | MIT | Transitiva de `alembic` (plantillas de los scripts de migración) |
| markdown-it-py | 4.2.0 | Chris Sewell | MIT | Transitiva de `fastapi-cli` (vía rich) |
| MarkupSafe | 3.0.4 | Pallets | BSD-3-Clause | Transitiva de `alembic` (vía Mako) |
| mdurl | 0.1.2 | Taneli Hukkinen | MIT | Transitiva de `fastapi-cli` (vía markdown-it-py) |
| opentelemetry-api | 1.45.2 | OpenTelemetry Authors (CNCF) | Apache-2.0 | Transitiva de `fastapi` |
| pycparser | 3.12 | Eli Bendersky | BSD-3-Clause | Transitiva de `argon2-cffi` (vía cffi) |
| pydantic | 2.14.3 | Samuel Colvin, Eric Jolibois y colaboradores | MIT | **Directa** (`pydantic[email]`) y transitiva de `fastapi` |
| pydantic_core | 2.50.4 | Samuel Colvin, Adrian Garcia Badaracco y colaboradores | MIT | Transitiva de `fastapi` (vía pydantic) |
| Pygments | 2.21.0 | Georg Brandl | BSD-2-Clause | Transitiva de `fastapi-cli` (vía rich); también la usa pytest |
| python-dotenv | 1.2.4 | Saurabh Kumar | BSD-3-Clause | Transitiva de `uvicorn[standard]` |
| PyYAML | 6.0.3 | Kirill Simonov | MIT | Transitiva de `uvicorn[standard]` |
| rich | 15.0.0 | Will McGugan | MIT | Transitiva de `fastapi-cli` (vía typer y rich-toolkit) |
| rich-toolkit | 0.20.6 | Patrick Arminio | MIT | Transitiva de `fastapi-cli` |
| shellingham | 1.5.4 | Tzu-ping Chung | ISC | Transitiva de `fastapi-cli` (vía typer) |
| SQLAlchemy | 2.1.8 | Mike Bayer | MIT | **Directa** (`sqlalchemy[asyncio]`). ORM y capa de acceso a la base de datos sobre `asyncpg` |
| starlette | 1.10.0 | Tom Christie | BSD-3-Clause | Transitiva de `fastapi` |
| typer | 0.28.0 | Sebastián Ramírez | MIT | Transitiva de `fastapi-cli` |
| typing_extensions | 4.16.0 | Guido van Rossum, Jukka Lehtosalo, Łukasz Langa y otros | PSF-2.0 | Transitiva de `fastapi`; también de `sqlalchemy` y `alembic` |
| typing-inspection | 0.4.5 | Victorien Plot | MIT | Transitiva de `fastapi` |
| uvicorn | 0.54.0 | Tom Christie | BSD-3-Clause | **Directa** (`uvicorn[standard]`). Servidor ASGI; también lo usa `fastapi-cli` |
| uvloop | 0.23.0 | Yury Selivanov | MIT OR Apache-2.0 | Transitiva de `uvicorn[standard]` (no se instala en Windows) |
| watchfiles | 1.3.0 | Samuel Colvin | MIT | Transitiva de `uvicorn[standard]` (recarga con `--reload` en desarrollo) |
| websockets | 17.4 | Aymeric Augustin | BSD-3-Clause | Transitiva de `uvicorn[standard]` |

### Dependencias de desarrollo

Grupo `dev` de `backend/pyproject.toml` y sus transitivas, salvo las de despliegue (tabla siguiente). Solo se usan en local y en el CI; no van en la imagen.

| Componente | Versión | Titular | Licencia | Uso |
|---|---|---|---|---|
| execnet | 2.1.2 | Holger Krekel y colaboradores | MIT | Transitiva de pytest-xdist |
| iniconfig | 2.3.1 | Ronny Pfannschmidt, Holger Krekel | MIT | Transitiva de pytest |
| packaging | 26.3 | Donald Stufft | Apache-2.0 OR BSD-2-Clause | Transitiva de pytest |
| pip-licenses | 5.5.5 | raimon49 | MIT | Revisión de licencias en el CI |
| pluggy | 1.7.0 | Holger Krekel | MIT | Transitiva de pytest |
| prettytable | 3.18.0 | Luke Maurits | BSD-3-Clause | Transitiva de pip-licenses |
| pytest | 9.2.0 | Holger Krekel y colaboradores | MIT | Tests del backend |
| pytest-xdist | 3.8.0 | Holger Krekel y colaboradores | MIT | **Directa** (`dev`). Ejecuta los tests del backend en paralelo (`pytest -n`) |
| ruff | 0.17.4 | Astral Software Inc. | MIT | Linter y formateador |
| wcwidth | 0.9.4 | Jeff Quast | MIT | Transitiva de prettytable |
| uv | 0.13.6 | Astral | MIT OR Apache-2.0 | Gestor de dependencias: `uv sync` en la etapa `builder` de la imagen y en el CI. No va en la imagen final; versiones fijadas en `backend/uv.lock` |

### Herramientas de despliegue

`fastapi-cloud-cli` está en el grupo `dev`: solo se usa en local para ejecutar `fastapi deploy`. Ni ella ni sus dependencias exclusivas van en la imagen ni en la aplicación desplegada.

| Componente | Versión | Titular | Licencia | Uso |
|---|---|---|---|---|
| fastapi-cloud-cli | 0.26.0 | Patrick Arminio (FastAPI Labs) | MIT | **Directa** (`dev`). Comando `fastapi deploy` para subir la API a FastAPI Cloud |
| agent-detector | 2.0.0 | Patrick Arminio | MIT | Transitiva de fastapi-cloud-cli |
| detect-installer | 0.2.1 | Patrick Arminio | 0BSD | Transitiva de fastapi-cloud-cli |
| fastar | 0.12.0 | Jonathan Ehwald | MIT | Transitiva de fastapi-cloud-cli (empaqueta el código a subir) |
| rignore | 0.8.1 | Patrick Arminio | MIT | Transitiva de fastapi-cloud-cli (decide qué archivos se suben) |
| sentry-sdk | 2.74.0 | Sentry Team and Contributors | MIT | Transitiva de fastapi-cloud-cli (telemetría de errores del propio CLI) |
| urllib3 | 2.8.0 | Andrey Petrov | MIT | Transitiva de fastapi-cloud-cli (vía sentry-sdk) |

`fastapi-cloud-cli` también usa `httpx`, `certifi`, `typer`, `rich-toolkit`, `uvicorn[standard]` y `email-validator`, ya listadas arriba.

### Servicios externos

Servicios de terceros que se usan como plataforma, no como código integrado en el proyecto. No se distribuye su software; su uso se rige por los términos de servicio de cada proveedor.

| Servicio | Titular | Condiciones | Uso en el proyecto |
|---|---|---|---|
| FastAPI Cloud | FastAPI Labs | Términos de servicio del proveedor | Alojamiento y ejecución de la API (`fastapi deploy`) |
| Supabase | Supabase Inc. | Términos de servicio del proveedor | Base de datos PostgreSQL gestionada en producción |
| DeepSeek API | Hangzhou DeepSeek Artificial Intelligence Co., Ltd. | Términos de servicio del proveedor | Redacta la prosa del borrador de retroalimentación (F6) a través de su API compatible con la de OpenAI. No recibe datos personales; sin clave o si falla, se usa la plantilla propia |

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
| Vitest | 3.2.7 | VoidZero Inc. y colaboradores de Vitest | MIT | Desarrollo: ejecutor de tests |
| jsdom | 25.0.1 | Colaboradores de jsdom | MIT | Desarrollo: DOM para tests |
| @testing-library/react | 16.3.3 | Colaboradores de Testing Library | MIT | Desarrollo: renderizado de componentes en tests |
| @testing-library/dom | 10.4.2 | Colaboradores de Testing Library | MIT | Desarrollo: consultas DOM en tests |
| @testing-library/user-event | 14.6.10 | Colaboradores de Testing Library | MIT | Desarrollo: interacción de usuario en tests |
| @testing-library/jest-dom | 6.9.1 | Colaboradores de Testing Library | MIT | Desarrollo: matchers de DOM en tests |
| msw | 2.15.0 | Artem Zakharchenko y colaboradores de MSW | MIT | Desarrollo: mocks de red para tests |
| openapi-typescript | 7.13.0 | Drew Powers y colaboradores | MIT | Desarrollo: genera tipos desde el contrato OpenAPI |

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
