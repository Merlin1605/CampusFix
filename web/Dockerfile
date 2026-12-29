# Folosit doar local, de docker compose. În Azure rulează runtime-ul Python din App Service.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["sh", "startup.sh"]
