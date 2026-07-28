FROM python:3.12-slim

WORKDIR /app

COPY shared/harness/ shared/harness/
COPY shared/memory/ shared/memory/
COPY shared/db/ shared/db/
COPY memory/requirements.txt memory/
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ -r memory/requirements.txt

COPY memory/src/ memory/src/

CMD ["python", "-m", "memory.src.main"]
