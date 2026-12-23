# The image that the Helm chart, the operator and the templates in deploy/ run. None is published, so build your own
# from the root of the repository, with the extras that your tests need:
#
#   docker build -t registry.example.com/loaddensity:1 --build-arg EXTRAS=redis,mqtt -f deploy/image/Dockerfile .
#   docker push registry.example.com/loaddensity:1
#
# All versions come from uv.lock.
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/loaddensity UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /source
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY je_load_density je_load_density
ARG EXTRAS=metrics
RUN printf '%s' "$EXTRAS" | tr ',' '\n' | sed 's/^/--extra=/' | xargs uv sync --locked --no-dev --no-editable

FROM python:3.12-slim
COPY --from=build /opt/loaddensity /opt/loaddensity
ENV PATH=/opt/loaddensity/bin:$PATH
# /work holds the reports. The user has a number, so that Kubernetes can tell that it is not root.
RUN useradd --system --uid 10001 --create-home --home-dir /work loaddensity
WORKDIR /work
USER 10001
CMD ["loaddensity", "--help"]
