FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir -U pip

COPY pyproject.toml README.md setup.cfg ./
COPY __PACKAGE__ ./__PACKAGE__
COPY stack ./stack

RUN pip install --no-cache-dir .

CMD ["__SERVICE__", "--config", "/app/stack/__SERVICE__.yaml"]
