# deploy/docker/python.Dockerfile
# syntax=docker/dockerfile:1
# One image per service: --build-arg APP=api|bot|sources|normalizer|alerts, from the repository root.
#   api:    app.main (default), app.worker, or "alembic upgrade head"
#   others: app.main (default)
ARG PYTHON_IMAGE=python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0

FROM ghcr.io/astral-sh/uv:0.12@sha256:3af4716e991d6956a41e573eab705d0ee08500cd829ed30293eb8472f372c65a AS uv

FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /uvx /bin/
ARG APP
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /src
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable --package "jaryan-${APP}"
# The database has one history of migrations, which the API owns
RUN mkdir -p /srv/app \
 && if [ -f "services/jaryan-${APP}/alembic.ini" ]; then \
      cp -r "services/jaryan-${APP}/alembic.ini" "services/jaryan-${APP}/alembic" /srv/app/; \
    fi

FROM ${PYTHON_IMAGE} AS runtime
ARG APP
LABEL org.opencontainers.image.source="https://github.com/resana-ai/jaryan" \
      org.opencontainers.image.vendor="Resana AI" \
      org.opencontainers.image.licenses="LicenseRef-Proprietary"
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid 10001 --home-dir /nonexistent --shell /usr/sbin/nologin app
COPY --from=build --chown=10001:10001 /opt/venv /opt/venv
COPY --from=build /srv/app /srv/app
WORKDIR /srv/app
ENV PATH="/opt/venv/bin:${PATH}" ENVIRONMENT=production PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["python", "-m"]
CMD ["app.main"]
