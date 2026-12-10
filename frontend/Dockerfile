ARG NODE_IMAGE=node:22.22.0-alpine
ARG NGINX_IMAGE=nginx/nginx-unprivileged:1.31-alpine3.24
FROM ${NODE_IMAGE} AS build
WORKDIR /web
COPY package*.json ./
RUN npm ci
COPY . .
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM ${NGINX_IMAGE}
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY security-headers.conf /etc/nginx/snippets/careerpilot-security-headers.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 8080
