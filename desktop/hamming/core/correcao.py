# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Cálculo da nota a partir das respostas lidas (spec/formato-qr.md, seção Correção).

O app Android implementa a mesma regra; ``spec/vetores/correcao.json`` garante que os
dois lados batem.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from .qr import ANULADA, DadosFolha, letras

BRANCO = "-"
MULTIPLA = "*"


class Situacao(str, Enum):
    CERTA = "certa"
    ERRADA = "errada"
    BRANCO = "branco"
    MULTIPLA = "multipla"
    ANULADA = "anulada"


@dataclass(frozen=True)
class Resultado:
    situacoes: tuple[Situacao, ...]
    acertos: int
    pontos: float
    total: float
    nota: float


def corrigir(
    dados: DadosFolha, respostas: str, anuladas_originais: Iterable[int] = ()
) -> Resultado:
    """Corrige uma folha.

    ``respostas`` tem um caractere por questão: letra marcada, ``-`` (branco) ou
    ``*`` (mais de uma). ``anuladas_originais`` são números de questões *originais*
    anuladas depois da impressão.
    """
    if len(respostas) != dados.questoes:
        raise ValueError(f"esperava {dados.questoes} respostas, recebi {len(respostas)}")
    validas = set(letras(dados.alternativas)) | {BRANCO, MULTIPLA}
    if not set(respostas) <= validas:
        raise ValueError(f"resposta com caractere inválido: {respostas!r}")

    anuladas = set(anuladas_originais)
    pesos = dados.pesos or (1.0,) * dados.questoes
    situacoes: list[Situacao] = []
    pontos = 0.0
    for i, resposta in enumerate(respostas):
        if dados.gabarito[i] == ANULADA or dados.ordem_original[i] in anuladas:
            situacao = Situacao.ANULADA
        elif resposta == BRANCO:
            situacao = Situacao.BRANCO
        elif resposta == MULTIPLA:
            situacao = Situacao.MULTIPLA
        elif resposta == dados.gabarito[i]:
            situacao = Situacao.CERTA
        else:
            situacao = Situacao.ERRADA
        if situacao in (Situacao.CERTA, Situacao.ANULADA):
            pontos += pesos[i]
        situacoes.append(situacao)

    total = float(sum(pesos))
    acertos = sum(s in (Situacao.CERTA, Situacao.ANULADA) for s in situacoes)
    return Resultado(tuple(situacoes), acertos, pontos, total, dados.nota_maxima * pontos / total)
