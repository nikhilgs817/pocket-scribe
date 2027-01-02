# Pocket Scribe for a server. One image for amd64 and arm64, used by compose.yaml and the Helm chart. See docs/SERVER.md.
FROM python:3.12-slim-bookworm
WORKDIR /opt/pocket-scribe
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
 && useradd --uid 10001 --user-group --no-create-home --home-dir /data/home scribe \
 && mkdir /data && chown 10001:10001 /data
COPY app ./app
COPY static ./static
COPY run.py ./
ENV PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    KTSCRIBE_SERVER=1 KTSCRIBE_PORT=8766 KTSCRIBE_DATA=/data/app HOME=/data/home HF_HOME=/data/models
USER 10001:10001
VOLUME /data
# The page, behind sign-in. Without sign-in settings it lets nobody in.
EXPOSE 8766
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8766", "--log-level", "warning"]
