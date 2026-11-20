# Requisitos no funcionales — Frontend

Línea base (Lighthouse 13.4.1 sobre `vite preview`, 2026-11-09): Performance 90,
Accessibility 100, Best Practices 100, SEO 82 → 100 tras añadir meta description y robots.txt.
Las auditorías se hacen siempre sobre el build de producción, con el perfil móvil por defecto de Lighthouse.

| ID | Requisito | Criterio medible | Cómo se comprueba |
|---|---|---|---|
| RNF-FE-01 | Idiomas | Toda la interfaz en español e inglés; ningún texto visible fijo en los componentes; cada clave existe en los dos idiomas | Test automático de paridad de claves ES/EN en CI, que falla el pipeline si falta una clave |
| RNF-FE-02 | Calidad del código | `npm run lint` y `npm run build` sin errores ni avisos | Pipeline de CI en verde |
| RNF-FE-03 | Diseño adaptable | Sin scroll horizontal ni elementos solapados a 360, 768 y 1280 px de ancho | Modo dispositivo de DevTools |
| RNF-FE-04 | Rendimiento | Lighthouse Performance ≥ 90 | Lighthouse |
| RNF-FE-05 | Accesibilidad | Lighthouse Accessibility ≥ 95 | Lighthouse |
| RNF-FE-06 | Contraste | ≥ 4.5:1 en texto normal y ≥ 3:1 en texto grande (WCAG 2.1 AA) | Lighthouse y el inspector de contraste de DevTools |
| RNF-FE-07 | Buenas prácticas | Lighthouse Best Practices ≥ 90 | Lighthouse |
| RNF-FE-08 | SEO | Lighthouse SEO ≥ 90 | Lighthouse |
| RNF-FE-09 | Seguridad | Ningún secreto en el frontend: toda variable `VITE_*` se considera pública. Las llamadas a servicios con clave (p. ej. el LLM) pasan por el backend | Revisión de código en cada MR |
| RNF-FE-10 | Seguimiento sin Referer | La página de seguimiento (`/tracking`) se sirve con `Referrer-Policy: no-referrer`, para que nada de la URL viaje en la cabecera `Referer` al pulsar un enlace externo (p. ej. a GitHub). El token ya va en el fragmento, que el navegador nunca envía; esto es una segunda barrera | `frontend/public/_headers` (Cloudflare Pages) y las cabeceras de la respuesta en DevTools |
| RNF-FE-11 | Seguimiento sin indexar | La página de seguimiento se sirve con `X-Robots-Tag: noindex`, para que ningún buscador la indexe si alguien comparte su enlace | `frontend/public/_headers` y las cabeceras de la respuesta en DevTools |