# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Inicia o Hamming: ``python -m hamming`` abre o app no navegador."""

from __future__ import annotations

import argparse
import threading
import webbrowser

import uvicorn

from . import __version__
from .config import pasta_dados
from .core.marca import ATRIBUICAO


def main() -> None:
    parser = argparse.ArgumentParser(prog="hamming", description="Gerador de provas Hamming")
    parser.add_argument("--porta", type=int, default=8765)
    parser.add_argument("--sem-navegador", action="store_true", help="não abrir o navegador")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.porta}"
    print(f"Hamming {__version__} · {ATRIBUICAO}")
    print(f"Dados em: {pasta_dados()}")
    print(f"Abrindo {url}  (Ctrl+C para encerrar)")
    if not args.sem_navegador:
        threading.Timer(1.2, webbrowser.open, args=(url,)).start()

    from .web.app import criar_app

    # Só escuta no próprio PC (127.0.0.1): ninguém da rede acessa o app.
    uvicorn.run(criar_app(), host="127.0.0.1", port=args.porta, log_level="warning")


if __name__ == "__main__":
    main()
