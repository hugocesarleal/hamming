# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Gera as versões de uma prova de forma determinística.

A versão ``k`` de uma prova com a seed ``s`` é sempre a mesma, em qualquer máquina e
versão do Python. Assim dá para reimprimir a versão 17 sem guardar o PDF. Por isso o
gerador pseudoaleatório é próprio (HMAC-SHA256 em modo contador), e não o ``random``.

Isso só roda no PC: o celular recebe o gabarito pronto pelo QR.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Hashable, Sequence
from dataclasses import dataclass

from .qr import MAX_ALTERNATIVAS, MIN_ALTERNATIVAS, letras


@dataclass(frozen=True)
class AlternativaBase:
    id: Hashable
    correta: bool = False
    fixa: bool = False  # ex.: "todas as anteriores" não muda de lugar


@dataclass(frozen=True)
class QuestaoBase:
    id: Hashable
    alternativas: tuple[AlternativaBase, ...]
    embaralhar_alternativas: bool = True
    fixa: bool = False  # a questão não muda de posição na prova


@dataclass(frozen=True)
class QuestaoNaVersao:
    id: Hashable
    numero_original: int  # 1-based
    alternativas: tuple[Hashable, ...]  # ids na ordem em que aparecem
    correta: int  # índice da correta em ``alternativas``


@dataclass(frozen=True)
class Versao:
    numero: int
    questoes: tuple[QuestaoNaVersao, ...]

    @property
    def gabarito(self) -> str:
        return "".join(letras(MAX_ALTERNATIVAS)[q.correta] for q in self.questoes)

    @property
    def ordem_original(self) -> tuple[int, ...]:
        return tuple(q.numero_original for q in self.questoes)


def nova_seed() -> bytes:
    return os.urandom(16)


class _Sorteio:
    """Gerador determinístico: HMAC-SHA256(seed, rótulo || contador)."""

    def __init__(self, seed: bytes, rotulo: str) -> None:
        self._seed = seed
        self._rotulo = rotulo.encode("utf-8")
        self._contador = 0

    def _u64(self) -> int:
        bloco = hmac.new(
            self._seed, self._rotulo + b"|" + self._contador.to_bytes(8, "big"), hashlib.sha256
        ).digest()
        self._contador += 1
        return int.from_bytes(bloco[:8], "big")

    def abaixo_de(self, n: int) -> int:
        """Inteiro uniforme em [0, n), sem viés (amostragem por rejeição)."""
        limite = (1 << 64) - (1 << 64) % n
        while True:
            valor = self._u64()
            if valor < limite:
                return valor % n

    def embaralhar_livres(self, itens: list, fixos: Sequence[bool]) -> list:
        """Fisher–Yates só entre as posições não fixas."""
        livres = [i for i, fixo in enumerate(fixos) if not fixo]
        resultado = list(itens)
        valores = [resultado[i] for i in livres]
        for i in range(len(valores) - 1, 0, -1):
            j = self.abaixo_de(i + 1)
            valores[i], valores[j] = valores[j], valores[i]
        for posicao, valor in zip(livres, valores):
            resultado[posicao] = valor
        return resultado


def validar(questoes: Sequence[QuestaoBase], alternativas: int) -> None:
    if not questoes:
        raise ValueError("a prova precisa de pelo menos uma questão")
    if not MIN_ALTERNATIVAS <= alternativas <= MAX_ALTERNATIVAS:
        raise ValueError(f"alternativas deve estar entre {MIN_ALTERNATIVAS} e {MAX_ALTERNATIVAS}")
    for n, q in enumerate(questoes, start=1):
        if not MIN_ALTERNATIVAS <= len(q.alternativas) <= alternativas:
            raise ValueError(f"questão {n}: deve ter entre {MIN_ALTERNATIVAS} e {alternativas} alternativas")
        if sum(a.correta for a in q.alternativas) != 1:
            raise ValueError(f"questão {n}: deve ter exatamente uma alternativa correta")


def gerar_versao(
    questoes: Sequence[QuestaoBase],
    seed: bytes,
    numero: int,
    alternativas: int = 5,
    embaralhar_questoes: bool = True,
) -> Versao:
    """Gera a versão ``numero`` (1-based) da prova.

    ``alternativas`` é o número de bolhas por questão na folha. Questões com menos
    alternativas apenas não usam as últimas letras.
    """
    validar(questoes, alternativas)
    if numero < 1:
        raise ValueError("o número da versão começa em 1")

    sorteio = _Sorteio(seed, f"versao:{numero}")
    indices = list(range(len(questoes)))
    if embaralhar_questoes:
        indices = sorteio.embaralhar_livres(indices, [q.fixa for q in questoes])

    resultado: list[QuestaoNaVersao] = []
    for indice in indices:
        q = questoes[indice]
        alts = list(q.alternativas)
        if q.embaralhar_alternativas:
            alts = sorteio.embaralhar_livres(alts, [a.fixa for a in alts])
        correta = next(i for i, a in enumerate(alts) if a.correta)
        resultado.append(QuestaoNaVersao(q.id, indice + 1, tuple(a.id for a in alts), correta))
    return Versao(numero, tuple(resultado))


def gerar_versoes(
    questoes: Sequence[QuestaoBase],
    seed: bytes,
    quantidade: int,
    alternativas: int = 5,
    embaralhar_questoes: bool = True,
) -> list[Versao]:
    return [
        gerar_versao(questoes, seed, n, alternativas, embaralhar_questoes)
        for n in range(1, quantidade + 1)
    ]
