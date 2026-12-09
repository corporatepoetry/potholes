# syntax=docker/dockerfile:1

# ---- Stage 1: build the static site --------------------------------------
FROM node:22-alpine AS build
WORKDIR /app

# Install deps first for layer caching (`npm ci` requires package-lock.json)
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
RUN npm run build

# ---- Stage 2: serve with Caddy -------------------------------------------
FROM caddy:alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv
