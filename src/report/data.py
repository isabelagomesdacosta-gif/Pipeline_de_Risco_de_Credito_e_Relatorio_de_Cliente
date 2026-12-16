"""Consultas parametrizadas e somente leitura às tabelas gold.*."""

import re
from contextlib import contextmanager
from datetime import datetime, timezone

import psycopg2
from psycopg2.extras import RealDictCursor

from src.database.config import get_db_config


class RelatorioErro(ValueError):
    pass


@contextmanager
def conectar_gold():
    con = psycopg2.connect(**get_db_config())
    try:
        con.set_session(readonly=True, isolation_level="REPEATABLE READ")
        with con, con.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SET LOCAL statement_timeout = '15000ms'")
            yield cursor
    finally:
        con.close()


def versoes(cursor):
    cursor.execute("""SELECT _source_file, _source_sha256, count(*) AS registros
                      FROM gold.fct_contratos GROUP BY 1,2 ORDER BY 1,2""")
    return [dict(r) for r in cursor.fetchall()]


def selecionar_versao(cursor, checksum=None, arquivo=None):
    options = versoes(cursor)
    matches = [r for r in options if (not checksum or r["_source_sha256"] == checksum)
               and (not arquivo or r["_source_file"] == arquivo)]
    if len(matches) != 1:
        raise RelatorioErro("Selecione uma única versão por --source-sha256 e, se necessário, --source-file.")
    return matches[0]


def tem_scores(cursor):
    # Consulta de existência no catálogo; nenhum dado de negócio fora da Gold.
    cursor.execute("SELECT to_regclass('gold.score_clientes') IS NOT NULL AS existe")
    return cursor.fetchone()["existe"]


def score_cte(existe):
    if existe:
        return "SELECT * FROM gold.score_clientes"
    return """SELECT null::text AS id_registro_credito, null::float8 AS probabilidade_default,
        null::text AS faixa_risco, null::timestamptz AS data_execucao, null::text AS run_id,
        null::text AS modelo, null::text AS estrategia_balanceamento, null::text AS metodo_validacao,
        null::float8 AS limiar_classificacao, null::text AS particao_avaliacao,
        null::text AS _source_file, null::text AS _source_sha256 WHERE false"""


SCORE_VALIDO = """s._source_file=f._source_file AND s._source_sha256=f._source_sha256
    AND s.probabilidade_default BETWEEN 0 AND 1 AND s.data_execucao IS NOT NULL
    AND NULLIF(s.run_id,'') IS NOT NULL AND s.faixa_risco=CASE WHEN s.probabilidade_default<.2 THEN 'Baixo'
        WHEN s.probabilidade_default<.5 THEN 'Médio' ELSE 'Alto' END"""


def listar_clientes(checksum=None, arquivo=None, faixa=None, busca=None, limite=20):
    if faixa and faixa not in ("Baixo", "Médio", "Alto", "Não avaliado"):
        raise RelatorioErro("Faixa inválida.")
    if busca and not re.fullmatch(r"[a-fA-F0-9]{1,32}", busca):
        raise RelatorioErro("Busque pelo número de origem ou por um prefixo da chave hexadecimal.")
    limite = max(1, min(int(limite), 100))
    with conectar_gold() as cursor:
        v = selecionar_versao(cursor, checksum, arquivo)
        sql = f"""WITH scores AS ({score_cte(tem_scores(cursor))})
            SELECT f.id_registro_credito, f._source_row_number AS linha_origem,
                f.finalidade_emprestimo_descricao, s.probabilidade_default,
                CASE WHEN {SCORE_VALIDO} THEN s.faixa_risco ELSE 'Não avaliado' END AS faixa
            FROM gold.fct_contratos f LEFT JOIN scores s USING(id_registro_credito)
            WHERE f._source_file=%(arquivo)s AND f._source_sha256=%(sha)s
            AND (%(busca)s IS NULL OR f.id_registro_credito LIKE %(prefixo)s
                 OR f._source_row_number::text=%(busca)s)
        """
        # Filtra pelo resultado validado, não pela simples existência de uma previsão.
        cursor.execute("SELECT * FROM (" + sql + ") lista WHERE (%(faixa)s IS NULL OR faixa=%(faixa)s) "
                       "ORDER BY linha_origem LIMIT %(limite)s", {
                           "arquivo": v["_source_file"], "sha": v["_source_sha256"], "busca": busca,
                           "prefixo": (busca.lower() + "%") if busca else None, "faixa": faixa, "limite": limite,
                       })
        return v, [dict(r) for r in cursor.fetchall()]


def carregar_relatorio(cliente=None, linha=None, checksum=None, arquivo=None):
    if cliente and not re.fullmatch(r"[a-fA-F0-9]{32}", cliente):
        raise RelatorioErro("A chave do cliente precisa ter 32 caracteres hexadecimais.")
    if cliente and linha is not None:
        raise RelatorioErro("Informe chave ou número de origem, não ambos.")
    if linha is not None and int(linha) < 1:
        raise RelatorioErro("O número de origem deve ser positivo.")
    with conectar_gold() as cursor:
        v = selecionar_versao(cursor, checksum, arquivo)
        cte = score_cte(tem_scores(cursor))
        cursor.execute(f"""WITH scores AS ({cte})
            SELECT f.*, d.idade_anos, d.faixa_etaria, d.renda_anual, d.faixa_renda_anual,
                d.situacao_moradia_descricao, d.tempo_emprego_anos, d.tempo_emprego_imputado,
                d.tempo_historico_credito_anos, d.historico_inadimplencia_descricao,
                s.id_registro_credito AS id_score, s.probabilidade_default,
                s.faixa_risco AS faixa_risco_score, s.data_execucao, s.run_id, s.modelo,
                s.estrategia_balanceamento, s.metodo_validacao, s.limiar_classificacao,
                s.particao_avaliacao, s._source_file AS score_source_file, s._source_sha256 AS score_sha256
            FROM gold.fct_contratos f JOIN gold.dim_clientes d
                ON d.id_perfil_credito=f.id_perfil_credito AND d._source_sha256=f._source_sha256
                AND d._source_file=f._source_file
            LEFT JOIN scores s USING(id_registro_credito)
            WHERE f._source_file=%(arquivo)s AND f._source_sha256=%(sha)s
                AND (%(cliente)s IS NULL OR f.id_registro_credito=%(cliente)s)
                AND (%(linha)s IS NULL OR f._source_row_number=%(linha)s)
            ORDER BY f._source_row_number LIMIT 1
        """, {"arquivo": v["_source_file"], "sha": v["_source_sha256"],
               "cliente": cliente.lower() if cliente else None, "linha": linha})
        found = cursor.fetchone()
        if not found:
            raise RelatorioErro("Cliente não encontrado nesta versão. Consulte a lista de registros elegíveis.")
        pessoa = dict(found)
        params = {"arquivo": v["_source_file"], "sha": v["_source_sha256"], "run": pessoa.get("run_id")}
        cursor.execute("SELECT * FROM gold.agg_carteira WHERE _source_file=%(arquivo)s AND _source_sha256=%(sha)s", params)
        agregado = cursor.fetchall()
        if len(agregado) != 1 or agregado[0]["quantidade_registros"] != v["registros"]:
            raise RelatorioErro("Agregado da carteira ausente ou desatualizado. Reconstrua e teste a Gold.")
        carteira = dict(agregado[0])
        cursor.execute(f"""WITH scores AS ({cte}) SELECT
                count(*) AS registros_perfis,
                avg(d.idade_anos) AS idade_media, avg(d.renda_anual) AS renda_media,
                avg(d.tempo_emprego_anos) AS emprego_medio,
                avg(f.emprestimo_renda_proporcao_calculada) AS proporcao_media,
                count(*) FILTER(WHERE {SCORE_VALIDO}) AS registros_com_score,
                count(*) FILTER(WHERE {SCORE_VALIDO} AND s.run_id=%(run)s) AS scores_mesma_execucao,
                avg(s.probabilidade_default) FILTER(WHERE {SCORE_VALIDO} AND s.run_id=%(run)s)
                    AS probabilidade_media
            FROM gold.fct_contratos f JOIN gold.dim_clientes d
                ON d.id_perfil_credito=f.id_perfil_credito AND d._source_file=f._source_file
                AND d._source_sha256=f._source_sha256
            LEFT JOIN scores s USING(id_registro_credito)
            WHERE f._source_file=%(arquivo)s AND f._source_sha256=%(sha)s
        """, params)
        carteira.update(dict(cursor.fetchone()))
        if carteira["registros_perfis"] != v["registros"]:
            raise RelatorioErro("Perfis e contratos não reconciliam nesta versão. Revise a Gold.")
        cursor.execute("""WITH versoes AS (
                SELECT *, row_number() OVER(PARTITION BY codigo_serie,data_referencia
                    ORDER BY _ingested_at DESC,_source_sha256 DESC,id_observacao_macro) AS versao
                FROM gold.contexto_macro_mensal WHERE codigo_serie IN (4390,433,21082)
            ), recentes AS (
                SELECT *, row_number() OVER(PARTITION BY codigo_serie ORDER BY data_referencia DESC) AS ordem
                FROM versoes WHERE versao=1
            ) SELECT codigo_serie,indicador,unidade,data_referencia,valor_indicador_percentual,
                _ingested_at,_source_file,_source_sha256 FROM recentes WHERE ordem<=12
              ORDER BY codigo_serie,data_referencia""")
        macro = [dict(r) for r in cursor.fetchall()]
    return {"cliente": pessoa, "carteira": carteira, "macro": macro,
            "gerado_em": datetime.now(timezone.utc)}
