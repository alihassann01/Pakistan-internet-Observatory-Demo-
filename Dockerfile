FROM node:24-bookworm-slim AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIO_WEB_ROOT=/app/frontend
WORKDIR /app/backend
RUN groupadd --system pio && useradd --system --gid pio pio && chown pio:pio /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=pio:pio backend/ ./
COPY --from=frontend-build /build/dist/ /app/frontend/
USER pio
EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn hosted:app --host 0.0.0.0 --port ${PORT:-10000}"]
