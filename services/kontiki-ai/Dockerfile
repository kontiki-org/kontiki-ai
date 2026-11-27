FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir -U pip

COPY pyproject.toml README.md setup.cfg ./
COPY kontiki_ai ./kontiki_ai
COPY stack ./stack

RUN pip install --no-cache-dir .

CMD ["kontiki-ai", "--config", "/app/stack/kontiki-ai.yaml"]
