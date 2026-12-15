"""Edge service: runs on the customer's machine.

sensor stream -> transform -> model -> HI -> our cloud -> prognosis back

This is a first working version. It runs, but it was written quickly and has not
been made ready for a real site.
"""

import http.client
import json
import logging
import logging.handlers
import os
import sys
import threading
import time
import urllib.request

import pymysql
from cryptography.fernet import InvalidToken

import sensor
import transform
from config import (
    CLOUD_URL, DB_HOST, DB_NAME, DB_PASSWORD, DB_USER, MODEL_KEY, MODEL_PATH,
    RATE_HZ, RETRY_PAUSE, SEND_TIMEOUT, STRUCTURE_ID, WINDOW,
)
from model import HealthModel

os.makedirs("/app/logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        # 10 MB per file, current file + 5 old ones: 60 MB at most
        logging.handlers.RotatingFileHandler("/app/logs/edge.log", maxBytes=10_000_000, backupCount=5),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("edge")

# Only these fields may leave the site; anything else passed in is dropped.
ALLOWED_FIELDS = ("structure_id", "seq", "ts", "hi", "model_version")


def build_message(**values) -> dict:
    return {k: values[k] for k in ALLOWED_FIELDS}


def send(msg: dict) -> bytes:
    """POST one message; returns the reply body. Raises on non-2xx or timeout."""
    req = urllib.request.Request(
        CLOUD_URL,
        data=json.dumps(msg).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=SEND_TIMEOUT) as resp:
        return resp.read()


def is_number(value) -> bool:
    return type(value) in (int, float)  # not isinstance: True is also an int


def read_reply(body: bytes) -> tuple:
    """RUL, p10, p90 in hours from either cloud format (band None if absent). Raises if not recognised."""
    reply = json.loads(body)
    if "rul_hours" in reply:
        rul, p10, p90 = reply["rul_hours"], None, None
    else:
        new = reply["prognosis"]["rul"]
        if new["unit"] != "h":
            raise ValueError("RUL is not in hours")
        rul, p10, p90 = new["value"], new.get("p10"), new.get("p90")
    if not is_number(rul):
        raise ValueError("RUL is not a number")
    if not (is_number(p10) and is_number(p90)):
        p10 = p90 = None
    return rul, p10, p90


def connect_db():
    """Connect to the queue database, retrying until it answers."""
    while True:
        try:
            return pymysql.connect(
                host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME,
                autocommit=True, cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=1, read_timeout=1, write_timeout=1,  # a hung DB must not stall measuring
            )
        except pymysql.MySQLError as e:
            log.warning("queue database not reachable (%s), retrying", e)
            time.sleep(RETRY_PAUSE)


def ensure_connected(db):
    """Reopen the connection if it died. Raises if the database does not answer."""
    try:
        db.ping()
    except Exception:  # whatever broke the ping, a fresh connection is the cure
        db.connect()


def save(db, structure_id, ts, hi, model_version):
    """Store one HI in the queue."""
    ensure_connected(db)
    with db.cursor() as cur:
        cur.execute(
            "INSERT INTO queue (structure_id, ts, hi, model_version) VALUES (%s, %s, %s, %s)",
            (structure_id, ts, hi, model_version),
        )


def send_oldest(db) -> bool:
    """Send the oldest saved HI. True if the cloud confirmed it (row deleted)."""
    ensure_connected(db)
    with db.cursor() as cur:
        cur.execute("SELECT seq, structure_id, ts, hi, model_version FROM queue ORDER BY seq LIMIT 1")
        row = cur.fetchone()
    if row is None:
        return False
    msg = build_message(**row)
    try:
        body = send(msg)
    except (OSError, http.client.HTTPException) as e:  # OSError: URLError, HTTPError, timeouts; HTTPException: cloud died mid-reply
        with db.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM queue")
            waiting = cur.fetchone()["n"]
        log.warning("send seq=%d failed (%s), %d message(s) waiting", msg["seq"], e, waiting)
        return False
    with db.cursor() as cur:
        cur.execute("DELETE FROM queue WHERE seq = %s", (msg["seq"],))
    try:
        rul, p10, p90 = read_reply(body)
    except (ValueError, KeyError, TypeError, RecursionError):
        log.warning("seq=%d confirmed, reply format not recognised: %s", msg["seq"], repr(body)[:200])
        return True
    band = "" if p10 is None else f" (p10 {p10}, p90 {p90})"
    log.info("seq=%d hi=%.3f -> RUL %s h%s", msg["seq"], msg["hi"], rul, band)
    return True


def sender(db):
    """Background thread: drain the queue in seq order, pausing after any failure."""
    while True:
        try:
            if send_oldest(db):
                continue
        except Exception:
            log.exception("sender error, will retry")
        time.sleep(RETRY_PAUSE)


def main():
    try:
        model = HealthModel(MODEL_PATH, MODEL_KEY)
    except (ValueError, InvalidToken):  # ValueError: not a valid key; InvalidToken: wrong key or damaged file
        sys.exit("can't unlock the model: MODEL_KEY in .env is wrong or incomplete, or the model file is damaged")
    log.info("edge started, model %s, structure %s", model.version, STRUCTURE_ID)
    db = connect_db()
    with db.cursor() as cur:
        cur.execute(
            "CREATE TABLE IF NOT EXISTS queue ("
            " seq BIGINT AUTO_INCREMENT PRIMARY KEY,"
            " structure_id VARCHAR(255) NOT NULL, ts DOUBLE NOT NULL, hi DOUBLE NOT NULL,"
            " model_version VARCHAR(255) NOT NULL"
            ") ENGINE=InnoDB"
        )
    # PyMySQL connections are not thread-safe, so the sender gets its own.
    threading.Thread(target=sender, args=(connect_db(),), daemon=True).start()
    window = []
    for sample in sensor.stream(RATE_HZ):
        window.append(sample)
        if len(window) < WINDOW:
            continue
        feats = transform.features(window)
        hi = model.predict(feats)
        try:
            save(db, STRUCTURE_ID, window[-1]["ts"], hi, model.version)
        except pymysql.MySQLError as e:
            log.error("HI not saved, queue database error: %s", e)
        window = []


if __name__ == "__main__":
    main()
