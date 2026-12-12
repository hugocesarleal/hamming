# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Onde o Hamming guarda os dados no PC."""

from __future__ import annotations

import os
from pathlib import Path


def pasta_dados() -> Path:
    """Pasta dos dados do usuário: banco e imagens.

    Padrão: ``~/Documents/Hamming``. Dá para trocar com a variável ``HAMMING_DADOS``.
    """
    pasta = Path(os.environ.get("HAMMING_DADOS") or Path.home() / "Documents" / "Hamming")
    (pasta / "imagens").mkdir(parents=True, exist_ok=True)
    return pasta


def caminho_banco() -> Path:
    return pasta_dados() / "hamming.db"


def pasta_imagens() -> Path:
    return pasta_dados() / "imagens"
