"""Imprime o mesmo HTML em PDF usando um navegador Chromium instalado."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from src.database.config import PROJECT_ROOT
from src.report.data import RelatorioErro


def navegador_disponivel(escolhido=None):
    if escolhido:
        path = Path(escolhido)
        if not path.is_file():
            raise RelatorioErro("Executável do navegador não encontrado.")
        return str(path.resolve())
    candidates = [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "msedge")]
    for base in (os.getenv("PROGRAMFILES", "C:/Program Files"), os.getenv("PROGRAMFILES(X86)", "C:/Program Files (x86)"), os.getenv("LOCALAPPDATA", "")):
        if base:
            candidates += [str(Path(base) / "Google/Chrome/Application/chrome.exe"),
                           str(Path(base) / "Microsoft/Edge/Application/msedge.exe")]
    found = next((p for p in candidates if p and Path(p).is_file()), None)
    if not found:
        raise RelatorioErro("Para exportar PDF, instale Chrome/Edge/Chromium ou informe --navegador. O HTML também permite imprimir/salvar PDF.")
    return found


def gerar_pdf(html, destino, navegador=None):
    browser = navegador_disponivel(navegador)
    destino = Path(destino).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    cache = PROJECT_ROOT / ".cache/relatorio"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="export_", dir=cache) as folder:
        folder = Path(folder)
        origin, result = folder / "relatorio.html", folder / "relatorio.pdf"
        origin.write_text(html, encoding="utf-8")
        args = [browser, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--disable-background-networking", "--no-pdf-header-footer", "--allow-file-access-from-files",
                "--user-data-dir=" + str(folder / "perfil"), "--print-to-pdf=" + str(result), origin.as_uri()]
        try:
            subprocess.run(args, check=True, capture_output=True, timeout=45,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (subprocess.SubprocessError, OSError) as exc:
            raise RelatorioErro("Não foi possível exportar o PDF. Abra o HTML e use imprimir/salvar PDF.") from exc
        if not result.is_file() or result.stat().st_size < 100:
            raise RelatorioErro("O navegador não produziu um PDF válido.")
        # Substitui o destino somente depois da geração bem-sucedida.
        shutil.copyfile(result, destino)
    return destino


def capturar_paginas(pdf, destino):
    """Exporta as páginas do PDF já gerado, para revisão ou documentação."""
    import pymupdf

    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    paths = []
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc):
            path = destino / f"{Path(pdf).stem}_pagina_{i+1}.png"
            page.get_pixmap(dpi=140).save(str(path))
            paths.append(path)
    return paths
