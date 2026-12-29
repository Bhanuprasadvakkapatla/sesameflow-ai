FROM python:3.12-slim
WORKDIR /opt/sesameflow
ARG PIP_NO_INDEX=0
COPY requirements.txt .
COPY wheelhouse/ /tmp/wheelhouse/
RUN python -m pip install --disable-pip-version-check --no-cache-dir --no-compile --find-links=/tmp/wheelhouse -r requirements.txt \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /opt/sesameflow/runtime \
    && chown appuser:appuser /opt/sesameflow/runtime
COPY app app
ENV DATABASE_PATH=/opt/sesameflow/runtime/sesameflow.sqlite PYTHONDONTWRITEBYTECODE=1
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
