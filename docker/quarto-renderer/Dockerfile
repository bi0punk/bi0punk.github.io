FROM python:3.12-slim

ARG QUARTO_VERSION=1.10.18
ARG QUARTO_SHA256=4bdf5a17df300003beb2f8f0e4dfe568e2ca0ff91318220c8537d2655015c430

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gdebi-core \
    && curl -fsSLo /tmp/quarto.deb "https://github.com/quarto-dev/quarto-cli/releases/download/v${QUARTO_VERSION}/quarto-${QUARTO_VERSION}-linux-amd64.deb" \
    && echo "${QUARTO_SHA256}  /tmp/quarto.deb" | sha256sum -c - \
    && gdebi --non-interactive /tmp/quarto.deb \
    && rm -f /tmp/quarto.deb \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements-quarto.txt
RUN pip install --no-cache-dir -r /tmp/requirements-quarto.txt \
    && useradd --create-home --uid 10001 renderer

USER renderer
WORKDIR /work
ENTRYPOINT ["quarto"]
