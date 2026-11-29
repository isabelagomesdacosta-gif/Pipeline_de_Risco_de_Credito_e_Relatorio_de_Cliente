"""Verifica integridade da coleta e rejeição de respostas inválidas sem rede."""

import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import requests

from src.ingestion.fetch_bcb_api import fetch_series, validate_records


START = date(2020, 1, 1)
END = date(2020, 12, 31)


def response(content: bytes) -> requests.Response:
    result = requests.Response()
    result.status_code = 200
    result._content = content
    result.encoding = "utf-8"
    result.url = "https://api.bcb.gov.br/dados/serie/exemplo/dados"
    return result


class FetchBCBTests(unittest.TestCase):
    def test_rejects_invalid_observations(self):
        cases = [
            [],
            {"erro": "serviço indisponível"},
            [{"data": "01/01/2020"}],
            [{"data": "31/02/2020", "valor": "1.0"}],
            [{"data": "01/01/2020", "valor": "NaN"}],
            [{"data": "01/01/2019", "valor": "1.0"}],
            [{"data": "01/01/2020", "valor": "sem valor"}],
        ]
        for records in cases:
            with self.subTest(records=records), self.assertRaises(ValueError):
                validate_records(records, START, END)

    def test_rejects_duplicate_dates(self):
        with self.assertRaises(ValueError):
            validate_records([{"data": "01/01/2020", "valor": "1"}] * 2, START, END)

    @patch("src.ingestion.fetch_bcb_api.requests.Session")
    def test_inverted_interval_makes_no_request(self, session_class):
        with self.assertRaises(ValueError):
            fetch_series(END, START)
        session_class.assert_not_called()

    @patch("src.ingestion.fetch_bcb_api.requests.Session")
    def test_partial_api_failure_saves_no_files(self, session_class):
        session = session_class.return_value.__enter__.return_value
        session.get.side_effect = [
            response(b'[{"data":"01/01/2020","valor":"1.00"}]'),
            requests.Timeout("simulação de timeout"),
        ]
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "bcb"
            with self.assertRaises(requests.Timeout):
                fetch_series(START, END, output)
            self.assertFalse(output.exists())

    @patch("src.ingestion.fetch_bcb_api.requests.Session")
    def test_preserves_raw_response_and_records_checksum(self, session_class):
        raw = b'[ {"data": "01/01/2020", "valor": "1.00"} ]\n'
        session = session_class.return_value.__enter__.return_value
        session.get.side_effect = [response(raw) for _ in range(3)]
        with tempfile.TemporaryDirectory() as folder:
            run_dir = fetch_series(START, END, Path(folder))
            manifest = json.loads((run_dir / "manifesto.json").read_text(encoding="utf-8"))
            self.assertEqual({s["codigo"] for s in manifest["series"]}, {4390, 433, 21082})
            for series in manifest["series"]:
                self.assertEqual((run_dir / series["arquivo"]).read_bytes(), raw)
                self.assertEqual(series["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(series["registros"], 1)
            for call in session.get.call_args_list:
                self.assertEqual(call.kwargs["params"]["dataInicial"], "01/01/2020")
                self.assertEqual(call.kwargs["params"]["dataFinal"], "31/12/2020")


if __name__ == "__main__":
    unittest.main()
