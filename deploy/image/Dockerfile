# The image that the Helm chart, the operator and the templates in deploy/ run. None is published, so build your own:
#
#   docker build -t registry.example.com/loaddensity:1 --build-arg EXTRAS=redis,mqtt deploy/image
#   docker push registry.example.com/loaddensity:1
FROM python:3.12-slim

# Extras of je_load_density, separated by commas, and a version such as "==0.0.90" to stay on.
ARG EXTRAS=metrics
ARG VERSION=""
# A few extras have a dependency without a wheel; build those with --build-arg PIP_OPTIONS="".
ARG PIP_OPTIONS="--only-binary :all:"
# shellcheck disable=SC2086
RUN pip install --no-cache-dir ${PIP_OPTIONS} "je_load_density[${EXTRAS}]${VERSION}"

# /work holds the reports. The user has a number, so that Kubernetes can tell that it is not root.
RUN useradd --system --uid 10001 --create-home --home-dir /work loaddensity
WORKDIR /work
USER 10001

CMD ["loaddensity", "--help"]
