"""Coleta Selic, IPCA e inadimplência do SGS/BCB sem transformar os dados."""

import argparse
import hashlib
import json
import sys
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "bcb"
SERIES = {
    4390: {"nome": "Taxa de juros - Selic acumulada no mês", "unidade": "% a.m."},
    433: {"nome": "IPCA - variação mensal", "unidade": "%"},
    # 21082 inclui crédito livre e direcionado: não é só recursos livres.
    21082: {"nome": "Inadimplência da carteira de crédito - Total", "unidade": "%"},
}


def parse_date(value: str) -> date:
    """Aceita datas no formato explícito AAAA-MM-DD."""
    try:
        result = date.fromisoformat(value)
        if value != result.isoformat():
            raise ValueError
        return result
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use uma data válida no formato AAAA-MM-DD.") from exc


def validate_records(records: object, start: date, end: date) -> None:
    """Verifica o contrato da resposta sem alterar valores ou datas da fonte."""
    if not isinstance(records, list) or not records:
        raise ValueError("O SGS não retornou uma lista de observações preenchida.")
    observed_dates = set()
    for record in records:
        if not isinstance(record, dict) or not {"data", "valor"} <= record.keys():
            raise ValueError("Resposta do SGS sem os campos data e valor.")
        try:
            observation_date = datetime.strptime(record["data"], "%d/%m/%Y").date()
            value = Decimal(record["valor"])
        except (TypeError, ValueError, InvalidOperation) as exc:
            raise ValueError("Resposta do SGS com data ou valor inválido.") from exc
        if not value.is_finite() or not start <= observation_date <= end:
            raise ValueError("Resposta do SGS com valor não finito ou data fora do intervalo.")
        if observation_date in observed_dates:
            raise ValueError("Resposta do SGS com datas repetidas.")
        observed_dates.add(observation_date)


def fetch_series(start: date, end: date, output_dir: Path = RAW_DIR) -> Path:
    """Salva uma coleta separada, com JSONs originais e manifesto de procedência.

    A data de coleta não representa a data histórica de publicação do indicador.
    Não há vínculo com datas de contratos nesta etapa de ingestão.
    """
    if start > end:
        raise ValueError("A data inicial deve ser anterior ou igual à data final.")

    retry = Retry(
        total=3,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=False,
    )
    params = {
        "formato": "json",
        "dataInicial": start.strftime("%d/%m/%Y"),
        "dataFinal": end.strftime("%d/%m/%Y"),
    }
    collected_at = datetime.now(timezone.utc)
    payloads = {}
    manifest = {
        "fonte": "Banco Central do Brasil - SGS",
        "coletado_em_utc": collected_at.isoformat(),
        "data_inicial": start.isoformat(),
        "data_final": end.isoformat(),
        "observacao": "Datas das observações são competências, não datas de publicação.",
        "series": [],
    }
    # Só iniciar a gravação após obter e validar as três respostas.
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=retry))
        for code, description in SERIES.items():
            response = session.get(BASE_URL.format(code=code), params=params, timeout=(10, 30))
            response.raise_for_status()
            records = response.json()
            validate_records(records, start, end)
            filename = f"sgs_{code}.json"
            payloads[filename] = response.content
            manifest["series"].append({
                "codigo": code,
                **description,
                "periodicidade": "mensal",
                "arquivo": filename,
                "url": response.url,
                "registros": len(records),
                "sha256": hashlib.sha256(response.content).hexdigest(),
            })
            print(f"SGS {code}: {len(records)} observações recebidas.")

    run_dir = output_dir.resolve() / collected_at.strftime("%Y%m%dT%H%M%S%fZ")
    run_dir.mkdir(parents=True, exist_ok=False)
    for filename, content in payloads.items():
        (run_dir / filename).write_bytes(content)
    (run_dir / "manifesto.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-inicial", required=True, type=parse_date, help="AAAA-MM-DD")
    parser.add_argument("--data-final", required=True, type=parse_date, help="AAAA-MM-DD")
    parser.add_argument("--output-dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()
    if args.data_inicial > args.data_final:
        parser.error("A data inicial deve ser anterior ou igual à data final.")
    try:
        path = fetch_series(args.data_inicial, args.data_final, args.output_dir)
    except (requests.RequestException, ValueError, OSError) as exc:
        print(f"Falha na coleta BCB: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(f"Coleta salva em: {path}")


if __name__ == "__main__":
    main()
