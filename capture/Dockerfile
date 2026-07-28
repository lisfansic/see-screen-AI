FROM python:3.12-slim

RUN sed -i 's|deb.debian.org|mirrors.aliyun.com|g' /etc/apt/sources.list.d/debian.sources || true; \
    apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libxcb-shm0 libxcb-randr0 libxcb-xfixes0 libxcb-render0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY capture/requirements.txt .
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ \
    -r requirements.txt

COPY scripts/download_models.sh scripts/
COPY shared/db/ shared/db/
COPY capture/src/ src/
COPY capture/entrypoint.sh .

ENV DATA_DIR=/data
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["bash", "entrypoint.sh"]
CMD ["python", "-m", "src.main"]
