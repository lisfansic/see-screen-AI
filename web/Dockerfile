# syntax=docker/dockerfile:1
FROM python:3.12-slim AS backend

WORKDIR /app

# pip install — keep shared/harness available (required by requirements.txt)
COPY web/requirements.txt web/
COPY shared/harness/ shared/harness/
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ \
    -r web/requirements.txt

# app code (changes frequently, doesn't invalidate pip layer)
COPY shared/memory/ shared/memory/
COPY shared/db/ shared/db/
COPY web/src/ web/src/

FROM node:20-slim AS frontend
WORKDIR /app
COPY web/ui/package.json web/ui/.npmrc web/ui/
RUN --mount=type=cache,target=/root/.npm \
    cd web/ui && npm install --legacy-peer-deps
COPY web/ui/ web/ui/
RUN cd web/ui && npm run build

FROM python:3.12-slim
WORKDIR /app
COPY --from=backend /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=backend /app /app
COPY --from=frontend /app/web/ui/dist /app/web/ui/dist

ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "uvicorn", "web.src.main:app", "--host", "0.0.0.0", "--port", "8000"]
