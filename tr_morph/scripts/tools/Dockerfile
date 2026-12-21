# TR-MORPH v1 analyzer image (PREREGISTRATION.md Ek 1 #5): Java for Zemberek, foma + C preprocessor (gcc -E) for TRmorph.
# Run only with --network none and read-only mounts; nothing here touches the host.
FROM python:3.12-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends default-jdk-headless foma make cpp gcc \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /work
