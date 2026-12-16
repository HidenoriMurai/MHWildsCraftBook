FROM node:26.15.0-bookworm-slim@sha256:4a5807762790d6e489c993634938788d597859e636be4c5219f4f3690119ba2f AS base
WORKDIR /home/node
USER node
COPY frontend/package*.json frontend/.nvmrc ./
RUN test "$(node -p process.versions.node)" = "$(cat .nvmrc)" && npm ci --ignore-scripts --no-audit --engine-strict
RUN mkdir vue-check
COPY frontend/vue-check/package*.json ./vue-check/
RUN npm --prefix vue-check ci --ignore-scripts --no-audit --engine-strict
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/src ./src
COPY mock/assets /home/mock/assets

FROM base AS check
RUN npm run lint && npm run typecheck && npm test && npm run build

FROM base AS bundle
RUN npm run build

FROM scratch AS release
COPY --from=bundle /home/node/dist/ /public/

FROM base AS dev
CMD ["npm", "run", "dev"]
