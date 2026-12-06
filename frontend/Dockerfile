FROM node:24-alpine AS dependencies

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund

FROM node:24-alpine

ENV NODE_ENV=development
WORKDIR /app

# npm is only needed to install dependencies in the build stage. The bundled
# npm includes its own vulnerable tar package, so keep it out of the runtime.
RUN rm -rf /usr/local/lib/node_modules/npm /usr/local/bin/npm /usr/local/bin/npx

COPY --from=dependencies --chown=node:node /app/node_modules ./node_modules
COPY --chown=node:node index.html vite.config.ts ./
COPY --chown=node:node src ./src

USER node

EXPOSE 5173

CMD ["node", "node_modules/vite/bin/vite.js", "--host", "0.0.0.0"]
