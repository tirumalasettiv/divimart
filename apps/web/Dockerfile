# Development only: runs `next dev`. P0-CI-02 adds the production image.
FROM node:24-slim
ENV NEXT_TELEMETRY_DISABLED=1 COREPACK_ENABLE_DOWNLOAD_PROMPT=0
RUN corepack enable && mkdir /app && chown node:node /app
USER node

WORKDIR /app
COPY --chown=node:node package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY --chown=node:node apps/web/package.json apps/web/
# The store is only a download cache, so it is dropped to keep the image small.
RUN pnpm install --frozen-lockfile --package-import-method=copy \
  && rm -rf "$(pnpm store path)"
COPY --chown=node:node apps/web apps/web

WORKDIR /app/apps/web
CMD ["node_modules/.bin/next", "dev"]
