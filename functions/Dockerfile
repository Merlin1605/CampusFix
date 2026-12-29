# Doar pentru rulare locală, cu docker compose.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt azure-storage-queue==12.*
COPY . .
CMD ["python", "-u", "local_worker.py"]
