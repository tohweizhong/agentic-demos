FROM python:3.12-slim

ARG APP_VERSION=v1.0.0
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    APP_VERSION=${APP_VERSION}

WORKDIR /srv
COPY app/ /srv/app/

RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 8080
CMD ["python", "-m", "app.main"]
