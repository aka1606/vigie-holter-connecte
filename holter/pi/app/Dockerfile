# Image commune au service holter et a l'API historique.
# Base Debian : numpy et scipy sont installes deja compiles (apt), sans compilation sur la Pi.
FROM debian:trixie-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      python3 python3-numpy python3-scipy python3-serial python3-paho-mqtt tzdata \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY detect_pouls_v3.py pouls_live.py service_holter.py api_historique.py ./
ENV PYTHONUNBUFFERED=1 TZ=Europe/Paris
CMD ["python3", "service_holter.py"]
