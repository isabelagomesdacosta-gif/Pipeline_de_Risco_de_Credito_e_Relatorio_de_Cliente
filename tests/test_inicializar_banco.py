"""Integração PostgreSQL: ativar com RUN_POSTGRES_TESTS=1, usando o .env local."""

import os
import unittest
from contextlib import closing
from uuid import uuid4

import psycopg2
from psycopg2 import sql

from src.database.config import get_db_config, get_maintenance_database
from src.database.inicializar_banco import SCHEMAS, criar_schemas


class BancoAdministrativoTests(unittest.TestCase):
    def test_rejeita_banco_administrativo_e_templates(self):
        for nome in {get_maintenance_database(), "template0", "template1"}:
            with self.subTest(banco=nome), self.assertRaises(ValueError):
                criar_schemas(nome)


@unittest.skipUnless(os.getenv("RUN_POSTGRES_TESTS") == "1", "Requer RUN_POSTGRES_TESTS=1")
class PublicSchemaIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.banco = "test_risco_public_" + uuid4().hex
        with closing(psycopg2.connect(**get_db_config(get_maintenance_database()))) as conexao:
            conexao.autocommit = True
            with conexao.cursor() as cursor:
                cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.banco)))
        # Cleanup registrado somente depois da criação bem-sucedida.
        self.addCleanup(self.remover_banco_temporario)

    def remover_banco_temporario(self):
        if not self.banco.startswith("test_risco_public_") or len(self.banco) != 50:
            raise RuntimeError("Nome inesperado de banco de teste; exclusão cancelada.")
        with closing(psycopg2.connect(**get_db_config(get_maintenance_database()))) as conexao:
            conexao.autocommit = True
            with conexao.cursor() as cursor:
                cursor.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(self.banco)))

    def consultar(self, query, params=None):
        with closing(psycopg2.connect(**get_db_config(self.banco))) as conexao:
            with conexao:
                with conexao.cursor() as cursor:
                    cursor.execute(query, params)
                    return cursor.fetchall() if cursor.description else None

    def test_remove_public_vazio_e_preserva_dados_ao_reexecutar(self):
        # Garante public vazio mesmo se o template local já não o trouxer.
        self.consultar("CREATE SCHEMA IF NOT EXISTS public;")
        self.assertEqual(set(criar_schemas(self.banco)), set(SCHEMAS))
        self.assertEqual(self.consultar("SELECT 1 FROM pg_namespace WHERE nspname='public'"), [])
        self.consultar("CREATE TABLE bronze.registro_preservado (id integer);")
        self.consultar("INSERT INTO bronze.registro_preservado VALUES (42);")
        self.assertEqual(set(criar_schemas(self.banco)), set(SCHEMAS))
        self.assertEqual(self.consultar("SELECT id FROM bronze.registro_preservado"), [(42,)])
        self.assertEqual(self.consultar("SELECT 1 FROM pg_namespace WHERE nspname='public'"), [])

    def test_public_com_objetos_interrompe_sem_excluir_dados(self):
        self.consultar("CREATE SCHEMA IF NOT EXISTS public;")
        self.consultar("CREATE TABLE public.registro_preservado (id integer);")
        self.consultar("INSERT INTO public.registro_preservado VALUES (42);")
        with self.assertRaisesRegex(RuntimeError, "contém objetos ou dependências"):
            criar_schemas(self.banco)
        self.assertEqual(self.consultar("SELECT id FROM public.registro_preservado"), [(42,)])
        self.assertEqual(
            self.consultar("SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s)", (list(SCHEMAS),)),
            [],
        )


if __name__ == "__main__":
    unittest.main()
