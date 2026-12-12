# syntax=docker/dockerfile:1
FROM python:3.13-slim AS build
WORKDIR /src
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.13-slim
ARG VERSION=dev
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 APP_VERSION=${VERSION}
LABEL org.opencontainers.image.version="${VERSION}"
COPY --from=build /install /usr/local
# Security fixes that are newer than the base image, and no pip/setuptools at runtime
# (their vendored libraries were the only Python findings of the image scan).
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && pip uninstall -y pip setuptools wheel \
    && useradd --uid 10001 --no-create-home app
WORKDIR /app
COPY app ./app
COPY migrations ./migrations
USER 10001
EXPOSE 8000 9100
CMD ["python", "-m", "app.api"]
