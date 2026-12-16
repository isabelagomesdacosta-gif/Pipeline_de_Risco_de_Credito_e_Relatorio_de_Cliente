"""Pré-processamento e reamostragem que são ajustados somente durante fit."""

from collections import Counter

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTENC
from imblearn.pipeline import Pipeline
from imblearn.under_sampling import RandomUnderSampler
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from src.ml.data import BASE_NUMERICAS, CATEGORICAS, DERIVADAS


class Balanceador(BaseEstimator):
    """Recebe oito campos imputados; sintéticos são gerados antes das derivadas."""

    def __init__(self, estrategia="original", random_state=42):
        self.estrategia = estrategia
        self.random_state = random_state

    def fit_resample(self, X, y):
        self.contagem_antes_ = dict(Counter(map(int, y)))
        self.ajustes_sinteticos_ = {"idades_arredondadas": 0, "duracoes_ajustadas": 0}
        if self.estrategia == "original":
            result, labels = X.copy(), np.asarray(y).copy()
        elif self.estrategia == "undersampling":
            result, labels = RandomUnderSampler(random_state=self.random_state).fit_resample(X, y)
        elif self.estrategia == "smotenc":
            minority = min(self.contagem_antes_.values())
            if minority < 2:
                raise ValueError("SMOTENC exige pelo menos dois exemplos da classe minoritária no treino.")
            scaler = StandardScaler()
            encoder = OrdinalEncoder()
            z = np.column_stack([scaler.fit_transform(X[BASE_NUMERICAS]), encoder.fit_transform(X[CATEGORICAS])])
            sampler = SMOTENC(categorical_features=list(range(len(BASE_NUMERICAS), z.shape[1])),
                              random_state=self.random_state, k_neighbors=min(5, minority - 1))
            zr, labels = sampler.fit_resample(z, y)
            result = pd.DataFrame(scaler.inverse_transform(zr[:, :len(BASE_NUMERICAS)]), columns=BASE_NUMERICAS)
            cats = encoder.inverse_transform(zr[:, len(BASE_NUMERICAS):])
            for i, col in enumerate(CATEGORICAS):
                result[col] = cats[:, i]
            # Preserva exatamente os originais; corrige somente arredondamentos dos sintéticos.
            result.iloc[:len(X)] = X[BASE_NUMERICAS + CATEGORICAS].to_numpy()
            sinteticos = result.index >= len(X)
            before = result.loc[sinteticos, "idade_anos"].copy()
            result.loc[sinteticos, "idade_anos"] = np.rint(before)
            self.ajustes_sinteticos_["idades_arredondadas"] = int((before != result.loc[sinteticos, "idade_anos"]).sum())
            for col in ["tempo_emprego_anos", "tempo_historico_credito_anos"]:
                old = result.loc[sinteticos, col].copy()
                values = np.maximum(old, 0)
                if col == "tempo_historico_credito_anos":
                    values = np.rint(values)
                result.loc[sinteticos, col] = np.minimum(values, result.loc[sinteticos, "idade_anos"])
                self.ajustes_sinteticos_["duracoes_ajustadas"] += int((old != result.loc[sinteticos, col]).sum())
        else:
            raise ValueError("Estratégia desconhecida: " + self.estrategia)
        self.contagem_depois_ = dict(Counter(map(int, labels)))
        return result, np.asarray(labels)


class ConstruirFeatures(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        return self

    def transform(self, X):
        result = X[BASE_NUMERICAS + CATEGORICAS].copy()
        if not result.renda_anual.gt(0).all() or not result.valor_emprestimo.gt(0).all():
            raise ValueError("Renda e montante devem ser positivos.")
        result[DERIVADAS[0]] = result.valor_emprestimo / result.renda_anual
        result[DERIVADAS[1]] = np.log1p(result.renda_anual)
        result[DERIVADAS[2]] = np.log1p(result.valor_emprestimo)
        result[DERIVADAS[3]] = result[DERIVADAS[0]] * result.finalidade_emprestimo.eq("DEBTCONSOLIDATION").astype(int)
        return result


def construir_pipeline(modelo, estrategia, seed=42):
    imputar = ColumnTransformer([
        ("numericas", SimpleImputer(strategy="median"), BASE_NUMERICAS),
        ("categoricas", SimpleImputer(strategy="most_frequent"), CATEGORICAS),
    ], verbose_feature_names_out=False).set_output(transform="pandas")
    preparar = ColumnTransformer([
        ("numericas", StandardScaler() if modelo == "logistica" else "passthrough", BASE_NUMERICAS + DERIVADAS),
        ("categoricas", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAS),
    ])
    if modelo == "logistica":
        estimador = LogisticRegression(solver="liblinear", max_iter=2000, random_state=seed)
    elif modelo == "arvore":
        estimador = DecisionTreeClassifier(min_samples_leaf=50, random_state=seed)
    else:
        raise ValueError("Modelo desconhecido.")
    return Pipeline([
        ("imputar", imputar), ("balancear", Balanceador(estrategia, seed)),
        ("features", ConstruirFeatures()), ("preprocessar", preparar), ("modelo", estimador),
    ])
