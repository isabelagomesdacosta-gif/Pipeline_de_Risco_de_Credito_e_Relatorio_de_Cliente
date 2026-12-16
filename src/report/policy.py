"""Política didática de encaminhamento; nenhuma decisão é executada."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Avaliacao:
    probabilidade: float | None
    faixa: str
    recomendacao: str
    classe_css: str
    explicacao: str


def avaliar_score(cliente):
    """Ausência, inconsistência e versão divergente nunca viram risco baixo."""
    motivo = None
    if not cliente.get("id_score"):
        motivo = "Não há score para este registro."
    elif (cliente.get("score_sha256"), cliente.get("score_source_file")) != (
        cliente.get("_source_sha256"), cliente.get("_source_file")
    ):
        motivo = "O score pertence a outra versão da fonte. Reexecute a modelagem."
    else:
        try:
            p = float(cliente["probabilidade_default"])
        except (TypeError, ValueError, KeyError):
            p = float("nan")
        if not math.isfinite(p) or not 0 <= p <= 1:
            motivo = "O score contém uma probabilidade inválida."
        elif not cliente.get("data_execucao") or not cliente.get("run_id"):
            motivo = "O score está sem identificação ou data de execução."
        else:
            faixa = "Baixo" if p < .20 else "Médio" if p < .50 else "Alto"
            if cliente.get("faixa_risco_score") != faixa:
                motivo = "A faixa armazenada diverge dos cortes 0,20/0,50. Revise o score."
            else:
                regras = {
                    "Baixo": ("Aprovação automática", "baixo", "Probabilidade abaixo de 20%."),
                    "Médio": ("Análise manual / ajuste de taxa", "medio", "Probabilidade entre 20% (inclusive) e 50%."),
                    "Alto": ("Recusa", "alto", "Probabilidade a partir de 50%."),
                }
                recomendacao, classe, explicacao = regras[faixa]
                return Avaliacao(p, faixa, recomendacao, classe, explicacao)
    return Avaliacao(None, "Não avaliado", "Análise manual / score indisponível", "ausente", motivo)
