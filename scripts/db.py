"""Conexión a Supabase (Postgres) con pg8000 y la CA propia del pooler."""

import os
import ssl
import urllib.parse
from pathlib import Path

import pg8000.native
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CA_FILE = ROOT / "certs" / "prod-ca-2021.crt"


def connect() -> pg8000.native.Connection:
    load_dotenv(ROOT / ".env")
    url = os.environ.get("SUPABASE_DB_URL")
    if not url:
        raise RuntimeError("Falta SUPABASE_DB_URL en .env")
    p = urllib.parse.urlparse(url)
    ctx = ssl.create_default_context(cafile=str(CA_FILE))
    return pg8000.native.Connection(
        user=urllib.parse.unquote(p.username or ""),
        password=urllib.parse.unquote(p.password or ""),
        host=p.hostname,
        port=p.port or 5432,
        database=(p.path or "/postgres").lstrip("/"),
        ssl_context=ctx,
        application_name="value_map",
    )
