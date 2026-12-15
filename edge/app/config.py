"""Settings of the edge service, read from environment variables (see .env.example)."""

import os
import sys


def required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"{name} is missing: set it in .env")
    return value


CLOUD_URL = os.environ.get("CLOUD_URL", "http://cloud:8080/v1/hi")
STRUCTURE_ID = required("STRUCTURE_ID")
RATE_HZ = float(os.environ.get("SENSOR_RATE_HZ", "50"))
WINDOW = int(os.environ.get("WINDOW_SIZE", "100"))
MODEL_PATH = os.environ.get("MODEL_PATH", "/app/model/model.enc")
MODEL_KEY = required("MODEL_KEY")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_NAME = os.environ.get("DB_NAME", "edge")
DB_USER = os.environ.get("DB_USER", "edge")
DB_PASSWORD = required("DB_PASSWORD")
SEND_TIMEOUT = float(os.environ.get("SEND_TIMEOUT", "5"))
RETRY_PAUSE = float(os.environ.get("RETRY_PAUSE", "2"))
