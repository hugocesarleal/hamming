# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Posições da folha de respostas, em mm, no referencial dos marcadores.

Implementa spec/layout-folha.md. O app Android calcula exatamente o mesmo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .qr import MAX_ALTERNATIVAS, MIN_ALTERNATIVAS

VERSAO_LAYOUT = 1

# Marcadores: centros no referencial; deslocamento até a página A4.
QUADRO_LARGURA = 180.0
QUADRO_ALTURA = 267.0
DESLOCAMENTO_PAGINA = (15.0, 15.0)
MARCADOR_LADO = 8.0

LINHA = 8.0
PASSO = 7.0
DIAMETRO = 5.0
ROTULO = 10.0
ESPACO = 8.0
GRADE_X, GRADE_Y, GRADE_L, GRADE_A = 8.0, 56.0, 164.0, 203.0


@dataclass(frozen=True)
class Retangulo:
    x: float
    y: float
    largura: float
    altura: float

    def para_json(self) -> dict:
        return {"x": self.x, "y": self.y, "largura": self.largura, "altura": self.altura}


REGIAO_QR = Retangulo(8.0, 8.0, 36.0, 36.0)
REGIAO_NOME = Retangulo(50.0, 8.0, 122.0, 14.0)
REGIAO_INFO = Retangulo(50.0, 26.0, 122.0, 18.0)
REGIAO_GRADE = Retangulo(GRADE_X, GRADE_Y, GRADE_L, GRADE_A)
#: Aviso "Gerado por Hamming © ..." (marca.RODAPE_FOLHA), alinhado à direita, em ~6 pt.
#: Fica entre o fim da grade e a linha dos marcadores de baixo, a 6 mm do marcador.
REGIAO_RODAPE = Retangulo(90.0, 261.0, 80.0, 4.0)
RODAPE_TAMANHO_PT = 6.0

MARCADORES = (
    (0.0, 0.0),
    (QUADRO_LARGURA, 0.0),
    (0.0, QUADRO_ALTURA),
    (QUADRO_LARGURA, QUADRO_ALTURA),
)


@dataclass(frozen=True)
class Bolha:
    questao: int  # 1-based, posição na folha
    alternativa: int  # 0 = A
    x: float  # centro
    y: float


@dataclass(frozen=True)
class Rotulo:
    questao: int
    x: float  # canto esquerdo
    y: float  # centro vertical da linha


@dataclass(frozen=True)
class LayoutFolha:
    questoes: int
    alternativas: int
    colunas: int
    linhas: int
    bolhas: tuple[Bolha, ...]
    rotulos: tuple[Rotulo, ...]

    def bolha(self, questao: int, alternativa: int) -> Bolha:
        return self.bolhas[(questao - 1) * self.alternativas + alternativa]

    def para_json(self) -> dict:
        return {
            "questoes": self.questoes,
            "alternativas": self.alternativas,
            "colunas": self.colunas,
            "linhas": self.linhas,
            "bolhas": [[b.questao, b.alternativa, b.x, b.y] for b in self.bolhas],
        }


def largura_coluna(alternativas: int) -> float:
    return ROTULO + alternativas * PASSO


def max_linhas() -> int:
    return math.floor(GRADE_A / LINHA)


def max_colunas(alternativas: int) -> int:
    return math.floor((GRADE_L + ESPACO) / (largura_coluna(alternativas) + ESPACO))


def capacidade(alternativas: int) -> int:
    """Máximo de questões que cabem numa folha com esse número de alternativas."""
    return max_linhas() * max_colunas(alternativas)


def layout(questoes: int, alternativas: int) -> LayoutFolha:
    if not MIN_ALTERNATIVAS <= alternativas <= MAX_ALTERNATIVAS:
        raise ValueError(f"alternativas deve estar entre {MIN_ALTERNATIVAS} e {MAX_ALTERNATIVAS}")
    if questoes < 1:
        raise ValueError("a folha precisa de pelo menos 1 questão")
    colunas = math.ceil(questoes / max_linhas())
    if colunas > max_colunas(alternativas):
        raise ValueError(
            f"{questoes} questões com {alternativas} alternativas não cabem numa folha "
            f"(máximo {capacidade(alternativas)})"
        )
    linhas = math.ceil(questoes / colunas)
    lc = largura_coluna(alternativas)
    largura_bloco = colunas * lc + (colunas - 1) * ESPACO
    x_inicio = GRADE_X + (GRADE_L - largura_bloco) / 2

    bolhas: list[Bolha] = []
    rotulos: list[Rotulo] = []
    for i in range(questoes):
        c, r = divmod(i, linhas)
        x_coluna = x_inicio + c * (lc + ESPACO)
        y = GRADE_Y + r * LINHA + LINHA / 2
        rotulos.append(Rotulo(i + 1, x_coluna, y))
        for j in range(alternativas):
            bolhas.append(Bolha(i + 1, j, x_coluna + ROTULO + j * PASSO + PASSO / 2, y))
    return LayoutFolha(questoes, alternativas, colunas, linhas, tuple(bolhas), tuple(rotulos))


def para_pagina(x: float, y: float) -> tuple[float, float]:
    """Converte do referencial dos marcadores para coordenadas na página A4 (mm)."""
    return x + DESLOCAMENTO_PAGINA[0], y + DESLOCAMENTO_PAGINA[1]
