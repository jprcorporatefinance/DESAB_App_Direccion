FROM python:3.12-slim
ENV TZ=America/Argentina/Buenos_Aires PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py index.html ./
COPY static ./static
COPY datos/categoria_cuentas.json ./datos/categoria_cuentas.json
RUN useradd -r -u 1001 ppto && mkdir -p /trabajo && chown ppto /trabajo
USER ppto
ENV DESAB_APP_HOST=0.0.0.0 DESAB_APP_PUERTO=8790 DESAB_DIR_TRABAJO=/trabajo
VOLUME /trabajo
EXPOSE 8790
HEALTHCHECK --interval=60s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8790/salud',timeout=4)"
CMD ["python", "servidor.py"]
