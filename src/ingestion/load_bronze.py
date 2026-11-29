"""Carrega CSV de crédito e JSONs SGS no PostgreSQL, sem limpeza de negócio."""

import argparse
import csv
import hashlib
import io
import json
import sys
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import psycopg2
from psycopg2 import sql
from psycopg2.extras import Json, execute_values

from src.database.config import PROJECT_ROOT, get_db_config


RAW_DIR = PROJECT_ROOT / "data" / "raw"
CREDIT_COLUMNS = (
    "person_age", "person_income", "person_home_ownership", "person_emp_length",
    "loan_intent", "loan_grade", "loan_amnt", "loan_int_rate", "loan_status",
    "loan_percent_income", "cb_person_default_on_file", "cb_person_cred_hist_length",
)
MACRO_COLUMNS = ("codigo_serie", "data", "valor")
AUDIT_COLUMNS = ("_ingested_at", "_source_file", "_source_sha256", "_source_row_number")


@dataclass
class SourceBatch:
    table: str
    columns: tuple[str, ...]
    rows: list[tuple]
    source_file: str
    checksum: str
    metadata: dict


def source_name(path: Path) -> str:
    """Prefere caminho relativo ao projeto para identificar a origem local."""
    path = path.resolve()
    return path.relative_to(PROJECT_ROOT).as_posix() if path.is_relative_to(PROJECT_ROOT) else str(path)


def read_credit(path: Path) -> SourceBatch:
    content = path.read_bytes()
    reader = csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader, None)
    if header != list(CREDIT_COLUMNS):
        raise ValueError("O CSV não possui o cabeçalho esperado. Revisar o contrato da fonte.")
    rows = []
    for number, row in enumerate(reader, start=1):
        if len(row) != len(header):
            raise ValueError(f"CSV: registro {number} com quantidade inesperada de campos.")
        rows.append(tuple(row))
    if not rows:
        raise ValueError("O CSV de crédito não contém registros.")
    return SourceBatch(
        "raw_credito", CREDIT_COLUMNS, rows, source_name(path),
        hashlib.sha256(content).hexdigest(), {"dataset": "laotse/credit-risk-dataset"},
    )


def read_macro(folder: Path) -> list[SourceBatch]:
    folder = folder.resolve()
    manifest_content = (folder / "manifesto.json").read_bytes()
    manifest = json.loads(manifest_content)
    series = manifest.get("series", [])
    if len(series) != 3 or {s["codigo"] for s in series} != {4390, 433, 21082}:
        raise ValueError("O manifesto deve identificar exatamente as séries 4390, 433 e 21082.")
    batches = []
    for entry in series:
        path = (folder / entry["arquivo"]).resolve()
        if not path.is_relative_to(folder):
            raise ValueError("O manifesto aponta para um arquivo fora da pasta da coleta.")
        content = path.read_bytes()
        checksum = hashlib.sha256(content).hexdigest()
        if checksum != entry["sha256"]:
            raise ValueError(f"Checksum divergente do manifesto: {path.name}")
        records = json.loads(content)
        if not isinstance(records, list) or not records or len(records) != entry["registros"]:
            raise ValueError(f"Volume de registros divergente do manifesto: {path.name}")
        rows = []
        for record in records:
            if not isinstance(record, dict) or set(record) != {"data", "valor"}:
                raise ValueError(f"Estrutura JSON inesperada em {path.name}; revisar contrato.")
            if any(value is not None and not isinstance(value, str) for value in record.values()):
                raise ValueError(f"Tipos JSON inesperados em {path.name}; revisar contrato.")
            # Sem converter datas ou números, nem eliminar duplicatas da fonte.
            rows.append((str(entry["codigo"]), record["data"], record["valor"]))
        batches.append(SourceBatch(
            "raw_macro_bcb", MACRO_COLUMNS, rows, source_name(path), checksum,
            {"manifesto": manifest, "manifesto_sha256": hashlib.sha256(manifest_content).hexdigest()},
        ))
    return batches


def resolve_bcb_folder(folder: Path | None) -> Path:
    if folder is not None:
        return folder
    candidates = sorted((RAW_DIR / "bcb").glob("*/manifesto.json"))
    if len(candidates) != 1:
        raise ValueError("Informe --bcb-dir: é necessário selecionar uma única coleta do BCB.")
    return candidates[0].parent


def create_tables(cursor) -> None:
    cursor.execute("SELECT 1 FROM pg_namespace WHERE nspname = 'bronze'")
    if cursor.fetchone() is None:
        raise ValueError("Schema bronze ausente. Execute src.database.inicializar_banco primeiro.")
    for table, columns in (("raw_credito", CREDIT_COLUMNS), ("raw_macro_bcb", MACRO_COLUMNS)):
        definitions = [sql.SQL("{} TEXT").format(sql.Identifier(column)) for column in columns]
        cursor.execute(sql.SQL("CREATE TABLE IF NOT EXISTS bronze.{} ({}, "
            "_ingested_at TIMESTAMPTZ NOT NULL, _source_file TEXT NOT NULL, "
            "_source_sha256 TEXT NOT NULL, _source_row_number BIGINT NOT NULL)").format(
                sql.Identifier(table), sql.SQL(", ").join(definitions)
            ))
    # Registro de controle, sem chave de negócio imposta aos dados brutos.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bronze.ingestion_files (
            target_table TEXT NOT NULL,
            _source_file TEXT NOT NULL,
            _source_sha256 TEXT NOT NULL,
            row_count BIGINT NOT NULL CHECK (row_count >= 0),
            _ingested_at TIMESTAMPTZ NOT NULL,
            source_metadata JSONB NOT NULL,
            PRIMARY KEY (target_table, _source_file, _source_sha256)
        )
    """)


def load_batch(cursor, batch: SourceBatch, ingested_at) -> int:
    key = (batch.table, batch.source_file, batch.checksum)
    cursor.execute("SELECT row_count FROM bronze.ingestion_files "
                   "WHERE target_table=%s AND _source_file=%s AND _source_sha256=%s", key)
    registered = cursor.fetchone()
    if registered is not None:
        cursor.execute(sql.SQL("SELECT count(*) FROM bronze.{} "
            "WHERE _source_file=%s AND _source_sha256=%s").format(sql.Identifier(batch.table)), key[1:])
        if cursor.fetchone()[0] != registered[0] or registered[0] != len(batch.rows):
            raise ValueError("Controle de carga e contagem da tabela divergentes; revisar antes de recarregar.")
        print(f"Já carregado; preservado: {batch.source_file} ({registered[0]} registros)")
        return 0

    rows = [row + (ingested_at, batch.source_file, batch.checksum, number)
            for number, row in enumerate(batch.rows, start=1)]
    statement = sql.SQL("INSERT INTO bronze.{} ({}) VALUES %s").format(
        sql.Identifier(batch.table),
        sql.SQL(", ").join(map(sql.Identifier, batch.columns + AUDIT_COLUMNS)),
    )
    execute_values(cursor, statement, rows, page_size=1000)
    cursor.execute(sql.SQL("SELECT count(*) FROM bronze.{} "
        "WHERE _source_file=%s AND _source_sha256=%s").format(sql.Identifier(batch.table)), key[1:])
    if cursor.fetchone()[0] != len(batch.rows):
        raise ValueError("A quantidade inserida difere da fonte; a transação será desfeita.")
    cursor.execute("INSERT INTO bronze.ingestion_files "
        "(target_table, _source_file, _source_sha256, row_count, _ingested_at, source_metadata) "
        "VALUES (%s,%s,%s,%s,%s,%s)", (*key, len(batch.rows), ingested_at, Json(batch.metadata)))
    return len(batch.rows)


def carregar_bronze(credit_file: Path = RAW_DIR / "credit_risk_dataset.csv",
                    bcb_dir: Path | None = None, database: str | None = None) -> dict[str, int]:
    # Ler e conferir os arquivos antes de alterar o banco.
    batches = [read_credit(credit_file), *read_macro(resolve_bcb_folder(bcb_dir))]
    inserted = {"raw_credito": 0, "raw_macro_bcb": 0}
    with closing(psycopg2.connect(**get_db_config(database))) as connection:
        with connection:
            with connection.cursor() as cursor:
                # Serializa cargas concorrentes que utilizem este mesmo carregador.
                cursor.execute("SELECT pg_advisory_xact_lock(hashtext('risco_credito_bronze_load'))")
                create_tables(cursor)
                cursor.execute("SELECT transaction_timestamp()")
                ingested_at = cursor.fetchone()[0]
                for batch in batches:
                    inserted[batch.table] += load_batch(cursor, batch, ingested_at)
    # A confirmação só aparece depois do commit da transação inteira.
    print(f"Carga confirmada. Novas linhas: {inserted}")
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--credit-file", type=Path, default=RAW_DIR / "credit_risk_dataset.csv")
    parser.add_argument("--bcb-dir", type=Path, help="Pasta da coleta que contém manifesto.json")
    args = parser.parse_args()
    try:
        carregar_bronze(args.credit_file, args.bcb_dir)
    except (psycopg2.Error, ValueError, KeyError, TypeError, OSError, csv.Error) as exc:
        print(f"Falha na carga Bronze: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
