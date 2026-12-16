"""Constrói e testa os modelos Gold implementados no PostgreSQL do projeto."""

import argparse
import os

from src.database.config import PROJECT_ROOT, get_db_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="Testa os modelos Gold existentes, sem reconstruí-los.")
    args = parser.parse_args()
    from dbt.cli.main import dbtRunner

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
        result = dbtRunner().invoke([
            "test" if args.test else "build",
            "--project-dir", project_dir, "--profiles-dir", project_dir,
            "--select", "dim_clientes", "fct_contratos", "agg_carteira", "contexto_macro_mensal",
        ])
        if not result.success:
            raise SystemExit("Falha na construção ou validação da Gold; consulte o resultado do dbt.")
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


if __name__ == "__main__":
    main()
