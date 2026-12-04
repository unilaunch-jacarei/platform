FROM oven/bun:1.3 AS builder

WORKDIR /app

# O frontend faz parte de um workspace (Bun) e consome @unilaunch/ui.
COPY package.json bun.lock ./
COPY packages/ui/package.json packages/ui/package.json
COPY frontend/package.json frontend/package.json
COPY companion/package.json companion/package.json
RUN bun install --frozen-lockfile

COPY packages/ui packages/ui
COPY frontend frontend

WORKDIR /app/frontend
RUN bun run check && bun run build

FROM node:24-alpine AS runtime

ARG APP_VERSION=unknown
LABEL org.opencontainers.image.version=$APP_VERSION

WORKDIR /app
ENV NODE_ENV=production
ENV HOST=0.0.0.0
ENV PORT=3000

COPY --from=builder /app/frontend/build ./build

EXPOSE 3000
USER node
CMD ["node", "build"]
