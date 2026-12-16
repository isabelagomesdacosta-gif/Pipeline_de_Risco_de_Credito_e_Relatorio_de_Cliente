"""Invariantes de separação, pré-processamento e reamostragem do experimento."""

import unittest

import numpy as np
import pandas as pd
from sklearn.base import clone

from src.ml.data import BASE_NUMERICAS, CATEGORICAS, dividir_dados
from src.ml.persistence import classificar_faixas
from src.ml.pipeline import Balanceador, ConstruirFeatures, construir_pipeline
from src.ml.train_predict import escolher_limiar


def exemplo(n=200):
    rng = np.random.default_rng(23)
    frame = pd.DataFrame({
        "idade_anos": rng.integers(25, 65, n).astype(float),
        "renda_anual": rng.uniform(15000, 120000, n),
        "tempo_emprego_anos": rng.uniform(0, 15, n),
        "valor_emprestimo": rng.uniform(500, 25000, n),
        "tempo_historico_credito_anos": rng.integers(2, 20, n).astype(float),
        "situacao_moradia": rng.choice(["RENT", "OWN"], n),
        "finalidade_emprestimo": rng.choice(["PERSONAL", "DEBTCONSOLIDATION"], n),
        "historico_inadimplencia": rng.choice(["N", "Y"], n),
    })
    return frame, np.array([1] * (n // 5) + [0] * (n - n // 5))


class TestModeloRisco(unittest.TestCase):
    def test_grupos_ficam_em_uma_unica_particao(self):
        _, y = exemplo(500)
        groups = np.array([f"g{i // 2}" for i in range(500)])
        parts = dividir_dados(y, groups)
        self.assertEqual(sorted(np.concatenate(list(parts.values()))), list(range(500)))
        for a, idx in parts.items():
            self.assertEqual(set(y[idx]), {0, 1})
            for b, jdx in parts.items():
                if a != b:
                    self.assertFalse(set(groups[idx]).intersection(groups[jdx]))

    def test_imputacao_nao_aprende_com_avaliacao(self):
        X, y = exemplo()
        # Ambas as classes precisam existir na parte usada para fit.
        X.loc[:9, "tempo_emprego_anos"] = np.nan
        treino = np.r_[np.arange(0, 30), np.arange(40, 160)]
        aval = np.r_[np.arange(30, 40), np.arange(160, 200)]
        X.loc[aval, "tempo_emprego_anos"] = 9999
        X.loc[aval, "situacao_moradia"] = "CATEGORIA_NOVA"
        pipe = construir_pipeline("logistica", "original").fit(X.iloc[treino], y[treino])
        mediana = pipe.named_steps["imputar"].named_transformers_["numericas"].statistics_[2]
        self.assertAlmostEqual(mediana, X.iloc[treino].tempo_emprego_anos.median())
        before = pipe.named_steps["balancear"].contagem_depois_.copy()
        self.assertEqual(pipe.predict_proba(X.iloc[aval]).shape, (len(aval), 2))
        self.assertEqual(pipe.named_steps["balancear"].contagem_depois_, before)

    def test_smotenc_preserva_categorias_e_recalcula_razao(self):
        X, y = exemplo()
        sampler = Balanceador("smotenc")
        xr, yr = sampler.fit_resample(X, y)
        self.assertEqual(sum(yr == 0), sum(yr == 1))
        pd.testing.assert_frame_equal(xr.iloc[:len(X)][X.columns], X.reset_index(drop=True), check_dtype=False)
        for c in CATEGORICAS:
            self.assertTrue(set(xr[c]).issubset(set(X[c])))
        features = ConstruirFeatures().transform(xr)
        np.testing.assert_allclose(features.emprestimo_renda_proporcao_calculada, xr.valor_emprestimo / xr.renda_anual)
        self.assertTrue(xr.tempo_emprego_anos.le(xr.idade_anos).all())
        self.assertTrue(xr.tempo_historico_credito_anos.le(xr.idade_anos).all())

    def test_undersampling_balanceia_sem_criar_linhas(self):
        X, y = exemplo()
        xr, yr = Balanceador("undersampling").fit_resample(X, y)
        self.assertEqual(sum(yr == 0), sum(yr == 1))
        self.assertLess(len(xr), len(X))
        self.assertTrue(set(xr.index).issubset(X.index))

    def test_faixas_e_probabilidades_invalidas(self):
        self.assertEqual(classificar_faixas([0, 0.199, 0.2, 0.499, 0.5, 1]).tolist(),
                         ["Baixo", "Baixo", "Médio", "Médio", "Alto", "Alto"])
        for value in [float("nan"), float("inf"), -0.01, 1.01]:
            with self.assertRaises(ValueError):
                classificar_faixas([value])

    def test_limiar_e_separado_das_faixas(self):
        t, table = escolher_limiar([0, 0, 1, 1], [0.1, 0.15, 0.3, 0.4])
        self.assertTrue(0.15 < t <= 0.3)
        self.assertAlmostEqual(table.f1.max(), 1)
        self.assertNotEqual(t, 0.5)

    def test_pipeline_pode_ser_clonado_para_cada_fold(self):
        original = construir_pipeline("arvore", "smotenc")
        copy = clone(original)
        self.assertIsNot(copy.named_steps["balancear"], original.named_steps["balancear"])
        self.assertFalse(hasattr(copy.named_steps["balancear"], "contagem_antes_"))


if __name__ == "__main__":
    unittest.main()
