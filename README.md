# NEXOTECH

> Módulo de reclutamiento y gestión del talento, con una landing para captar candidatos.
> Proyecto presentado en el **AvanCode Challenge 2026** (Avangenio · Yarey Tech).

## Descripción

<!-- TODO: 2-3 frases sobre el problema y la solución. Completar cuando la spec esté cerrada. -->

NEXOTECH centraliza el proceso de reclutamiento: publicación de vacantes, recepción y filtrado de candidatos, seguimiento del proceso de selección y gestión de perfiles, junto con una landing moderna para atraer talento.

## Objetivos

<!-- TODO: concretar con métricas cuando se cierre el alcance del MVP. -->

- Reducir el tiempo que dedica un reclutador a filtrar candidatos.
- Dar visibilidad de todo el proceso de selección en un solo lugar.
- Ofrecer a los candidatos una experiencia de postulación clara y moderna.

## Equipo

| Nombre | Rol |
|---|---|
| Raúl Alberto Hechavarria Mantilla | <!-- TODO --> |
| Aniel Varela Hernández | <!-- TODO --> |

## Stack

<!-- TODO: confirmar al cerrar la arquitectura. -->

- **Backend:** Python + FastAPI
- **Base de datos:** PostgreSQL
- **Frontend:** React
- **Infraestructura:** Docker Compose, GitLab CI

## Estructura del repositorio

```
.
├── backend/          # API (FastAPI)
├── frontend/         # Landing + panel del reclutador (React)
├── specs/            # Especificaciones (spec-driven development)
├── docker-compose.yml
├── THIRD_PARTY.md    # Componentes de terceros y licencias
└── .gitlab-ci.yml
```

## Configuración y uso

### Requisitos

- Docker y Docker Compose

### Levantar el proyecto

```bash
git clone git@gitlab.avancode.yareytech.com:avancodechallange-2026/nexotech-17dd4586.git
cd nexotech-17dd4586
cp .env.example .env
docker compose up --build
```

<!-- TODO: URLs locales (API, docs, frontend) y credenciales de prueba sintéticas. -->

### Datos de prueba

Todos los datos de prueba son **sintéticos**. No se usan datos reales de personas.

<!-- TODO: comando para cargar los datos semilla. -->

## Componentes de terceros

Consulta [THIRD_PARTY.md](THIRD_PARTY.md): componentes usados con su versión, titular y licencia, herramientas de IA empleadas y declaración de código previo al evento.

## Información adicional

<!-- TODO: enlace a la demo, capturas, decisiones de diseño relevantes. -->
