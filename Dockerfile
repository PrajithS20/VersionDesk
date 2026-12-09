FROM python:3.12-slim-bookworm AS dependencies

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential cmake ninja-build \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY requirements-web.txt requirements-rag.txt ./
RUN python -m venv /opt/versiondesk \
    && CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_AVX512=OFF" CMAKE_BUILD_PARALLEL_LEVEL=4 \
       /opt/versiondesk/bin/python -m pip install --no-cache-dir --only-binary=:all: \
       --no-binary=llama-cpp-python -r requirements-rag.txt

FROM python:3.12-slim-bookworm AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 versiondesk

ENV HF_HOME=/home/versiondesk/.cache/huggingface \
    PATH="/opt/versiondesk/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VERSIONDESK_MODEL_THREADS=2 \
    PORT=7860
WORKDIR /home/versiondesk/app

COPY --from=dependencies /opt/versiondesk /opt/versiondesk
COPY --chown=versiondesk:versiondesk app.py assistant.py rag.py retrieval.py search.py index_manual.py index_full_manual.py ./
COPY --chown=versiondesk:versiondesk data/manual.json.gz data/manual.json.gz
COPY --chown=versiondesk:versiondesk web/ web/

USER versiondesk
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/healthz', timeout=3).close()"]
CMD ["sh", "-c", "exec python -m uvicorn app:app --host 0.0.0.0 --port \"$PORT\""]

FROM runtime AS production
RUN HF_HUB_DOWNLOAD_TIMEOUT=60 python rag.py --download-model \
    && python -c "from huggingface_hub import hf_hub_download; from rag import MODEL_REPO, MODEL_REVISION; hf_hub_download(MODEL_REPO, 'LICENSE', revision=MODEL_REVISION)"
