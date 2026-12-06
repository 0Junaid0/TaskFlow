FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements/ requirements/
ARG REQUIREMENTS=prod.txt
RUN pip install --timeout 120 --retries 5 -r requirements/${REQUIREMENTS}

COPY . .

RUN addgroup --system taskflow && adduser --system --ingroup taskflow taskflow \
    && mkdir -p /app/media /app/staticfiles \
    && chown -R taskflow:taskflow /app
USER taskflow

EXPOSE 8000

CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
