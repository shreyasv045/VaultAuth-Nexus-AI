FROM node:22-alpine AS build
WORKDIR /project/frontend
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN corepack enable && corepack prepare pnpm@11.19.0 --activate && pnpm install --frozen-lockfile
COPY frontend/ ./
COPY scripts/download_hand_model.py /project/scripts/download_hand_model.py
RUN apk add --no-cache python3 && python3 /project/scripts/download_hand_model.py
RUN pnpm run build
FROM nginx:1.27-alpine
COPY --from=build /project/frontend/dist /usr/share/nginx/html
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
