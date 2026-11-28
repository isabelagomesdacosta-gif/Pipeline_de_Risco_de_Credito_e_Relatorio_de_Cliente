"""Cria o banco e seus schemas e remove public somente quando estiver vazio.

Referência didática: conexao_postgresql/02_criar_banco.py, do repositório
clebsonsouza-ctrl/analise_dados_python_t7.
"""

from contextlib import closing

import psycopg2
from psycopg2 import sql

from .config import get_db_config, get_maintenance_database


SCHEMAS = ("bronze", "silver", "gold", "ml_outputs")


def criar_banco() -> str:
    """Conecta ao banco administrativo e cria o banco do projeto se necessário."""
    nome_banco = get_db_config()["dbname"]
    banco_administrativo = get_maintenance_database()
    if nome_banco in {banco_administrativo, "template0", "template1"}:
        raise ValueError("Use um banco de projeto separado dos bancos administrativos.")

    with closing(psycopg2.connect(**get_db_config(banco_administrativo))) as conexao:
        # CREATE DATABASE não pode ser executado dentro de uma transação.
        conexao.autocommit = True
        with conexao.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (nome_banco,))
            if cursor.fetchone():
                print(f"O banco {nome_banco} já existe; preservado.")
            else:
                cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nome_banco)))
                print(f"Banco {nome_banco} criado com sucesso.")
    return nome_banco


def criar_schemas(nome_banco: str) -> list[str]:
    """Remove public vazio e cria os schemas na mesma transação."""
    if nome_banco in {get_maintenance_database(), "template0", "template1"}:
        raise ValueError("Use um banco de projeto separado dos bancos administrativos.")
    with closing(psycopg2.connect(**get_db_config(nome_banco))) as conexao:
        with conexao:
            with conexao.cursor() as cursor:
                # RESTRICT impede a exclusão se houver objetos ou dependências.
                # Em caso de falha, o contexto da conexão desfaz a transação.
                try:
                    cursor.execute("DROP SCHEMA IF EXISTS public RESTRICT;")
                except psycopg2.errors.DependentObjectsStillExist as exc:
                    raise RuntimeError(
                        "O schema public contém objetos ou dependências; "
                        "a inicialização foi interrompida sem removê-los. "
                        "Revise esses objetos manualmente antes de executar novamente."
                    ) from exc
                for schema in SCHEMAS:
                    cursor.execute(
                        sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema))
                    )
                cursor.execute(
                    "SELECT schema_name FROM information_schema.schemata "
                    "WHERE schema_name = ANY(%s) ORDER BY schema_name;",
                    (list(SCHEMAS),),
                )
                encontrados = [row[0] for row in cursor.fetchall()]
                if set(encontrados) != set(SCHEMAS):
                    raise RuntimeError("Nem todos os schemas foram encontrados na verificação.")
    return encontrados


def main() -> None:
    nome_banco = criar_banco()
    schemas = criar_schemas(nome_banco)
    print("Schema public ausente; nenhum objeto existente foi excluído.")
    print(f"Schemas confirmados em {nome_banco}: {', '.join(schemas)}")
    print("Inicialização concluída. Nenhuma tabela ou dado foi carregado.")


if __name__ == "__main__":
    try:
        main()
    except (psycopg2.Error, ValueError, RuntimeError) as exc:
        raise SystemExit(f"Falha na inicialização. Confira conexão e permissões. Detalhe: {exc}") from exc
