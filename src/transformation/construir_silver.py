"""Executa os modelos Silver no PostgreSQL configurado para o projeto."""

import os

from src.database.config import PROJECT_ROOT, get_db_config


def main() -> None:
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
        result = dbtRunner().invoke([
            "run", "--project-dir", project_dir, "--profiles-dir", project_dir,
            "--select", "credito_tratado", "macro_mensal",
            "credito_deduplicado", "credito_validado", "credito_rejeitado_qualidade",
            "credito_imputado_analise",
        ])
        if not result.success:
            raise SystemExit("Falha na construção da Silver; consulte o resultado do dbt.")
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


if __name__ == "__main__":
    main()
