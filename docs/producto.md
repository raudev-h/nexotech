# Producto — MVP de NEXOTECH

Versión 0.3 · 14 de noviembre de 2026 · Raúl y Aniel

Ruta en el repo: `docs/producto.md`

Este documento es la visión común del MVP: contexto, actores, recorrido de la demo, alcance y mapa de features. El detalle de cada feature vive en su carpeta de `specs/`. Cuando se escribe la spec de una feature, sus requisitos pasan a la `spec.md` de esa feature, para que cada requisito esté en un solo sitio.

## 1. Contexto

NEXOTECH es el módulo de reclutamiento técnico de Avangenio y Yarey Tech, con su landing pública.

Tesis: **contratar por evidencia, no por CV.**

No hay un cliente al que entrevistar. Los requisitos se derivan de tres fuentes:

1. Cómo contrata una empresa de software como Yarey: vacantes técnicas con stack y nivel.

2. Las reglas del AvanCode Challenge: solo datos sintéticos o públicos, IA declarada y producto desplegado.

3. El recorrido de la demo (sección 3). Si un requisito no aparece en la demo, no entra en el MVP.

El MVP tiene tres funcionalidades diferenciadoras sobre una base mínima de ATS:

| Código | Funcionalidad | Qué resuelve |

|---|---|---|

| **F1** | Perfil verificado desde GitHub | El CV dice "sé FastAPI"; el perfil lo demuestra con enlaces al código |

| **F3** | Matching explicable | El reclutador ve por qué encaja cada candidato y qué le falta, no un porcentaje opaco |

| **F6** | Retroalimentación al descartado | Cero *ghosting*: el descartado se va con brechas concretas y una ruta de aprendizaje |

El mini-reto técnico (**F2**) queda fuera hasta que F1, F3 y F6 estén terminadas.

**Candidatos sin código público.** Muchos desarrolladores tienen todo su código en repos privados de su empresa. NEXOTECH no los deja fuera: pueden declarar habilidades del catálogo, que cuentan en el matching con menos peso que las verificadas. La puntuación ordena, pero no decide: el proceso sigue teniendo etapas y personas que deciden. F2, el mini-reto, es la vía para que estos candidatos generen evidencia.

**Principio de diseño:** el núcleo de F1, F3 y F6 es determinista. El LLM solo redacta texto a partir de datos ya calculados y siempre tiene un respaldo de plantilla. Si el LLM falla, el producto sigue funcionando (constitución, principio III).

**Idiomas:** toda la interfaz está disponible en español e inglés desde la primera feature (constitución, principio IX).

## 2. Actores

| Actor | Quién es | Cómo accede |

|---|---|---|

| Visitante | Cualquier persona que entra en la landing | Sin cuenta |

| Candidato | Visitante que se postula a una vacante | Sin cuenta. Usa un enlace privado de seguimiento |

| Reclutador | Personal de Avangenio/Yarey | Email y contraseña. El equipo crea las cuentas; no hay registro público |

## 3. Recorrido de la demo

1. La reclutadora inicia sesión y publica la vacante "Backend Python semi-senior": FastAPI y PostgreSQL obligatorios, Docker deseable.

2. La vacante aparece en la landing.

3. Una candidata se postula con su usuario de GitHub, añade a su bio el código que le muestra la confirmación y verifica que la cuenta es suya.

4. El sistema analiza sus repos públicos y construye su perfil verificado: cada habilidad enlaza a su prueba.

5. La reclutadora ve las postulaciones ordenadas por encaje y, en cada una, qué requisitos cumple, con qué evidencia y qué falta. Pasa a la candidata a entrevista (la puntuación ordena, pero decide ella) y filtra la lista para ver solo las postulaciones en entrevista.

6. Descarta a otro candidato. El sistema propone una retroalimentación con ruta de aprendizaje; ella la revisa y la publica. Si no la publica en N días, el panel marca el descarte como pendiente; nunca se publica sola.

7. El candidato descartado abre su enlace de seguimiento y lee la retroalimentación.

## 4. Alcance

El MVP incluye:

- La base mínima de ATS: vacantes y postulaciones, con landing pública, panel de reclutador y cuentas creadas por el equipo.
- **F1** · Perfil verificado desde GitHub.
- **F3** · Matching explicable.
- **F6** · Retroalimentación al candidato descartado.
- La interfaz bilingüe en español e inglés.

Los requisitos concretos de cada feature viven en su `spec.md`. Este documento no los duplica.

## 5. Fuera del alcance

- **F2** · Mini-reto técnico, hasta que F1, F3 y F6 estén terminadas.
- El registro público de reclutadores y la recuperación de contraseña.
- Las cuentas de GitLab en la postulación y en el perfil verificado (decisión del 23 nov; `specs/000-mvp/rf.md` §10).
- Cualquier requisito que no aparezca en el recorrido de la demo.
- Las extensiones "preparadas" para el futuro (abstracciones, flags o tablas) que nadie pidió (constitución, principio II).