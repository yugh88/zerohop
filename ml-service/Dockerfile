# Multi-stage: train the model at build time so the image is immutable and versioned.
FROM python:3.12-slim AS build
WORKDIR /app
COPY ml-service/pyproject.toml ./
COPY ml-service/zerohop_ml ./zerohop_ml
COPY contracts/taxonomy.json ./zerohop_ml/taxonomy.json
RUN pip install --no-cache-dir . && python -m zerohop_ml.ml.train

FROM python:3.12-slim
RUN useradd -u 10001 -m app
WORKDIR /app
COPY --from=build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=build /usr/local/bin/uvicorn /usr/local/bin/uvicorn
COPY --from=build /app/zerohop_ml ./zerohop_ml
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "zerohop_ml.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
