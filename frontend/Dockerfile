FROM node:22-alpine AS build

WORKDIR /app

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./

ARG VITE_API_BASE_URL=http://localhost:8000
ARG VITE_MAPLIBRE_STYLE_URL=https://tiles.openfreemap.org/styles/liberty
ARG VITE_LIVE_DETECTION_API_ENABLED=false
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_MAPLIBRE_STYLE_URL=$VITE_MAPLIBRE_STYLE_URL \
    VITE_LIVE_DETECTION_API_ENABLED=$VITE_LIVE_DETECTION_API_ENABLED

RUN npm run build

FROM nginx:1.27-alpine

COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
