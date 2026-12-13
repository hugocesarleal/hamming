# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Cálculo da nota a partir das respostas lidas (spec/formato-qr.md, seção Correção).

O app Android implementa a mesma regra; ``spec/vetores/correcao.json`` garante que os
dois lados batem.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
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
    situacoes: tuple[Situacao, ...]  # uma por linha da folha
    acertos: int  # linhas certas ou anuladas
    pontos: float  # fechadas + abertas, na escala dos pesos
    total: float  # soma de todos os pesos (fechadas + abertas)
    nota: float
    pontos_questoes: tuple[float, ...] = ()  # por questão fechada, na ordem da folha
    abertas_pendentes: bool = False  # há questões abertas sem nota lançada


def corrigir(
    dados: DadosFolha,
    respostas: str,
    anuladas_originais: Iterable[int] = (),
    notas_abertas: Sequence[float] | None = None,
) -> Resultado:
    """Corrige uma folha.

    ``respostas`` tem um caractere por linha da folha: a bolha marcada (``A`` = primeira),
    ``-`` (branco) ou ``*`` (mais de uma). ``anuladas_originais`` são números de questões
    *originais* anuladas depois da impressão. ``notas_abertas`` traz, para cada questão
    aberta, a fração obtida (0 a 1); ``None`` = ainda não lançadas (contam como 0).
    """
    if len(respostas) != dados.questoes:
        raise ValueError(f"esperava {dados.questoes} respostas, recebi {len(respostas)}")
    for i, resposta in enumerate(respostas):
        if resposta not in set(letras(dados.bolhas_na_linha(i))) | {BRANCO, MULTIPLA}:
            raise ValueError(f"resposta com caractere inválido na linha {i + 1}: {respostas!r}")
    abertas = dados.abertas or ()
    if notas_abertas is not None:
        if len(notas_abertas) != len(abertas):
            raise ValueError(f"esperava {len(abertas)} notas de questões abertas")
        if any(not 0 <= n <= 1 for n in notas_abertas):
            raise ValueError("as notas das questões abertas são frações entre 0 e 1")

    anuladas = set(anuladas_originais)
    pesos = dados.pesos or (1.0,) * dados.fechadas
    questao_da_linha = dados.questao_da_linha()
    linhas_por_questao = dados.linhas_por_questao or (1,) * dados.fechadas

    situacoes: list[Situacao] = []
    certas_por_questao = [0] * dados.fechadas
    for i, resposta in enumerate(respostas):
        k = questao_da_linha[i]
        if dados.gabarito[i] == ANULADA or dados.ordem_original[k] in anuladas:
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
            certas_por_questao[k] += 1
        situacoes.append(situacao)

    pontos_questoes = tuple(
        pesos[k] * certas_por_questao[k] / linhas_por_questao[k] for k in range(dados.fechadas)
    )
    pontos_abertas = sum(p * n for p, n in zip(abertas, notas_abertas or (0.0,) * len(abertas)))
    pontos = sum(pontos_questoes) + pontos_abertas
    total = float(sum(pesos)) + float(sum(abertas))
    acertos = sum(s in (Situacao.CERTA, Situacao.ANULADA) for s in situacoes)
    return Resultado(
        tuple(situacoes),
        acertos,
        pontos,
        total,
        dados.nota_maxima * pontos / total,
        pontos_questoes,
        bool(abertas) and notas_abertas is None,
    )
