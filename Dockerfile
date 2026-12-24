# Pocket Scribe, Linux container. For a server only, behind a sign-in that the app does not have yet:
# until that exists, publish the port on 127.0.0.1 only. Demo data by default: set KTSCRIBE_DEMO=0 to use real data.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    KTSCRIBE_HOST=0.0.0.0 \
    KTSCRIBE_PORT=8766 \
    KTSCRIBE_DATA=/data \
    KTSCRIBE_DEMO=1

RUN useradd --uid 10001 --create-home app \
 && mkdir /data && chown 10001:10001 /data

WORKDIR /opt/pocket-scribe
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
USER 10001
VOLUME ["/data"]
EXPOSE 8766
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ['KTSCRIBE_PORT'], timeout=4)"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8766"]
