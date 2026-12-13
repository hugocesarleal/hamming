# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Busca simples para as telas: ignora maiúsculas e acentos e exige todas as palavras."""

from __future__ import annotations

import unicodedata


def normalizar(texto: str | None) -> str:
    """Minúsculas, sem acentos e com espaços simples: "Ação  É" → "acao e"."""
    decomposto = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


def termos(busca: str | None) -> list[str]:
    return normalizar(busca).split()


def combina(busca: str | list[str] | None, *textos: str | None) -> bool:
    """Todas as palavras da busca aparecem em algum dos textos (busca vazia combina com tudo)."""
    palavras = termos(busca) if isinstance(busca, str) or busca is None else busca
    if not palavras:
        return True
    alvo = " ".join(normalizar(t) for t in textos if t)
    return all(p in alvo for p in palavras)
