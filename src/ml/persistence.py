"""Scores por chave técnica, com validação e transação atômica."""

import numpy as np
import psycopg2
from psycopg2.extras import execute_values, Json

from src.database.config import get_db_config


def classificar_faixas(probabilidades):
    p = np.asarray(probabilidades, dtype=float)
    if not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
        raise ValueError("Probabilidades devem ser finitas e pertencer a [0,1].")
    return np.where(p < 0.20, "Baixo", np.where(p < 0.50, "Médio", "Alto"))


def salvar_scores(frame, probabilidades, particoes, manifest):
    p = np.asarray(probabilidades, dtype=float)
    faixas = classificar_faixas(p)
    if len(p) != len(frame) or len(particoes) != len(frame):
        raise ValueError("Previsões sem correspondência com a origem.")
    if frame.id_registro_credito.isna().any() or frame.id_registro_credito.duplicated().any():
        raise ValueError("Chave inválida para persistência.")
    con = psycopg2.connect(**get_db_config())
    try:
        with con, con.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS ml_outputs.execucoes_modelo (
                    run_id text PRIMARY KEY, data_execucao timestamptz NOT NULL,
                    manifesto jsonb NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS gold.score_clientes (
                    id_registro_credito text PRIMARY KEY,
                    probabilidade_default double precision NOT NULL CHECK
                        (probabilidade_default >= 0 AND probabilidade_default <= 1),
                    faixa_risco text NOT NULL CHECK (faixa_risco IN ('Baixo','Médio','Alto')),
                    data_execucao timestamptz NOT NULL,
                    run_id text NOT NULL REFERENCES ml_outputs.execucoes_modelo(run_id),
                    modelo text NOT NULL, estrategia_balanceamento text NOT NULL,
                    metodo_validacao text NOT NULL,
                    limiar_classificacao double precision NOT NULL,
                    classificacao_default smallint NOT NULL CHECK (classificacao_default IN (0,1)),
                    particao_avaliacao text NOT NULL,
                    _source_file text NOT NULL, _source_sha256 text NOT NULL
                )
            """)
            cur.execute("CREATE TEMP TABLE entrada_scores (id text PRIMARY KEY) ON COMMIT DROP")
            execute_values(cur, "INSERT INTO entrada_scores VALUES %s", [(str(i),) for i in frame.id_registro_credito])
            cur.execute("""SELECT count(*) FROM entrada_scores e LEFT JOIN gold.fct_contratos f
                           ON f.id_registro_credito=e.id WHERE f.id_registro_credito IS NULL""")
            if cur.fetchone()[0]:
                raise ValueError("Score não corresponde a um registro da fato atual.")
            cur.execute("INSERT INTO ml_outputs.execucoes_modelo VALUES (%s,%s,%s)",
                        (manifest["run_id"], manifest["data_execucao"], Json(manifest)))
            winner = manifest["vencedor"]
            threshold = float(winner["limiar"])
            rows = [
                (str(row.id_registro_credito), float(p[i]), str(faixas[i]), manifest["data_execucao"],
                 manifest["run_id"], winner["modelo"], winner["amostragem"], winner["validacao"], threshold,
                 int(p[i] >= threshold), str(particoes[i]), str(row._source_file), str(row._source_sha256))
                for i, (_, row) in enumerate(frame.iterrows())
            ]
            execute_values(cur, """
                INSERT INTO gold.score_clientes (
                    id_registro_credito, probabilidade_default, faixa_risco, data_execucao,
                    run_id, modelo, estrategia_balanceamento, metodo_validacao,
                    limiar_classificacao, classificacao_default, particao_avaliacao,
                    _source_file, _source_sha256
                ) VALUES %s
                ON CONFLICT (id_registro_credito) DO UPDATE SET
                    probabilidade_default=EXCLUDED.probabilidade_default,
                    faixa_risco=EXCLUDED.faixa_risco, data_execucao=EXCLUDED.data_execucao,
                    run_id=EXCLUDED.run_id, modelo=EXCLUDED.modelo,
                    estrategia_balanceamento=EXCLUDED.estrategia_balanceamento,
                    metodo_validacao=EXCLUDED.metodo_validacao,
                    limiar_classificacao=EXCLUDED.limiar_classificacao,
                    classificacao_default=EXCLUDED.classificacao_default,
                    particao_avaliacao=EXCLUDED.particao_avaliacao,
                    _source_file=EXCLUDED._source_file, _source_sha256=EXCLUDED._source_sha256
            """, rows, page_size=1000)
            cur.execute("SELECT count(*) FROM gold.score_clientes WHERE run_id=%s", (manifest["run_id"],))
            if cur.fetchone()[0] != len(frame):
                raise ValueError("Contagem de scores não reconciliou; transação cancelada.")
    finally:
        con.close()
