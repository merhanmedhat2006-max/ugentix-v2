# UGENTIX frontend: build the Vite app, serve it with nginx, proxy /api to the backend container.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# The browser talks to the backend through nginx at /api (same origin), so no API URL is baked in.
ENV VITE_AUTH_MODE=real \
    VITE_DATA_MODE=real \
    VITE_API_URL=
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
