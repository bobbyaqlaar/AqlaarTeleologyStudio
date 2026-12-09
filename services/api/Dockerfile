FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# No credential is baked into this image (PB-119) and no endpoint it does not
# own: docker-compose.yml sets FUSEKI_URL and FUSEKI_DATASET, and the
# credentials come from the environment.
ENV OTS_BASELINE_DIR=/data/baselines

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
