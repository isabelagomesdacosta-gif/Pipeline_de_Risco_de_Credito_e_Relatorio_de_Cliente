"""Compara modelos, escolhe por validação e avalia o vencedor no teste reservado."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import time
import uuid

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.metrics import (average_precision_score, balanced_accuracy_score, brier_score_loss,
                             confusion_matrix, f1_score, log_loss, precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from src.database.config import PROJECT_ROOT
from src.ml.data import carregar_abt, dividir_dados, BASE_NUMERICAS, CATEGORICAS
from src.ml.persistence import salvar_scores
from src.ml.pipeline import construir_pipeline


def gravar_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False, default=str), encoding="utf-8")


def avaliar(y, p, limiar=0.5):
    y, p = np.asarray(y), np.asarray(p)
    pred = (p >= limiar).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "roc_auc": float(roc_auc_score(y, p)), "average_precision": float(average_precision_score(y, p)),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)), "f1": float(f1_score(y, pred, zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
        "brier": float(brier_score_loss(y, p)), "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp), "limiar": float(limiar),
    }


def escolher_limiar(y, p):
    # Objetivo didático explícito: F1 da classe 1; não supõe custos monetários.
    rows = [avaliar(y, p, t) for t in np.linspace(0.05, 0.95, 91)]
    table = pd.DataFrame(rows)
    table["distancia_05"] = abs(table.limiar - 0.5)
    best = table.sort_values(["f1", "precision", "distancia_05", "limiar"], ascending=[False, False, True, False]).iloc[0]
    return float(best.limiar), table


def comparar(frame, parts, seed, folder):
    X = frame[BASE_NUMERICAS + CATEGORICAS]
    y, groups = frame.flag_inadimplente.to_numpy(), frame._grupo_avaliacao.to_numpy()
    train, cal, val = (parts[n] for n in ["treino", "calibracao", "validacao"])
    cv = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed + 3).split(X.iloc[train], y[train], groups[train]))
    ranking, buscas, amostras, limiares, fitted = [], [], [], [], {}
    for modelo in ["logistica", "arvore"]:
        param_name = "modelo__C" if modelo == "logistica" else "modelo__max_depth"
        param_values = [0.1, 1.0, 10.0] if modelo == "logistica" else [3, 5, 8]
        for amostragem in ["original", "undersampling", "smotenc"]:
            for validacao in ["holdout", "cv_5"]:
                name = f"{modelo}__{amostragem}__{validacao}"
                print("Experimento:", name, flush=True)
                started = time.perf_counter()
                base = construir_pipeline(modelo, amostragem, seed)
                search = []
                for value in param_values:
                    scores = []
                    # Mesmo primeiro fold em holdout/CV; muda a evidência usada na busca.
                    for fold, (tr, va) in enumerate(cv if validacao == "cv_5" else cv[:1]):
                        tr, va = train[tr], train[va]
                        if set(groups[tr]).intersection(groups[va]):
                            raise ValueError("Grupo compartilhado dentro da busca.")
                        pipe = clone(base).set_params(**{param_name: value})
                        pipe.fit(X.iloc[tr], y[tr])
                        p = pipe.predict_proba(X.iloc[va])[:, 1]
                        ap = float(average_precision_score(y[va], p))
                        scores.append(ap)
                        buscas.append({"experimento": name, "parametro": param_name, "valor": value,
                                       "fold": fold, "n_treino": len(tr), "n_avaliacao": len(va),
                                       "average_precision": ap, "roc_auc": float(roc_auc_score(y[va], p))})
                    search.append((float(np.mean(scores)), value, float(np.std(scores, ddof=1)) if len(scores) > 1 else None))
                # Empate favorece a primeira opção do grid, com ordem pré-definida.
                mean, value, std = max(search, key=lambda item: item[0])
                pipe = clone(base).set_params(**{param_name: value}).fit(X.iloc[train], y[train])
                calibrated = CalibratedClassifierCV(FrozenEstimator(pipe), method="sigmoid")
                calibrated.fit(X.iloc[cal], y[cal])
                p_val = calibrated.predict_proba(X.iloc[val])[:, 1]
                threshold, table = escolher_limiar(y[val], p_val)
                table["experimento"] = name
                limiares.append(table)
                row = {"experimento": name, "modelo": modelo, "amostragem": amostragem, "validacao": validacao,
                       "parametro": param_name, "valor_parametro": value, "busca_ap_media": mean,
                       "busca_ap_desvio": std, "segundos": time.perf_counter() - started,
                       "brier_sem_calibracao": float(brier_score_loss(y[val], pipe.predict_proba(X.iloc[val])[:, 1])),
                       **avaliar(y[val], p_val, threshold)}
                row.update({"precision_05": avaliar(y[val], p_val, 0.5)["precision"],
                            "recall_05": avaliar(y[val], p_val, 0.5)["recall"],
                            "f1_05": avaliar(y[val], p_val, 0.5)["f1"]})
                ranking.append(row)
                sampler = pipe.named_steps["balancear"]
                amostras.append({"experimento": name, "antes_0": sampler.contagem_antes_.get(0, 0),
                                 "antes_1": sampler.contagem_antes_.get(1, 0),
                                 "depois_0": sampler.contagem_depois_.get(0, 0),
                                 "depois_1": sampler.contagem_depois_.get(1, 0), **sampler.ajustes_sinteticos_})
                fitted[name] = (calibrated, pipe)
                print("  AP validação:", round(row["average_precision"], 4), "F1:", round(row["f1"], 4), flush=True)
    comparison = pd.DataFrame(ranking).sort_values(["average_precision", "f1", "brier", "experimento"], ascending=[False, False, True, True])
    comparison.to_csv(folder / "comparacao_validacao.csv", index=False)
    pd.DataFrame(buscas).to_csv(folder / "busca_hiperparametros.csv", index=False)
    pd.DataFrame(amostras).to_csv(folder / "amostragem_treino.csv", index=False)
    pd.concat(limiares, ignore_index=True).to_csv(folder / "limiares_validacao.csv", index=False)
    winner = {k: (None if pd.isna(v) else v) for k, v in comparison.iloc[0].to_dict().items()}
    selected, pipe = fitted[winner["experimento"]]
    return winner, selected, pipe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha256")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--preparar", action="store_true", help="Somente lê a ABT e confere as partições.")
    parser.add_argument("--salvar-banco", action="store_true", help="Persiste o score somente após a avaliação final.")
    args = parser.parse_args()
    frame, policy = carregar_abt(args.source_sha256)
    parts = dividir_dados(frame.flag_inadimplente, frame._grupo_avaliacao, args.seed)
    summary = pd.DataFrame([{"particao": name, "registros": len(idx), "inadimplentes": int(frame.flag_inadimplente.iloc[idx].sum()),
                             "taxa_pct": float(100 * frame.flag_inadimplente.iloc[idx].mean()),
                             "grupos": int(frame._grupo_avaliacao.iloc[idx].nunique())} for name, idx in parts.items()])
    print(summary.to_string(index=False), flush=True)
    if args.preparar:
        return
    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
    folder = PROJECT_ROOT / "artifacts/ml" / run_id
    folder.mkdir(parents=True)
    summary.to_csv(folder / "particoes_resumo.csv", index=False)
    partition = np.empty(len(frame), dtype=object)
    for name, idx in parts.items():
        partition[idx] = name
    pd.DataFrame({"id_registro_credito": frame.id_registro_credito, "grupo": frame._grupo_avaliacao,
                  "particao": partition}).to_csv(folder / "particoes.csv", index=False)
    with threadpool_limits(limits=1):
        winner, model, base_pipe = comparar(frame, parts, args.seed, folder)
        # O vencedor e o limiar são congelados ANTES de consultar as métricas do teste.
        gravar_json(folder / "vencedor_congelado.json", winner)
        X = frame[BASE_NUMERICAS + CATEGORICAS]
        idx = parts["teste"]
        p_test = model.predict_proba(X.iloc[idx])[:, 1]
        y_test = frame.flag_inadimplente.iloc[idx].to_numpy()
        test = {"selecionado": avaliar(y_test, p_test, winner["limiar"]),
                "limiar_05": avaliar(y_test, p_test, 0.5), "limiar_02": avaliar(y_test, p_test, 0.2),
                "dummy_prevalencia_treino": avaliar(y_test, np.full(len(idx), frame.flag_inadimplente.iloc[parts["treino"]].mean()), 0.5)}
        gravar_json(folder / "teste_final.json", test)
        pd.DataFrame({"id_registro_credito": frame.id_registro_credito.iloc[idx], "alvo": y_test,
                      "probabilidade": p_test}).to_csv(folder / "predicoes_teste.csv", index=False)
        names = base_pipe.named_steps["preprocessar"].get_feature_names_out()
        estimator = base_pipe.named_steps["modelo"]
        importance = estimator.coef_[0] if winner["modelo"] == "logistica" else estimator.feature_importances_
        pd.DataFrame({"atributo_transformado": names, "valor": importance}).assign(magnitude=abs(importance)).sort_values(
            "magnitude", ascending=False).to_csv(folder / "importancia_variaveis.csv", index=False)
        joblib.dump(model, folder / "modelo.joblib")
        all_p = model.predict_proba(X)[:, 1]
    clean_winner = {k: (None if pd.isna(v) else v) for k, v in winner.items()}
    manifest = {"run_id": run_id, "data_execucao": now.isoformat(), "seed": args.seed,
                "source_file": frame._source_file.iloc[0], "source_sha256": frame._source_sha256.iloc[0],
                "registros": len(frame), "vencedor": clean_winner, "teste_final": test,
                "politica_abt": policy, "calibracao": "sigmoid em particao natural separada do fit",
                "criterio_selecao": "average_precision validacao; desempate por F1 e Brier",
                "criterio_limiar": "F1 classe 1 na validacao; custos de negocio nao fornecidos",
                "particoes": summary.to_dict(orient="records"),
                "modelo_sha256": hashlib.sha256((folder / "modelo.joblib").read_bytes()).hexdigest(),
                "versoes": {p: metadata.version(p) for p in ["numpy", "pandas", "scikit-learn", "imbalanced-learn", "scipy", "joblib"]},
                "limites": ["EDA previa sobre toda a amostra", "Sem datas/horizonte detalhado ou ID real de pessoa",
                            "Experimento didatico; sem aprovacao real de credito", "Faixas 0.20/0.50 nao sao o limiar binario ajustado"]}
    gravar_json(folder / "manifesto.json", manifest)
    if args.salvar_banco:
        salvar_scores(frame, all_p, partition, manifest)
    gravar_json(PROJECT_ROOT / "artifacts/ml/ultimo_run.json", {"run_id": run_id, "pasta": str(folder), "persistido": args.salvar_banco})
    print("Vencedor:", winner["experimento"], "limiar:", f"{winner['limiar']:.2f}", flush=True)
    print("Teste final:", json.dumps(test["selecionado"], ensure_ascii=False), flush=True)
    print("Artefatos:", folder, flush=True)


if __name__ == "__main__":
    main()
