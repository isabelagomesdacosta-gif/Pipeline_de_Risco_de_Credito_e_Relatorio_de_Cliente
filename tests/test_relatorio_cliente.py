"""Verifica política, proteção de seleção e dados/saída do relatório."""

from contextlib import nullcontext
from datetime import date, datetime, timezone
import re
import unittest
from unittest.mock import MagicMock, patch

from src.report.data import RelatorioErro, carregar_relatorio, conectar_gold, listar_clientes
from src.report.policy import avaliar_score
from src.report.render import renderizar_relatorio


def exemplo(probabilidade=.30):
    c = {
        "id_registro_credito": "a"*32, "id_score": "a"*32,
        "_source_file": "data/raw/credito.csv", "_source_sha256": "b"*64,
        "score_source_file": "data/raw/credito.csv", "score_sha256": "b"*64,
        "_source_row_number": 1, "_ingested_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
        "probabilidade_default": probabilidade,
        "faixa_risco_score": "Baixo" if probabilidade<.2 else "Médio" if probabilidade<.5 else "Alto",
        "data_execucao": datetime(2026, 1, 2, tzinfo=timezone.utc), "run_id": "teste",
        "idade_anos": 40, "faixa_etaria": "40 a 59 anos", "renda_anual": 50000,
        "faixa_renda_anual": "Faixa de teste", "situacao_moradia_descricao": "Aluguel",
        "tempo_emprego_anos": 4, "tempo_emprego_imputado": False,
        "tempo_historico_credito_anos": 10, "historico_inadimplencia_descricao": "Não",
        "finalidade_emprestimo_descricao": "Pessoal", "valor_emprestimo": 10000,
        "taxa_juros_percentual": 10, "taxa_juros_imputada": False,
        "emprestimo_renda_proporcao_calculada": .2, "particao_avaliacao": "teste",
        "modelo": "arvore", "estrategia_balanceamento": "smotenc", "metodo_validacao": "cv_5",
        "limiar_classificacao": .42,
    }
    carteira = {"_source_file": c["_source_file"], "_source_sha256": c["_source_sha256"],
        "quantidade_registros": 10, "registros_perfis": 10, "idade_media": 35,
        "renda_media": 40000, "ticket_medio": 8000, "proporcao_media": .25,
        "registros_com_score": 10, "scores_mesma_execucao": 10,
        "probabilidade_media": .22, "taxa_inadimplencia_percentual": 20}
    macro = [{"codigo_serie": codigo, "data_referencia": date(2025,12,1), "valor_indicador_percentual": v}
             for codigo,v in ((433,.33),(4390,1.22),(21082,4.2))]
    return {"cliente": c, "carteira": carteira, "macro": macro, "gerado_em": datetime.now(timezone.utc)}


class CursorGold:
    def __init__(self, dados):
        self.dados, self.queries = dados, []

    def execute(self, sql, params=None):
        self.queries.append((sql, params))
        d = self.dados
        if "to_regclass" in sql:
            self.result = [{"existe": True}]
        elif "GROUP BY 1,2" in sql:
            self.result = [{"_source_file": d["cliente"]["_source_file"], "_source_sha256": d["cliente"]["_source_sha256"], "registros": 10}]
        elif "SELECT f.*" in sql:
            self.result = [d["cliente"]]
        elif "SELECT * FROM gold.agg_carteira" in sql or "AS registros_perfis" in sql:
            self.result = [d["carteira"]]
        elif "FROM recentes" in sql:
            self.result = d["macro"]
        else:
            raise AssertionError("Consulta inesperada")

    def fetchone(self):
        return self.result[0]

    def fetchall(self):
        return self.result


class TestRelatorioCliente(unittest.TestCase):
    def test_faixas_usam_probabilidade_sem_arredondar(self):
        for p, faixa, recomendacao in ((0,"Baixo","Aprovação automática"),(.199999,"Baixo","Aprovação automática"),
            (.2,"Médio","Análise manual / ajuste de taxa"),(.499999,"Médio","Análise manual / ajuste de taxa"),
            (.5,"Alto","Recusa"),(1,"Alto","Recusa")):
            with self.subTest(p=p):
                result = avaliar_score(exemplo(p)["cliente"])
                self.assertEqual((result.faixa,result.recomendacao),(faixa,recomendacao))

    def test_score_ausente_invalido_ou_de_outra_versao_nao_aprova(self):
        for changes in ({"id_score":None},{"probabilidade_default":None},{"probabilidade_default":float("nan")},
            {"probabilidade_default":float("inf")},{"probabilidade_default":-1},{"probabilidade_default":1.1},
            {"score_sha256":"outra"},{"score_source_file":"outro.csv"},{"data_execucao":None},
            {"run_id":None},{"run_id":""},{"faixa_risco_score":"Baixo"}):
            with self.subTest(changes=changes):
                c = exemplo()["cliente"] | changes
                result = avaliar_score(c)
                self.assertIsNone(result.probabilidade)
                self.assertEqual(result.faixa,"Não avaliado")
                self.assertIn("Análise manual",result.recomendacao)

    def test_entradas_invalidas_falham_antes_de_acessar_banco(self):
        with patch("src.report.data.conectar_gold") as connect:
            for key in ("' OR 1=1 --", "a"*31, "z"*32):
                with self.assertRaises(RelatorioErro):
                    carregar_relatorio(cliente=key)
            with self.assertRaises(RelatorioErro):
                listar_clientes(busca="<script>")
            connect.assert_not_called()

    def test_transacao_e_somente_leitura(self):
        con = MagicMock()
        with patch("src.report.data.psycopg2.connect", return_value=con):
            with conectar_gold():
                pass
        con.set_session.assert_called_once_with(readonly=True,isolation_level="REPEATABLE READ")
        con.close.assert_called_once()

    def test_consulta_dados_de_negocio_exclusivamente_da_gold(self):
        cursor = CursorGold(exemplo())
        with patch("src.report.data.conectar_gold",return_value=nullcontext(cursor)):
            result = carregar_relatorio(cliente="a"*32)
        self.assertEqual(result["cliente"]["id_registro_credito"],"a"*32)
        allowed = {"scores","versoes","recentes","gold.fct_contratos","gold.dim_clientes","gold.agg_carteira","gold.score_clientes","gold.contexto_macro_mensal"}
        for sql,params in cursor.queries:
            for table in re.findall(r"\b(?:FROM|JOIN)\s+([\w.]+)",sql,re.I):
                self.assertIn(table,allowed)
        select_params = next(params for sql,params in cursor.queries if "SELECT f.*" in sql)
        self.assertEqual(select_params["cliente"],"a"*32)

    def test_html_escapa_valores_e_distingue_contexto_de_mercado(self):
        d = exemplo()
        d["cliente"]["finalidade_emprestimo_descricao"] = '<img src=x onerror="alert(1)">'
        output = renderizar_relatorio(d, interativo=True)
        self.assertNotIn('<img src=x', output)
        self.assertIn('&lt;img src=x', output)
        self.assertIn('dez/2025',output)
        self.assertIn('Comparação contextual',output)
        self.assertIn('Análise manual / ajuste de taxa',output)
        self.assertIn('Teste reservado',output)

    def test_sem_score_e_sem_macro_relatorio_permanece_nao_avaliado(self):
        d = exemplo()
        d["cliente"]["id_score"] = None
        d["macro"] = []
        output = renderizar_relatorio(d)
        self.assertIn('Não avaliado',output)
        self.assertIn('score indisponível',output)
        self.assertEqual(output.count('Sem observação na Gold'),3)


if __name__ == "__main__":
    unittest.main()
