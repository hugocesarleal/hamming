# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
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


def etiquetas(texto: str | None) -> list[str]:
    """Etiquetas de um campo separado por vírgula, sem repetidas (maiúsculas e acentos à parte)."""
    vistas: dict[str, str] = {}
    for parte in (texto or "").split(","):
        limpa = " ".join(parte.split())
        if limpa and normalizar(limpa) not in vistas:
            vistas[normalizar(limpa)] = limpa
    return list(vistas.values())


def juntar_etiquetas(texto: str | None) -> str:
    return ", ".join(etiquetas(texto))


def tem_etiqueta(texto: str | None, etiqueta: str | None) -> bool:
    """O campo tem a etiqueta (filtro vazio aceita tudo)."""
    if not etiqueta:
        return True
    alvo = normalizar(etiqueta)
    return any(normalizar(e) == alvo for e in etiquetas(texto))


def todas_as_etiquetas(*campos: str | None) -> list[str]:
    """União das etiquetas de vários campos, em ordem alfabética."""
    return sorted(etiquetas(",".join(c for c in campos if c)), key=normalizar)
