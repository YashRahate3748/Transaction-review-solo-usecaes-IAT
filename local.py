import os
from array import array
from pathlib import Path

import requests
from dotenv import load_dotenv
from iat_common.db import OracleDB
from iat_common.models.database import IATDBConfig
from yaml import safe_load

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
INGESTION = safe_load((ROOT / "ingestion.yaml").read_text(encoding="utf-8"))


def settings():
    return dict(user=os.environ["ORACLE_USER"], password=os.environ["ORACLE_PASSWORD"],
                dsn=os.environ["ORACLE_DSN"])


def database():
    return OracleDB(IATDBConfig(**settings()), auth_config=None)


def embed(text):
    response = requests.post(
        f"{INGESTION['ollama'].rstrip('/')}/api/embed",
        json={"model": INGESTION["embedding_model"], "input": text, "truncate": False},
        timeout=120,
    )
    response.raise_for_status()
    vector = array("f", response.json()["embeddings"][0])
    if len(vector) != 1024:
        raise ValueError("Expected 1024 embedding dimensions.")
    return vector
