"""HTML independente, com escape de valores e estilos de impressão A4."""

from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from src.report.policy import avaliar_score

ASSETS = Path(__file__).resolve().parent
MESES = ("", "jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


def e(value):
    return escape(str(value) if value is not None else "Não informado", quote=True)


def numero(value, casas=0):
    if value is None:
        return "Não disponível"
    return f"{float(value):,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def percentual(value, casas=1):
    return numero(value, casas) + "%" if value is not None else "Não disponível"


def instante(value):
    return value.astimezone(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M") + " (Brasília)" if value else "Não disponível"


def competencia(value):
    return f"{MESES[value.month]}/{value.year}"


def fato(label, value):
    return f'<div class="fact"><span>{e(label)}</span><strong>{e(value)}</strong></div>'


def sparkline(rows):
    valores = [float(r["valor_indicador_percentual"]) for r in rows]
    if len(valores) < 2:
        return ""
    low, high = min(valores), max(valores)
    amplitude = high - low or 1
    points = " ".join(f"{4+i*232/(len(valores)-1):.2f},{40-(v-low)*33/amplitude:.2f}" for i, v in enumerate(valores))
    return (f'<svg class="sparkline" viewBox="0 0 240 46" role="img" aria-label="Evolução das últimas {len(rows)} observações">'
            f'<polyline points="{points}" fill="none" stroke="#0f766e" stroke-width="2"/></svg>'
            f'<div class="spark-label"><span>{e(competencia(rows[0]["data_referencia"]))}</span>'
            f'<span>{e(competencia(rows[-1]["data_referencia"]))}</span></div>')


def renderizar_relatorio(dados, interativo=False):
    c, carteira = dados["cliente"], dados["carteira"]
    score = avaliar_score(c)
    ident = c["id_registro_credito"]
    args = {"cliente": ident, "versao": c["_source_sha256"], "arquivo": c["_source_file"]}
    query = urlencode(args)
    controles = ('<div class="toolbar no-print"><div><strong>Relatório de cliente</strong>'
                 '<div class="small muted">HTML independente • use imprimir / salvar PDF</div></div>'
                 '<button onclick="window.print()">Imprimir / salvar PDF</button></div>')
    if interativo:
        controles = f'''<nav class="toolbar no-print" aria-label="Selecionar cliente e exportar">
            <form action="/" method="get"><div><label for="cliente">Selecionar por chave ou número de origem</label>
            <input id="cliente" name="cliente" value="{e(c['_source_row_number'])}" required></div>
            <input type="hidden" name="versao" value="{e(c['_source_sha256'])}">
            <input type="hidden" name="arquivo" value="{e(c['_source_file'])}"><button>Consultar</button></form>
            <div class="actions"><a class="button secondary" href="/clientes?{e(urlencode({'versao':c['_source_sha256'],'arquivo':c['_source_file']}))}">Buscar clientes</a>
            <a class="button secondary" href="/html?{e(query)}">Baixar HTML</a><a class="button" href="/pdf?{e(query)}">Exportar PDF</a></div></nav>'''
    perfil = "".join([
        fato("Idade / faixa etária", f"{numero(c['idade_anos'])} anos • {c['faixa_etaria']}"),
        fato("Situação de moradia", c["situacao_moradia_descricao"]),
        fato("Tempo de emprego", numero(c["tempo_emprego_anos"], 1) + " anos" + (" • imputado" if c["tempo_emprego_imputado"] else "")),
        fato("Histórico de crédito", numero(c["tempo_historico_credito_anos"]) + " anos"),
        fato("Faixa de renda anual", c["faixa_renda_anual"]),
        fato("Inadimplência anterior (premissa)", c["historico_inadimplencia_descricao"]),
    ])
    contrato = "".join([
        fato("Finalidade", c["finalidade_emprestimo_descricao"]),
        fato("Taxa de juros da fonte", percentual(c["taxa_juros_percentual"], 2) + (" • imputada" if c["taxa_juros_imputada"] else "")),
        fato("Periodicidade dos juros", "Não documentada"), fato("Contratação / vencimento", "Não disponíveis"),
        fato("Prazo / parcela mensal", "Não disponíveis"), fato("Moeda da origem", "Não documentada"),
    ])
    comparacoes = [
        ("Idade (anos)", c["idade_anos"], carteira["idade_media"], "numero"),
        ("Renda anual (unidade da fonte)", c["renda_anual"], carteira["renda_media"], "numero"),
        ("Empréstimo (unidade da fonte)", c["valor_emprestimo"], carteira["ticket_medio"], "numero"),
        ("Empréstimo / renda anual", float(c["emprestimo_renda_proporcao_calculada"])*100,
         float(carteira["proporcao_media"])*100 if carteira["proporcao_media"] is not None else None, "pct"),
        ("Probabilidade prevista", score.probabilidade*100 if score.probabilidade is not None else None,
         float(carteira["probabilidade_media"])*100 if carteira["probabilidade_media"] is not None else None, "pct"),
    ]
    comparison = []
    for label, individual, media, tipo in comparacoes:
        fmt = percentual if tipo == "pct" else lambda v: numero(v, 1)
        delta = float(individual)-float(media) if individual is not None and media is not None else None
        diff = (f"{'+' if delta>0 else ''}{numero(delta,1)}" + (" p.p." if tipo == "pct" else "")) if delta is not None else "Não disponível"
        classe = ' class="highlight"' if label == "Probabilidade prevista" else ""
        comparison.append(f'<tr{classe}><td>{e(label)}</td><td class="num">{e(fmt(individual))}</td><td class="num">{e(fmt(media))}</td><td class="num">{e(diff)}</td></tr>')
    cards = []
    nomes = {4390: ("Selic acumulada no mês", "% a.m."), 433: ("IPCA • variação mensal", "%"), 21082: ("Inadimplência • carteira total", "% do saldo")}
    for codigo in (4390, 433, 21082):
        rows = [r for r in dados["macro"] if r["codigo_serie"] == codigo]
        nome, unidade = nomes[codigo]
        if rows:
            last = rows[-1]
            value = numero(last["valor_indicador_percentual"], 2)
            period = "Competência: " + competencia(last["data_referencia"])
            grafico = sparkline(rows)
        else:
            value, period, grafico = "—", "Sem observação na Gold", ""
        cards.append(f'<article class="macro"><div class="code">BCB / SGS {codigo}</div><h3>{e(nome)}</h3><strong>{e(value)}</strong><span class="unit"> {e(unidade)}</span><div class="period">{e(period)}</div>{grafico}</article>')
    particao = {"treino": "Treino", "calibracao": "Calibração", "validacao": "Validação", "teste": "Teste reservado"}.get(c.get("particao_avaliacao"), "Não disponível")
    explicacao = (f"Este registro pertence à partição {particao.lower()}. " +
        ("Não participou do ajuste ou da escolha do modelo nesta etapa; a EDA anterior examinou a amostra inteira."
         if c.get("particao_avaliacao") == "teste" else
         "Participou do desenvolvimento do modelo. Esta previsão não deve ser apresentada como avaliação independente fora da amostra.")) if score.probabilidade is not None else score.explicacao
    auditoria = {
        "Chave técnica do registro": ident,
        "Fonte / posição original": f"{c['_source_file']} • {c['_source_row_number']}",
        "Versão da fonte (SHA-256)": c["_source_sha256"],
        "Ingestão da origem": instante(c["_ingested_at"]),
        "Modelo / amostragem / seleção": " / ".join(str(c.get(k) or "Não disponível") for k in ("modelo", "estrategia_balanceamento", "metodo_validacao")),
        "Score gerado em": instante(c.get("data_execucao")),
        "Execução do score": c.get("run_id") or "Não disponível",
        "Partição / limiar binário": particao + " / " + (percentual(float(c["limiar_classificacao"])*100, 0) if c.get("limiar_classificacao") is not None else "Não disponível"),
    }
    audit = "".join(f'<div class="audit-item"><span>{e(k)}</span><strong>{e(v)}</strong></div>' for k,v in auditoria.items())
    coverage = f"{numero(carteira['registros_com_score'])} de {numero(carteira['quantidade_registros'])} registros com score válido."
    nota_comp = f"p.p. = pontos percentuais. Média de probabilidade: {numero(carteira['scores_mesma_execucao'])} scores da mesma execução. {coverage}"
    if c["tempo_emprego_imputado"] or c["taxa_juros_imputada"]:
        nota_comp += " Cadastro/contrato mostram imputações descritivas da Gold; o modelo ajustou sua própria imputação no treino."
    campos = {
        "css": (ASSETS / "report.css").read_text(encoding="utf-8"), "controles": controles,
        "titulo_cliente": e(c["_source_row_number"]), "gerado_em": e(instante(dados["gerado_em"])),
        "numero_origem": e(c["_source_row_number"]), "id_curto": e(ident[:12]),
        "finalidade": e(c["finalidade_emprestimo_descricao"]),
        "probabilidade": e(percentual(score.probabilidade*100, 1)) if score.probabilidade is not None else "Não disponível",
        "marcador": f'<span class="marker" style="left:{score.probabilidade*100:.4f}%"></span>' if score.probabilidade is not None else "",
        "nota_score": e("Previsão retrospectiva • " + particao) if score.probabilidade is not None else e(score.explicacao),
        "classe_css": score.classe_css, "faixa": e(score.faixa + (" risco" if score.probabilidade is not None else "")),
        "recomendacao": e(score.recomendacao), "regra_score": e(score.explicacao),
        "valor_emprestimo": e(numero(c["valor_emprestimo"])), "renda_anual": e(numero(c["renda_anual"])),
        "proporcao": e(percentual(float(c["emprestimo_renda_proporcao_calculada"])*100)),
        "perfil": perfil, "contrato": contrato, "total_carteira": e(numero(carteira["quantidade_registros"])),
        "comparacao": "".join(comparison), "nota_comparacao": e(nota_comp), "macro": "".join(cards),
        "taxa_carteira": e(percentual(carteira["taxa_inadimplencia_percentual"], 2)),
        "explicacao_particao": e(explicacao), "auditoria": audit,
        "fontes_macro": 'Fonte: Banco Central do Brasil, Sistema Gerenciador de Séries Temporais (SGS). '
            '<a href="https://www3.bcb.gov.br/sgspub/consultarvalores/consultarValoresSeries.do?method=consultarSeries&amp;series=4390" target="_blank" rel="noopener">Selic 4390</a> • '
            '<a href="https://www3.bcb.gov.br/sgspub/consultarvalores/consultarValoresSeries.do?method=consultarSeries&amp;series=433" target="_blank" rel="noopener">IPCA 433</a> • '
            '<a href="https://dadosabertos.bcb.gov.br/dataset/21082-inadimplencia-da-carteira-de-credito---total" target="_blank" rel="noopener">Inadimplência total 21082</a>. '
            'Recorte carregado no banco, sem atualização automática pela internet. Gráficos com escalas próprias; cada série usa suas últimas observações disponíveis.',
    }
    return Template((ASSETS / "template.html").read_text(encoding="utf-8")).substitute(campos)
