"""Baixa o Credit Risk Dataset e preserva seus arquivos em data/raw/."""

import hashlib
import shutil
from pathlib import Path

import kagglehub


DATASET = "laotse/credit-risk-dataset"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


def download_dataset() -> Path:
    """Copia o download original, sem limpar ou transformar os dados."""
    # O KaggleHub retorna a pasta de cache, não a pasta de dados do projeto.
    cached_path = Path(kagglehub.dataset_download(DATASET))
    source_files = sorted(path for path in cached_path.rglob("*") if path.is_file())
    if not source_files:
        raise FileNotFoundError(f"Nenhum arquivo encontrado em {cached_path}")

    # Conferir todos os conflitos antes de copiar; nunca substituir dados diferentes.
    for source in source_files:
        target = RAW_DIR / source.relative_to(cached_path)
        if target.exists() and source.read_bytes() != target.read_bytes():
            raise FileExistsError(f"Arquivo local diferente; preservado: {target}")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for source in source_files:
        target = RAW_DIR / source.relative_to(cached_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(source, target)
        checksum = hashlib.sha256(target.read_bytes()).hexdigest()
        print(f"Arquivo: {target.name} | bytes: {target.stat().st_size} | SHA-256: {checksum}")

    return RAW_DIR


if __name__ == "__main__":
    path = download_dataset()
    print(f"Path to dataset files: {path}")
