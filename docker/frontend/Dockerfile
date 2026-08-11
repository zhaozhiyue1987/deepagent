# ====== Frontend: React + Vite → Nginx ======

# --- Stage 1: Build ---
FROM node:20-alpine AS builder

WORKDIR /app

COPY frontend-react/package.json frontend-react/package-lock.json* ./
RUN npm install

COPY frontend-react/ ./
RUN npm run build

# --- Stage 2: Serve ---
FROM nginx:alpine

COPY docker/frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
