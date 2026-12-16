"""Consulta clientes da Gold e gera relatório HTML/PDF ou consulta em localhost."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
from urllib.parse import parse_qs, urlencode, urlsplit

import psycopg2

from src.database.config import PROJECT_ROOT
from src.report.data import (RelatorioErro, carregar_relatorio, conectar_gold, listar_clientes, versoes)
from src.report.export import capturar_paginas, gerar_pdf
from src.report.render import ASSETS, e, numero, percentual, renderizar_relatorio


def tela(conteudo, titulo="Relatório de cliente"):
    css = (ASSETS / "report.css").read_text(encoding="utf-8")
    return f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(titulo)}</title><style>{css}</style></head><body><main class="listing">{conteudo}</main></body></html>'


def pagina_versoes():
    with conectar_gold() as cursor:
        options = versoes(cursor)
    links = "".join(f'<li><a href="/?{e(urlencode({"versao":v["_source_sha256"],"arquivo":v["_source_file"]}))}">{e(v["_source_file"])} • {e(v["_source_sha256"][:12])}</a> ({numero(v["registros"])} registros)</li>' for v in options)
    return tela(f'<p class="eyebrow">Crédito em foco</p><h1>Selecionar versão</h1><p>As versões não são somadas para contar clientes. Escolha uma fonte.</p><ul>{links}</ul>')


def pagina_lista(checksum=None, arquivo=None, faixa=None, busca=None):
    v, registros = listar_clientes(checksum, arquivo, faixa, busca, 30)
    hidden = f'<input type="hidden" name="versao" value="{e(v["_source_sha256"])}"><input type="hidden" name="arquivo" value="{e(v["_source_file"])}">'
    options = '<option value="">Todas as faixas</option>' + "".join(f'<option{chr(32)+"selected" if f==faixa else ""}>{e(f)}</option>' for f in ("Baixo", "Médio", "Alto", "Não avaliado"))
    rows = []
    for r in registros:
        query = urlencode({"cliente": r["id_registro_credito"], "versao": v["_source_sha256"], "arquivo": v["_source_file"]})
        probability = percentual(float(r["probabilidade_default"])*100) if r["faixa"] != "Não avaliado" else "Não disponível"
        rows.append(f'<tr><td><a href="/?{e(query)}">Cliente {e(r["linha_origem"])}</a><br><code>{e(r["id_registro_credito"][:12])}</code></td><td>{e(r["finalidade_emprestimo_descricao"])}</td><td>{e(r["faixa"])}</td><td class="num">{e(probability)}</td></tr>')
    form = f'<form action="/clientes" method="get">{hidden}<div class="toolbar"><div><label for="busca">Número de origem ou prefixo da chave</label><input id="busca" name="busca" value="{e(busca or "")}"></div><div><label for="faixa">Faixa de risco</label><select id="faixa" name="faixa">{options}</select></div><button>Buscar</button></div></form>'
    return tela(f'<p class="eyebrow">Crédito em foco / carteira</p><h1>Selecionar cliente</h1><p class="muted">Primeiros 30 resultados, em ordem de origem. Busque pela posição original ou pela chave técnica; números excluídos no tratamento não aparecem.</p>{form}<table><thead><tr><th>Registro</th><th>Finalidade</th><th>Faixa</th><th class="num">Probabilidade</th></tr></thead><tbody>{"".join(rows)}</tbody></table>' + ('<p class="empty">Nenhum resultado neste filtro.</p>' if not rows else '') + f'<p class="small muted">Versão {e(v["_source_sha256"][:12])} • <a href="/versoes">Trocar versão</a></p>')


def criar_handler(navegador=None):
    class Handler(BaseHTTPRequestHandler):
        server_version = "RelatorioCliente/1.0"

        def resposta(self, body, status=200, content_type="text/html; charset=utf-8", filename=None):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            porta = self.server.server_port
            if self.headers.get("Host") not in (f"127.0.0.1:{porta}", f"localhost:{porta}"):
                self.resposta(tela("<h1>Acesso não permitido</h1>"), 403)
                return
            request = urlsplit(self.path)
            if request.path not in ("/", "/clientes", "/html", "/pdf", "/versoes"):
                self.resposta(tela("<h1>Página não encontrada</h1>"), 404)
                return
            params = parse_qs(request.query)
            get = lambda name: params.get(name, [None])[0] or None
            try:
                checksum, arquivo = get("versao"), get("arquivo")
                if request.path == "/versoes":
                    self.resposta(pagina_versoes())
                    return
                if not checksum:
                    with conectar_gold() as cursor:
                        if len(versoes(cursor)) != 1:
                            self.resposta(pagina_versoes())
                            return
                if request.path == "/clientes":
                    self.resposta(pagina_lista(checksum, arquivo, get("faixa"), get("busca")))
                    return
                escolha = get("cliente")
                linha = int(escolha) if escolha and escolha.isdecimal() and len(escolha) < 12 else None
                cliente = escolha if linha is None else None
                dados = carregar_relatorio(cliente, linha, checksum, arquivo)
                html = renderizar_relatorio(dados, interativo=request.path == "/")
                nome = "cliente_" + dados["cliente"]["id_registro_credito"]
                if request.path == "/pdf":
                    cache = PROJECT_ROOT / ".cache/relatorio"
                    cache.mkdir(parents=True, exist_ok=True)
                    with tempfile.TemporaryDirectory(prefix="http_", dir=cache) as folder:
                        pdf = gerar_pdf(html, Path(folder) / (nome + ".pdf"), navegador)
                        self.resposta(pdf.read_bytes(), content_type="application/pdf", filename=nome + ".pdf")
                else:
                    self.resposta(html, filename=nome + ".html" if request.path == "/html" else None)
            except RelatorioErro as exc:
                self.resposta(tela(f'<h1>Não foi possível consultar</h1><p>{e(exc)}</p><a href="/clientes">Selecionar outro cliente</a>'), 400)
            except psycopg2.Error:
                self.resposta(tela("<h1>Gold indisponível</h1><p>Confira a conexão e execute as etapas de construção da Gold e geração dos scores. Detalhes de conexão não são exibidos.</p>"), 503)
            except Exception:
                self.resposta(tela("<h1>Falha ao gerar relatório</h1><p>Confira a estrutura das tabelas Gold e as dependências do projeto.</p>"), 500)

        def log_message(self, format, *args):
            # Não registra chaves/seleções em logs HTTP.
            pass
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selected = parser.add_mutually_exclusive_group()
    selected.add_argument("--cliente", help="Chave técnica de 32 caracteres.")
    selected.add_argument("--linha", type=int, help="Posição original preservada na Gold.")
    parser.add_argument("--source-sha256")
    parser.add_argument("--source-file")
    parser.add_argument("--listar", action="store_true", help="Lista até 20 clientes da versão.")
    parser.add_argument("--faixa", choices=["Baixo", "Médio", "Alto", "Não avaliado"])
    parser.add_argument("--pdf", action="store_true", help="Além do HTML, gera um PDF A4.")
    parser.add_argument("--capturas", action="store_true", help="Gera PDF e PNGs das páginas em output/capturas.")
    parser.add_argument("--servir", action="store_true", help="Abre consulta HTTP em 127.0.0.1.")
    parser.add_argument("--porta", type=int, default=8765)
    parser.add_argument("--navegador", help="Caminho opcional para Chrome, Edge ou Chromium.")
    parser.add_argument("--saida", type=Path, default=PROJECT_ROOT / "output/reports")
    args = parser.parse_args()
    try:
        if args.servir:
            if not 1024 <= args.porta <= 65535:
                parser.error("Escolha uma porta entre 1024 e 65535.")
            server = ThreadingHTTPServer(("127.0.0.1", args.porta), criar_handler(args.navegador))
            print(f"Relatório disponível em http://127.0.0.1:{args.porta} • Ctrl+C encerra.", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
            return
        if args.listar:
            _, rows = listar_clientes(args.source_sha256, args.source_file, args.faixa)
            for r in rows:
                print(r["linha_origem"], r["id_registro_credito"], r["faixa"], r["finalidade_emprestimo_descricao"])
            return
        dados = carregar_relatorio(args.cliente, args.linha, args.source_sha256, args.source_file)
        html = renderizar_relatorio(dados)
        args.saida.mkdir(parents=True, exist_ok=True)
        nome = "cliente_" + dados["cliente"]["id_registro_credito"]
        destino = args.saida / (nome + ".html")
        destino.write_text(html, encoding="utf-8")
        print("HTML:", destino)
        if args.pdf or args.capturas:
            pdf_dir = PROJECT_ROOT / "output/pdf"
            pdf = gerar_pdf(html, pdf_dir / (nome + ".pdf"), args.navegador)
            print("PDF:", pdf)
            if args.capturas:
                for path in capturar_paginas(pdf, PROJECT_ROOT / "output/capturas"):
                    print("Captura:", path)
    except RelatorioErro as exc:
        raise SystemExit(str(exc)) from None
    except psycopg2.Error:
        raise SystemExit("Não foi possível ler a Gold. Confira o PostgreSQL, o .env e a construção das tabelas.") from None


if __name__ == "__main__":
    main()
