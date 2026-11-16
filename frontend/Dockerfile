# ============ Etapa 1: compilar con Node ============
FROM node:24.22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
# Falla aquí (y no se cachea la capa) si npm omitió en silencio el binding
# nativo de rolldown, que es una dependencia opcional.
# La caché de npm persiste entre builds: si cambia el lock, solo se
# descargan los paquetes nuevos.
RUN --mount=type=cache,target=/root/.npm \
    npm ci && ls node_modules/@rolldown | grep -q '^binding-'

COPY . .
RUN npm run build

# ============ Etapa 2: servir con Nginx ============
FROM nginxinc/nginx-unprivileged:1.30-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080