FROM --platform=$BUILDPLATFORM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/portal ./portal
COPY frontend/vite.config.js ./
RUN npx vite build portal --config vite.config.js --base /api/exams/ui/

FROM python:3.12-alpine3.25 AS api
WORKDIR /app
COPY backend/portal/requirements.txt .
RUN apk upgrade --no-cache && pip install --no-cache-dir -r requirements.txt
COPY backend/portal ./portal
COPY --from=ui /ui/portal/dist ./ui
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn","portal.main:app","--host","0.0.0.0","--port","8016","--no-access-log"]
