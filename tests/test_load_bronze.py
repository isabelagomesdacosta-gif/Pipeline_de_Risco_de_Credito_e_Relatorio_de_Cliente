"""Integração da carga Bronze em bancos temporários, sem alterar financeiro."""

import csv
import hashlib
import json
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import psycopg2
from psycopg2 import sql

from src.database.config import get_db_config, get_maintenance_database
from src.ingestion.load_bronze import CREDIT_COLUMNS, carregar_bronze, read_macro


def make_sources(folder: Path) -> tuple[Path, Path]:
    credit = folder / "credito.csv"
    # Duplicata, idade e emprego anômalos, renda zero e campo vazio intencionais.
    row = ["150", "0", "RENT", "200", "PERSONAL", "A", "1000", "", "1", "0.1", "N", "2"]
    with credit.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(CREDIT_COLUMNS)
        writer.writerows([row, row])
    bcb = folder / "bcb"
    bcb.mkdir()
    manifest = {"coletado_em_utc": "2026-11-29T12:00:00Z", "series": []}
    for code in (4390, 433, 21082):
        content = b'[{"data":"01/01/2020","valor":"1.00"},{"data":"01/01/2020","valor":"1.00"}]'
        filename = f"sgs_{code}.json"
        (bcb / filename).write_bytes(content)
        manifest["series"].append({"codigo": code, "arquivo": filename, "registros": 2,
            "sha256": hashlib.sha256(content).hexdigest(), "url": f"https://api.bcb.gov.br/sgs/{code}"})
    (bcb / "manifesto.json").write_text(json.dumps(manifest), encoding="utf-8")
    return credit, bcb


class ManifestTests(unittest.TestCase):
    def test_rejects_file_modified_after_collection(self):
        with tempfile.TemporaryDirectory() as folder:
            _, bcb = make_sources(Path(folder))
            (bcb / "sgs_4390.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Checksum divergente"):
                read_macro(bcb)


@unittest.skipUnless(os.getenv("RUN_POSTGRES_TESTS") == "1", "Requer RUN_POSTGRES_TESTS=1")
class LoadBronzeIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.banco = "test_risco_bronze_" + uuid4().hex
        with closing(psycopg2.connect(**get_db_config(get_maintenance_database()))) as connection:
            connection.autocommit = True
            with connection.cursor() as cursor:
                cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.banco)))
        self.addCleanup(self.drop_test_database)
        self.query("CREATE SCHEMA bronze")
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.credit, self.bcb = make_sources(Path(temporary.name))

    def drop_test_database(self):
        if not self.banco.startswith("test_risco_bronze_") or len(self.banco) != 50:
            raise RuntimeError("Nome inesperado; exclusão do banco de teste cancelada.")
        with closing(psycopg2.connect(**get_db_config(get_maintenance_database()))) as connection:
            connection.autocommit = True
            with connection.cursor() as cursor:
                cursor.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(self.banco)))

    def query(self, statement, params=None):
        with closing(psycopg2.connect(**get_db_config(self.banco))) as connection:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute(statement, params)
                    return cursor.fetchall() if cursor.description else None

    def test_preserves_source_values_duplicates_and_audit_on_rerun(self):
        expected = {"raw_credito": 2, "raw_macro_bcb": 6}
        self.assertEqual(carregar_bronze(self.credit, self.bcb, self.banco), expected)
        before = self.query("SELECT _ingested_at, _source_file, _source_sha256, _source_row_number, "
                            "person_age, person_income, person_emp_length, loan_int_rate "
                            "FROM bronze.raw_credito ORDER BY _source_row_number")
        self.assertEqual([row[4:] for row in before], [("150", "0", "200", "")] * 2)
        self.assertEqual([row[3] for row in before], [1, 2])
        self.assertTrue(all(row[0].tzinfo is not None for row in before))
        self.assertEqual(carregar_bronze(self.credit, self.bcb, self.banco),
                         {"raw_credito": 0, "raw_macro_bcb": 0})
        after = self.query("SELECT _ingested_at, _source_file, _source_sha256, _source_row_number, "
                           "person_age, person_income, person_emp_length, loan_int_rate "
                           "FROM bronze.raw_credito ORDER BY _source_row_number")
        self.assertEqual(after, before)
        self.assertEqual(self.query("SELECT count(*) FROM bronze.ingestion_files"), [(4,)])
        self.assertEqual(self.query("SELECT count(*) FROM bronze.raw_macro_bcb"), [(6,)])

    def test_file_new_version_is_appended_without_replacing_old_rows(self):
        carregar_bronze(self.credit, self.bcb, self.banco)
        text = self.credit.read_text(encoding="utf-8").replace("150", "151")
        self.credit.write_text(text, encoding="utf-8")
        self.assertEqual(carregar_bronze(self.credit, self.bcb, self.banco),
                         {"raw_credito": 2, "raw_macro_bcb": 0})
        self.assertEqual(self.query("SELECT person_age, count(*) FROM bronze.raw_credito "
                                    "GROUP BY person_age ORDER BY person_age"), [("150", 2), ("151", 2)])

    def test_failed_second_insert_rolls_back_credit_and_control(self):
        from psycopg2.extras import execute_values

        calls = 0

        def fail_on_second_batch(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("Falha simulada depois de inserir crédito")
            return execute_values(*args, **kwargs)

        with patch("src.ingestion.load_bronze.execute_values", side_effect=fail_on_second_batch):
            with self.assertRaisesRegex(RuntimeError, "Falha simulada"):
                carregar_bronze(self.credit, self.bcb, self.banco)
        self.assertEqual(self.query("SELECT tablename FROM pg_tables WHERE schemaname='bronze'"), [])

    def test_detects_missing_rows_in_registered_load(self):
        carregar_bronze(self.credit, self.bcb, self.banco)
        self.query("DELETE FROM bronze.raw_credito WHERE _source_row_number=1")
        with self.assertRaisesRegex(ValueError, "contagem da tabela divergentes"):
            carregar_bronze(self.credit, self.bcb, self.banco)


if __name__ == "__main__":
    unittest.main()
