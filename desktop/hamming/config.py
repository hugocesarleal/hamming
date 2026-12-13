# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Onde o Hamming guarda os dados no PC."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def pasta_documentos() -> Path:
    casa = Path.home()
    if sys.platform.startswith("linux") and not (casa / "Documents" / "Hamming").is_dir():
        # pasta de documentos do usuário (xdg-user-dirs), traduzida conforme o idioma
        config = Path(os.environ.get("XDG_CONFIG_HOME") or casa / ".config") / "user-dirs.dirs"
        try:
            for linha in config.read_text(encoding="utf-8").splitlines():
                if linha.startswith("XDG_DOCUMENTS_DIR="):
                    valor = linha.split("=", 1)[1].strip().strip('"').replace("$HOME", str(casa))
                    if valor and Path(valor) != casa:
                        return Path(valor)
        except OSError:
            pass
    return casa / "Documents"


def pasta_dados() -> Path:
    """Pasta dos dados do usuário: banco e imagens.

    Padrão: ``Hamming`` dentro da pasta de documentos (``~/Documents``; no Linux, a pasta de
    documentos do sistema, que pode ser ``~/Documentos``). Dá para trocar com a variável
    ``HAMMING_DADOS``.
    """
    pasta = Path(os.environ.get("HAMMING_DADOS") or pasta_documentos() / "Hamming")
    (pasta / "imagens").mkdir(parents=True, exist_ok=True)
    return pasta


def caminho_banco() -> Path:
    return pasta_dados() / "hamming.db"


def pasta_imagens() -> Path:
    return pasta_dados() / "imagens"


def pasta_correcoes() -> Path:
    """Fotos das folhas corrigidas no PC."""
    pasta = pasta_dados() / "correcoes"
    pasta.mkdir(exist_ok=True)
    return pasta
