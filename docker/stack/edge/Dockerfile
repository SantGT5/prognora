FROM python:3.15.3-slim

WORKDIR /app

COPY edge/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY edge/app/ ./app/

# A new edge-app-logs volume copies the owner of /app/logs from here.
RUN groupadd --gid 10001 edge \
    && useradd --uid 10001 --gid edge --no-create-home edge \
    && install -d -o edge -g edge /app/logs

USER edge

CMD ["python", "-u", "app/main.py"]
