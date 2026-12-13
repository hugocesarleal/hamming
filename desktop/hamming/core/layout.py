# Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
"""Posições do bloco de respostas, em mm, no referencial dos marcadores.

Implementa spec/layout-folha.md (versão 2). O app Android calcula exatamente o mesmo.

O bloco fica no alto da 1ª página do caderno: QR à esquerda, bolhas à direita e um
marcador preto em cada canto. A largura é fixa; a altura depende de quantas linhas de
bolhas a prova tem.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .qr import MAX_ALTERNATIVAS, MIN_ALTERNATIVAS

VERSAO_LAYOUT = 2

# Marcadores: centros no referencial; deslocamento até a página A4.
QUADRO_LARGURA = 180.0
DESLOCAMENTO_PAGINA = (15.0, 56.0)
MARCADOR_LADO = 8.0

LINHA = 6.5
PASSO = 6.0
DIAMETRO = 4.5
ROTULO = 9.0
ESPACO = 4.0
MARGEM = 6.0  # do centro dos marcadores até o conteúdo (topo)
GRADE_X, GRADE_L = 50.0, 126.0
QR_X, QR_LADO = 8.0, 38.0
DIVISORIA_X = 48.0  # linha fina entre o QR e a grade
LINHAS_MIN = 5  # com menos linhas, o bloco tem a altura do QR
LINHAS_MAX = 30
BASE = 7.0  # do fim do conteúdo até o centro dos marcadores de baixo (cabe o rodapé)


@dataclass(frozen=True)
class Retangulo:
    x: float
    y: float
    largura: float
    altura: float

    def para_json(self) -> dict:
        return {"x": self.x, "y": self.y, "largura": self.largura, "altura": self.altura}


RODAPE_X, RODAPE_LARGURA, RODAPE_ALTURA = 90.0, 80.0, 4.0

# Campo "Aluno:" do cabeçalho do caderno, acima do bloco (y negativo). Informativo: o app
# recorta dali o nome escrito à mão nas folhas sem nome (spec/layout-folha.md).
CAMPO_NOME = Retangulo(0.0, -32.9, 110.0, 5.4)
RODAPE_TAMANHO_PT = 6.0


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
    altura: float  # distância entre os centros dos marcadores de cima e de baixo
    bolhas: tuple[Bolha, ...]
    rotulos: tuple[Rotulo, ...]

    def bolha(self, questao: int, alternativa: int) -> Bolha:
        return self.bolhas[(questao - 1) * self.alternativas + alternativa]

    @property
    def marcadores(self) -> tuple[tuple[float, float], ...]:
        """Centros: superior esquerdo, superior direito, inferior esquerdo, inferior direito."""
        return ((0.0, 0.0), (QUADRO_LARGURA, 0.0), (0.0, self.altura), (QUADRO_LARGURA, self.altura))

    @property
    def grade(self) -> Retangulo:
        return Retangulo(GRADE_X, grade_y(self.linhas), GRADE_L, self.linhas * LINHA)

    @property
    def qr(self) -> Retangulo:
        return regiao_qr(self.altura)

    @property
    def rodape(self) -> Retangulo:
        """Aviso "Gerado por Hamming © ..." (marca.RODAPE_FOLHA), alinhado à direita, em ~6 pt."""
        return Retangulo(RODAPE_X, self.altura - BASE + 1.0, RODAPE_LARGURA, RODAPE_ALTURA)

    def para_json(self) -> dict:
        return {
            "questoes": self.questoes,
            "alternativas": self.alternativas,
            "colunas": self.colunas,
            "linhas": self.linhas,
            "altura": self.altura,
            "qr": self.qr.para_json(),
            "bolhas": [[b.questao, b.alternativa, b.x, b.y] for b in self.bolhas],
        }


def largura_coluna(alternativas: int) -> float:
    return ROTULO + alternativas * PASSO


def max_colunas(alternativas: int) -> int:
    return math.floor((GRADE_L + ESPACO) / (largura_coluna(alternativas) + ESPACO))


def capacidade(alternativas: int) -> int:
    """Máximo de linhas de bolhas que cabem no bloco com esse número de alternativas."""
    return LINHAS_MAX * max_colunas(alternativas)


def altura(linhas: int) -> float:
    """Distância entre os marcadores de cima e de baixo para uma grade com tantas linhas."""
    return MARGEM + max(QR_LADO, linhas * LINHA) + BASE


def _faixa(altura_bloco: float) -> float:
    """Altura da faixa de conteúdo (QR e grade), que começa em y = MARGEM."""
    return altura_bloco - BASE - MARGEM


def regiao_qr(altura_bloco: float) -> Retangulo:
    """O QR (com zona de silêncio) fica centralizado na altura da faixa de conteúdo."""
    return Retangulo(QR_X, MARGEM + (_faixa(altura_bloco) - QR_LADO) / 2, QR_LADO, QR_LADO)


def grade_y(linhas: int) -> float:
    """A grade também fica centralizada na faixa (só muda quando é mais baixa que o QR)."""
    return MARGEM + (_faixa(altura(linhas)) - linhas * LINHA) / 2


def layout(questoes: int, alternativas: int) -> LayoutFolha:
    if not MIN_ALTERNATIVAS <= alternativas <= MAX_ALTERNATIVAS:
        raise ValueError(f"alternativas deve estar entre {MIN_ALTERNATIVAS} e {MAX_ALTERNATIVAS}")
    if questoes < 1:
        raise ValueError("a folha precisa de pelo menos 1 questão")
    # O menor bloco possível: o máximo de colunas, mas sem ficar mais baixo que o QR.
    linhas = max(min(questoes, LINHAS_MIN), math.ceil(questoes / max_colunas(alternativas)))
    if linhas > LINHAS_MAX:
        raise ValueError(
            f"{questoes} questões com {alternativas} alternativas não cabem na folha "
            f"(máximo {capacidade(alternativas)})"
        )
    colunas = math.ceil(questoes / linhas)
    lc = largura_coluna(alternativas)
    largura_bloco = colunas * lc + (colunas - 1) * ESPACO
    x_inicio = GRADE_X + (GRADE_L - largura_bloco) / 2
    y_inicio = grade_y(linhas)

    bolhas: list[Bolha] = []
    rotulos: list[Rotulo] = []
    for i in range(questoes):
        c, r = divmod(i, linhas)
        x_coluna = x_inicio + c * (lc + ESPACO)
        y = y_inicio + r * LINHA + LINHA / 2
        rotulos.append(Rotulo(i + 1, x_coluna, y))
        for j in range(alternativas):
            bolhas.append(Bolha(i + 1, j, x_coluna + ROTULO + j * PASSO + PASSO / 2, y))
    return LayoutFolha(questoes, alternativas, colunas, linhas, altura(linhas), tuple(bolhas), tuple(rotulos))


def para_pagina(x: float, y: float) -> tuple[float, float]:
    """Converte do referencial dos marcadores para coordenadas na página A4 (mm)."""
    return x + DESLOCAMENTO_PAGINA[0], y + DESLOCAMENTO_PAGINA[1]
