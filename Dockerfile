FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY entrypoint.sh /entrypoint.sh
# Remove Windows line endings, which would stop the script from starting.
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh
COPY *.py ./

# Run as a normal user, not root. /data is the volume that holds the answers.
RUN useradd --create-home app && mkdir /data && chown app:app /data
USER app

# 0.0.0.0 makes Gradio reachable from outside the container.
ENV GRADIO_SERVER_NAME=0.0.0.0 \
    GRADIO_SERVER_PORT=7860 \
    GRADIO_ANALYTICS_ENABLED=False \
    PYTHONUNBUFFERED=1 \
    QA_DB=/data/qa.db

EXPOSE 7860
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --start-interval=2s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/', timeout=4)"]
ENTRYPOINT ["/entrypoint.sh"]
