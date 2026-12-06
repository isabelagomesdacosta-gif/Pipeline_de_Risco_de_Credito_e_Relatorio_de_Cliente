"""Executa os modelos Silver no PostgreSQL configurado para o projeto."""

import argparse
import os

from src.database.config import PROJECT_ROOT, get_db_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    tests = parser.add_mutually_exclusive_group()
    tests.add_argument(
        "--test", action="store_true",
        help="Executa somente os testes de chaves Silver, sem recriar as views.",
    )
    tests.add_argument(
        "--test-categorias", action="store_true",
        help="Executa somente os testes de valores categóricos aceitos.",
    )
    tests.add_argument(
        "--test-faixas", action="store_true",
        help="Executa somente os testes de domínio numérico da Silver.",
    )
    args = parser.parse_args()
    from dbt.cli.main import dbtRunner

    # Reutiliza a configuração existente, sem imprimir ou gravar a senha.
    config = get_db_config()
    environment = {
        "POSTGRES_HOST": str(config["host"]),
        "POSTGRES_PORT": str(config["port"]),
        "POSTGRES_USER": str(config["user"]),
        "POSTGRES_DB": str(config["dbname"]),
        "DBT_ENV_SECRET_POSTGRES_PASSWORD": config.get("password", ""),
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
    }
    previous = {key: os.environ.get(key) for key in environment}
    os.environ.update(environment)
    try:
        project_dir = str(PROJECT_ROOT / "dbt_project")
        if args.test:
            selection = ["tag:chaves_silver"]
        elif args.test_categorias:
            selection = ["tag:categorias_silver"]
        elif args.test_faixas:
            selection = ["tag:faixas_silver"]
        else:
            selection = [
                "credito_tratado", "macro_mensal", "credito_deduplicado",
                "credito_validado", "credito_rejeitado_qualidade", "credito_imputado_analise",
            ]
        result = dbtRunner().invoke([
            "test" if args.test or args.test_categorias or args.test_faixas else "run",
            "--project-dir", project_dir, "--profiles-dir", project_dir,
            "--select", *selection,
        ])
        if not result.success:
            raise SystemExit("Falha na execução da Silver; consulte o resultado do dbt.")
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


if __name__ == "__main__":
    main()
