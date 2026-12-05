FROM python:3.12-slim
ARG DESAB_VERSION=local
LABEL org.opencontainers.image.title="DESAB · Gestión integral" org.opencontainers.image.vendor="JPR Consulting" org.opencontainers.image.version="${DESAB_VERSION}"
ENV TZ=America/Argentina/Buenos_Aires PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Motor de proyección (Fase 9): su propio entorno en motor_proyeccion/.venv, como en la PC de desarrollo (pentagono/motor_proy.py lo
# arranca como proceso aparte). PyTorch de CPU por defecto; con placa NVIDIA: --build-arg TORCH_INDEX=https://download.pytorch.org/whl/cu128
# y MOTOR_DISPOSITIVO=cuda. MOTOR=0 arma la imagen sin el motor (el Tablero muestra el aviso «falta el entorno del motor»).
ARG MOTOR=1
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
COPY motor_proyeccion/requirements-servidor.txt /tmp/motor-req.txt
RUN if [ "$MOTOR" = "1" ]; then       python -m venv /app/motor_proyeccion/.venv &&       /app/motor_proyeccion/.venv/bin/pip install --no-cache-dir torch==2.15.0 --index-url "$TORCH_INDEX" &&       /app/motor_proyeccion/.venv/bin/pip install --no-cache-dir -r /tmp/motor-req.txt ; fi
COPY . .
RUN useradd -r -u 1001 desab && mkdir -p /trabajo && chown desab /trabajo && echo "${DESAB_VERSION}" > /app/VERSION
USER desab
ENV DESAB_EN_CONTENEDOR=1 DESAB_APP_HOST=0.0.0.0 DESAB_APP_PUERTO=8790 DESAB_DIR_TRABAJO=/trabajo DESAB_VERSION=${DESAB_VERSION}     MOTOR_DATOS=/trabajo/motor MOTOR_DISPOSITIVO=cpu HF_HOME=/trabajo/motor/modelos_hf DESAB_BI_DATOS=/bi
VOLUME /trabajo
EXPOSE 8790
HEALTHCHECK --interval=60s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8790/salud',timeout=4)"
CMD ["python", "servidor.py"]
