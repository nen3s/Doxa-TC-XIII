FROM node:22-alpine AS build
WORKDIR /app

ARG VITE_API_URL=http://localhost:8000/api/v1
ARG VITE_AI_URL=http://localhost:8001
ARG VITE_DEMO_MODE=true
ARG VITE_USE_MOCKS=false
ENV VITE_API_URL=$VITE_API_URL \
    VITE_AI_URL=$VITE_AI_URL \
    VITE_DEMO_MODE=$VITE_DEMO_MODE \
    VITE_USE_MOCKS=$VITE_USE_MOCKS

COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
