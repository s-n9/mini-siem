FROM python:3.14-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    curl \
    vim \
    net-tools \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY detections /app/detections
COPY attack-simulator /app/attack-simulator
COPY config /app/config

RUN mkdir -p /app/logs

CMD ["python", "/app/detections/detector.py"]
