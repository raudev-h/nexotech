# Lista de comprobación de la entrega y la demo

Lo que se comprueba a mano antes de la entrega, de la defensa y de cada ensayo de la demo, porque el pipeline no lo detecta. Cada punto dice de dónde sale. Al cerrar una spec, se añaden aquí sus comprobaciones.

## Infraestructura

- [ ] El proyecto de Supabase está activo y `/health/db` responde `200` (RNF-BE-30).
- [ ] `GITHUB_TOKEN` está configurado en FastAPI Cloud: `smoke-prod` no lo detecta (spec 002 §6.6).

## Demo de F1 (spec 003 §15)

- [ ] Queda cuota de GitHub de sobra: `GET /rate_limit` con el token muestra muchas más peticiones que la reserva (`GITHUB_RATE_LIMIT_RESERVE`, por defecto 1000).
- [ ] Las cuentas del equipo tienen fijados en su perfil de GitHub los repos que se quieren enseñar.
- [ ] El seed de demo está cargado, y las postulaciones del seed están analizadas y la de Aniel verificada con el flujo real. Es el plan B si el análisis en vivo falla.
- [ ] Los enlaces de seguimiento que mostró el seed están guardados, en especial el del candidato que se descarta en el paso 6.
- [ ] En el ensayo se midió cuánto tarda GitHub en reflejar un cambio de la bio; en la demo se espera ese tiempo antes de pulsar "verificar".
