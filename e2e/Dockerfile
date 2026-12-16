FROM mcr.microsoft.com/playwright:v1.66.0-noble@sha256:34fd38488e4367bb217f88795119f8f07eb2822ee8684d7f24d3430945319bbe AS browser
WORKDIR /home/pwuser
USER pwuser
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund && node -e "require('node:assert/strict').equal(require('playwright/package.json').version, '1.66.0')"

# Only the direct HTTPS benchmark needs a per-run Chromium certificate database.
FROM browser AS performance
USER root
RUN apt-get update && apt-get install -y --no-install-recommends libnss3-tools=2:3.98-1ubuntu0.3
USER pwuser

FROM browser AS functional
