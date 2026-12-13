# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Inicia o Hamming: ``python -m hamming`` abre o app no navegador.

Também é o que o atalho da área de trabalho chama (com ``pythonw``, sem janela). Se o
Hamming já estiver aberto, só abre o navegador de novo. Sem janela, as mensagens vão para
``hamming.log`` na pasta de dados, e o programa fecha pelo botão "Encerrar o Hamming".
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import urllib.request
import webbrowser

from . import __version__
from .config import pasta_dados
from .core.marca import ATRIBUICAO


def ja_aberto(url: str) -> bool:
    """Há um Hamming respondendo nesta porta?"""
    try:
        with urllib.request.urlopen(f"{url}/saude", timeout=1.5) as r:
            return json.load(r).get("app") == "hamming"
    except Exception:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(prog="hamming", description="Gerador de provas Hamming")
    parser.add_argument("--porta", type=int, default=8765)
    parser.add_argument("--sem-navegador", action="store_true", help="não abrir o navegador")
    args = parser.parse_args()

    # Aberto pelo pythonw (atalho): não há console, as mensagens vão para um arquivo.
    if sys.stdout is None or sys.stderr is None:
        log = open(pasta_dados() / "hamming.log", "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log

    url = f"http://127.0.0.1:{args.porta}"
    if ja_aberto(url):
        print(f"O Hamming já está aberto em {url}")
        if not args.sem_navegador:
            webbrowser.open(url)
        return

    if sys.platform.startswith("linux"):
        from .linux import integrar_ao_menu

        try:
            integrar_ao_menu()  # atalho no menu de aplicativos, quando roda do AppImage
        except OSError:
            pass

    print(f"Hamming {__version__} · {ATRIBUICAO}")
    print(f"Dados em: {pasta_dados()}")
    print(f"Abrindo {url}  (Ctrl+C ou o botão \"Encerrar o Hamming\" para fechar)")
    if not args.sem_navegador:
        threading.Timer(1.2, webbrowser.open, args=(url,)).start()

    import uvicorn

    from .web.app import criar_app

    app = criar_app(procurar_atualizacao=True)
    # Só escuta no próprio PC (127.0.0.1): ninguém da rede acessa o app.
    servidor = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.porta, log_level="warning"))
    app.state.encerrar = lambda: setattr(servidor, "should_exit", True)
    servidor.run()


if __name__ == "__main__":
    main()
