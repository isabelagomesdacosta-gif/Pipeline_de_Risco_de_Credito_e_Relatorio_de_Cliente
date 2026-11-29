"""Testa conexão no banco administrativo antes de criar o banco do projeto.

Referência didática: conexao_postgresql/01_teste_conexao.py, do repositório
clebsonsouza-ctrl/analise_dados_python_t7. Executar como módulo a partir da raiz.
"""

from contextlib import closing

import psycopg2

from .config import get_db_config, get_maintenance_database


def testar_conexao() -> tuple:
    config = get_db_config(get_maintenance_database())
    with closing(psycopg2.connect(**config)) as conexao:
        with conexao.cursor() as cursor:
            # O cursor envia a consulta ao servidor e recebe seu resultado.
            cursor.execute("SELECT current_database(), current_user, version();")
            return cursor.fetchone()


if __name__ == "__main__":
    try:
        banco, usuario, versao = testar_conexao()
        print(f"Conexão confirmada: banco={banco}, usuário={usuario}")
        print(versao)
    except (psycopg2.Error, ValueError) as exc:
        raise SystemExit(f"Falha na conexão. Confira PostgreSQL e .env. Detalhe: {exc}") from exc
