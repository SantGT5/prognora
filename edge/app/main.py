"""Edge service: runs on the customer's machine.

sensor stream -> transform -> model -> HI -> our cloud -> prognosis back

This is a first working version. It runs, but it was written quickly and has not
been made ready for a real site.
"""

import json
import logging
import os
import urllib.error
import urllib.request

import sensor
import transform
from model import HealthModel

CLOUD_URL = os.environ.get("CLOUD_URL", "http://cloud:8080/v1/hi")
STRUCTURE_ID = os.environ.get("STRUCTURE_ID", "structure-01")
RATE_HZ = float(os.environ.get("SENSOR_RATE_HZ", "50"))
WINDOW = int(os.environ.get("WINDOW_SIZE", "100"))
MODEL_PATH = os.environ.get("MODEL_PATH", "/app/model/model.enc")
MODEL_KEY = os.environ["MODEL_KEY"]

os.makedirs("/app/logs", exist_ok=True)
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler("/app/logs/edge.log"), logging.StreamHandler()],
)
log = logging.getLogger("edge")

pending = []  # messages not yet accepted by the cloud

# Only these fields may leave the site; anything else passed in is dropped.
ALLOWED_FIELDS = ("structure_id", "seq", "ts", "hi", "model_version")


def build_message(**values) -> dict:
    return {k: values[k] for k in ALLOWED_FIELDS}


def send(msg: dict) -> dict:
    req = urllib.request.Request(
        CLOUD_URL,
        data=json.dumps(msg).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def flush():
    while pending:
        msg = pending[0]
        try:
            reply = send(msg)
        except (urllib.error.URLError, ConnectionError) as e:
            log.warning("cloud unreachable (%s), %d message(s) waiting", e, len(pending))
            return
        pending.pop(0)
        log.info("seq=%d hi=%.3f -> RUL %.2f h", msg["seq"], msg["hi"], reply["rul_hours"])


def main():
    model = HealthModel(MODEL_PATH, MODEL_KEY)
    log.info("edge started, model %s, structure %s", model.version, STRUCTURE_ID)
    seq = 0
    window = []
    for sample in sensor.stream(RATE_HZ):
        log.debug("sample %s", sample)
        window.append(sample)
        if len(window) < WINDOW:
            continue
        feats = transform.features(window)
        hi = model.predict(feats)
        seq += 1
        pending.append(build_message(
            structure_id=STRUCTURE_ID,
            seq=seq,
            ts=window[-1]["ts"],
            hi=hi,
            model_version=model.version,
        ))
        window = []
        flush()


if __name__ == "__main__":
    main()
