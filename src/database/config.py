"""Configuração compartilhada, sem gravar senhas no código Python."""

import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def get_db_config(database: str | None = None) -> dict:
    """Lê o .env local; variáveis já definidas no processo têm prioridade."""
    load_dotenv(PROJECT_ROOT / ".env")
    config = {
        "host": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "user": os.getenv("POSTGRES_USER", "postgres"),
        "dbname": database or os.getenv("POSTGRES_DB", "financeiro"),
        "connect_timeout": 10,
    }
    password = os.getenv("POSTGRES_PASSWORD")
    if password:
        config["password"] = password
    # Sem senha explícita, o libpq pode utilizar o pgpass configurado pelo usuário.
    return config


def get_maintenance_database() -> str:
    load_dotenv(PROJECT_ROOT / ".env")
    return os.getenv("POSTGRES_MAINTENANCE_DB", "postgres")
