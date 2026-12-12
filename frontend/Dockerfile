# Web image: Caddy serving the built SPA. Build the app first (npm run build), then this image.
FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY dist /srv
