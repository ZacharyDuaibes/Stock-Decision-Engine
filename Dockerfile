FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY core.py storage.py api.py ingest.py portfolio.py ./
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
