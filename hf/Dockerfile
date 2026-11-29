# Hugging Face Spaces (Docker SDK, free CPU tier: 2 vCPU, 16 GB RAM).
# Builds FedShield from the public GitHub repo and bakes in the model bundle from the v1.0.0 release.
FROM node:22-bookworm-slim AS ui
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
ARG REPO=https://github.com/dharanikarthi/FedShieldtd.git
ARG REF=main
ARG CACHEBUST=0
RUN git clone --depth 1 --branch ${REF} ${REPO} /src
WORKDIR /src/ui
RUN npm ci --no-audit --no-fund && npm run build

FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl unzip && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
WORKDIR /app
COPY --from=ui /src/requirements.txt .
RUN pip install --no-cache-dir --retries 10 --timeout 120 -r requirements.txt
COPY --from=ui /src/fedshield fedshield
COPY --from=ui /src/results results
COPY --from=ui /src/contracts contracts
COPY --from=ui /src/ui/dist ui/dist
ARG BUNDLE=https://github.com/dharanikarthi/FedShieldtd/releases/download/v1.0.0/fedshield_work.zip
RUN curl -L --fail -o /tmp/b.zip ${BUNDLE} && unzip -oq /tmp/b.zip -d /app && rm /tmp/b.zip && chown -R user:user /app
USER user
ENV PYTHONUNBUFFERED=1 FEDSHIELD_WORK=/app/work FEDSHIELD_RESULTS=/app/results
EXPOSE 7860
CMD ["uvicorn", "fedshield.api.server:app", "--host", "0.0.0.0", "--port", "7860"]
