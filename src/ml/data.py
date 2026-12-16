"""Leitura consistente da ABT e divisão estratificada com grupos exclusivos."""

import numpy as np
import pandas as pd
import yaml
from sklearn.model_selection import StratifiedGroupKFold
from sqlalchemy import URL, create_engine, text

from src.database.config import PROJECT_ROOT, get_db_config

BASE_NUMERICAS = ["idade_anos", "renda_anual", "tempo_emprego_anos", "valor_emprestimo", "tempo_historico_credito_anos"]
CATEGORICAS = ["situacao_moradia", "finalidade_emprestimo", "historico_inadimplencia"]
DERIVADAS = ["emprestimo_renda_proporcao_calculada", "renda_anual_log1p", "valor_emprestimo_log1p", "proporcao_x_consolidacao"]
FEATURES = BASE_NUMERICAS + CATEGORICAS + DERIVADAS


def carregar_abt(checksum=None):
    schema = yaml.safe_load((PROJECT_ROOT / "dbt_project/models/gold/schema.yml").read_text(encoding="utf-8"))
    policy = next(m for m in schema["models"] if m["name"] == "abt_credito")["config"]["meta"]
    if set(policy["feature_columns"]) != set(FEATURES) or policy["target_column"] != "flag_inadimplente":
        raise ValueError("A política da ABT mudou; revise a seleção de preditores antes de treinar.")
    config = get_db_config()
    engine = create_engine(URL.create("postgresql+psycopg2", username=config["user"], password=config.get("password"),
                                     host=config["host"], port=config["port"], database=config["dbname"]))
    try:
        with engine.connect() as con, con.begin():
            con.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            versions = pd.read_sql_query(text("SELECT DISTINCT _source_file, _source_sha256 FROM gold.abt_credito"), con)
            if checksum:
                versions = versions.loc[versions._source_sha256.eq(checksum)]
            if len(versions) != 1:
                raise ValueError("Selecione exatamente uma versão de crédito com --source-sha256.")
            params = {"arquivo": versions.iloc[0]._source_file, "sha": versions.iloc[0]._source_sha256}
            # Colunas explícitas: metadados e alvo não são automaticamente preditores.
            cols = ["id_registro_credito", "_grupo_avaliacao", "_source_file", "_source_sha256", "_source_row_number",
                    "flag_inadimplente", *FEATURES]
            frame = pd.read_sql_query(text("SELECT " + ", ".join(cols) + " FROM gold.abt_credito "
                                          "WHERE _source_file=:arquivo AND _source_sha256=:sha ORDER BY _source_row_number"),
                                      con, params=params, coerce_float=False)
    finally:
        engine.dispose()
    if frame.empty or frame.id_registro_credito.isna().any() or frame.id_registro_credito.duplicated().any():
        raise ValueError("ABT vazia ou chaves inválidas.")
    if frame._grupo_avaliacao.isna().any() or not frame.flag_inadimplente.isin([0, 1]).all():
        raise ValueError("Grupo de avaliação ou alvo inválido.")
    for col in BASE_NUMERICAS + DERIVADAS:
        frame[col] = pd.to_numeric(frame[col], errors="raise").astype(float)
    for col in CATEGORICAS:
        frame[col] = frame[col].astype(object)
    if np.isinf(frame[BASE_NUMERICAS + DERIVADAS].to_numpy()).any():
        raise ValueError("Preditores não finitos.")
    if frame[["renda_anual", "valor_emprestimo"]].isna().any().any() or not frame.renda_anual.gt(0).all() or not frame.valor_emprestimo.gt(0).all():
        raise ValueError("Renda/montante ausente ou inválido impede recomputar as features.")
    frame["flag_inadimplente"] = frame.flag_inadimplente.astype(int)
    return frame, policy


def dividir_dados(y, groups, seed=42):
    """Aproxima 51,2/12,8/16/20%; nunca separa ocorrências do mesmo grupo."""
    y, groups = np.asarray(y), np.asarray(groups)
    indices = np.arange(len(y))

    def separar(idx, random_state):
        splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=random_state)
        a, b = next(splitter.split(np.zeros(len(idx)), y[idx], groups[idx]))
        return idx[a], idx[b]

    desenvolvimento, teste = separar(indices, seed)
    treino_total, validacao = separar(desenvolvimento, seed + 1)
    treino, calibracao = separar(treino_total, seed + 2)
    parts = {"treino": treino, "calibracao": calibracao, "validacao": validacao, "teste": teste}
    if len(np.unique(np.concatenate(list(parts.values())))) != len(y):
        raise ValueError("Divisão não cobre todas as linhas exatamente uma vez.")
    for name, idx in parts.items():
        if set(y[idx]) != {0, 1}:
            raise ValueError(f"Partição {name} sem ambas as classes.")
        for other, jdx in parts.items():
            if name != other and set(groups[idx]).intersection(groups[jdx]):
                raise ValueError("Grupo compartilhado entre partições.")
    return parts
