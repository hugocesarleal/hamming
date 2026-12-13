# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
"""Posições do bloco de respostas, em mm, no referencial dos marcadores.

Implementa spec/layout-folha.md (versão 3). O app Android calcula exatamente o mesmo.

O bloco fica no alto da 1ª página do caderno: QR à esquerda, bolhas à direita e um
marcador preto em cada canto. A largura é fixa; a altura depende de quantas linhas de
bolhas a prova tem. A grade tem 2 ou 3 colunas, encostada à direita; o QR cresce no espaço
que sobra à esquerda, sem aumentar a altura do bloco.

As folhas do layout 2 (QR ``GP2``/``GP1``, impressas até a versão 0.7) continuam sendo lidas
na correção: ``layout(q, a, versao=2)``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .qr import MAX_ALTERNATIVAS, MIN_ALTERNATIVAS

VERSAO_LAYOUT = 3

# Marcadores: centros no referencial; deslocamento até a página A4.
QUADRO_LARGURA = 180.0
DESLOCAMENTO_PAGINA = (15.0, 56.0)
MARCADOR_LADO = 8.0

LINHA = 6.5
PASSO = 6.0
DIAMETRO = 4.5
ROTULO = 9.0
ESPACO = 3.0
MARGEM = 6.0  # do centro dos marcadores até o conteúdo (topo)
GRADE_FIM = 176.0  # a grade fica encostada à direita e termina aqui
QR_X = 5.0  # começo da região do QR (o QR já traz a zona de silêncio)
QR_LADO = 38.0  # lado mínimo do QR; ele cresce até QR_MAX com o espaço livre
QR_MAX = 70.0
FOLGA_DIVISORIA = 2.0  # da divisória até o QR e até a grade
COLUNAS_MAX = 3
GRADE_L = GRADE_FIM - (QR_X + QR_LADO + 2 * FOLGA_DIVISORIA)  # largura máxima da grade
LINHAS_MAX = 30
BASE = 7.0  # do fim do conteúdo até o centro dos marcadores de baixo (cabe o rodapé)

# Layout 2: grade centralizada, QR fixo de 38 mm em x = 8, no mínimo 5 linhas.
V2_ESPACO = 4.0
V2_GRADE_X = 50.0
V2_GRADE_L = 126.0
V2_QR_X = 8.0
V2_LINHAS_MIN = 5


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
# Na versão 2 do layout era Retangulo(0.0, -32.9, 110.0, 5.4).
CAMPO_NOME = Retangulo(0.0, -27.3, 110.0, 6.1)
CAMPO_NOME_V2 = Retangulo(0.0, -32.9, 110.0, 5.4)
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
    grade_x: float  # começo da grade
    qr_lado: float
    qr_x: float = QR_X
    versao: int = VERSAO_LAYOUT

    def bolha(self, questao: int, alternativa: int) -> Bolha:
        return self.bolhas[(questao - 1) * self.alternativas + alternativa]

    @property
    def marcadores(self) -> tuple[tuple[float, float], ...]:
        """Centros: superior esquerdo, superior direito, inferior esquerdo, inferior direito."""
        return ((0.0, 0.0), (QUADRO_LARGURA, 0.0), (0.0, self.altura), (QUADRO_LARGURA, self.altura))

    @property
    def grade(self) -> Retangulo:
        return Retangulo(self.grade_x, grade_y(self.linhas), GRADE_FIM - self.grade_x, self.linhas * LINHA)

    @property
    def divisoria_x(self) -> float:
        """Linha fina logo depois do QR (quando sobra espaço, a grade fica longe dela)."""
        return QR_X + self.qr_lado + FOLGA_DIVISORIA

    @property
    def qr(self) -> Retangulo:
        """QR encostado em QR_X e centralizado na altura da faixa."""
        return Retangulo(self.qr_x, MARGEM + (_faixa(self.altura) - self.qr_lado) / 2, self.qr_lado, self.qr_lado)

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


def max_colunas(alternativas: int, versao: int = VERSAO_LAYOUT) -> int:
    if versao == 2:
        return math.floor((V2_GRADE_L + V2_ESPACO) / (largura_coluna(alternativas) + V2_ESPACO))
    return min(COLUNAS_MAX, math.floor((GRADE_L + ESPACO) / (largura_coluna(alternativas) + ESPACO)))


def capacidade(alternativas: int, versao: int = VERSAO_LAYOUT) -> int:
    """Máximo de linhas de bolhas que cabem no bloco com esse número de alternativas."""
    return LINHAS_MAX * max_colunas(alternativas, versao)


def altura(linhas: int) -> float:
    """Distância entre os marcadores de cima e de baixo para uma grade com tantas linhas."""
    return MARGEM + max(QR_LADO, linhas * LINHA) + BASE


def _faixa(altura_bloco: float) -> float:
    """Altura da faixa de conteúdo (QR e grade), que começa em y = MARGEM."""
    return altura_bloco - BASE - MARGEM


def grade_y(linhas: int) -> float:
    """A grade também fica centralizada na faixa (só muda quando é mais baixa que o QR)."""
    return MARGEM + (_faixa(altura(linhas)) - linhas * LINHA) / 2


ALTURA_MIN = altura(1)
ALTURA_MAX = altura(LINHAS_MAX)


def altura_mais_proxima(estimativa: float) -> float:
    """A altura de bloco possível mais perto de uma estimativa (ex.: medida na foto)."""
    return min((altura(n) for n in range(1, LINHAS_MAX + 1)), key=lambda h: abs(h - estimativa))


def regiao_qr(altura_bloco: float) -> Retangulo:
    """Antes de decifrar o QR, o tamanho dele não é conhecido: esta é a maior região que ele
    pode ocupar num bloco dessa altura (contém o QR de qualquer prova, nos layouts 2 e 3)."""
    lado = min(QR_MAX, max(QR_LADO, _faixa(altura_bloco)))
    return Retangulo(QR_X, MARGEM + (_faixa(altura_bloco) - lado) / 2, max(lado, V2_QR_X + QR_LADO - QR_X), lado)


def nucleo_qr(altura_bloco: float) -> Retangulo:
    """Região que fica dentro do QR em qualquer prova (para achar a orientação pela textura)."""
    return Retangulo(V2_QR_X, MARGEM + (_faixa(altura_bloco) - QR_LADO) / 2, QR_X + QR_LADO - V2_QR_X, QR_LADO)


def layout(questoes: int, alternativas: int, versao: int = VERSAO_LAYOUT) -> LayoutFolha:
    if not MIN_ALTERNATIVAS <= alternativas <= MAX_ALTERNATIVAS:
        raise ValueError(f"alternativas deve estar entre {MIN_ALTERNATIVAS} e {MAX_ALTERNATIVAS}")
    if questoes < 1:
        raise ValueError("a folha precisa de pelo menos 1 questão")
    if versao not in (2, 3):
        raise ValueError(f"layout desconhecido: {versao}")
    # O menor bloco possível: o máximo de colunas (até 3); o bloco nunca é mais baixo que o QR.
    linhas = math.ceil(questoes / max_colunas(alternativas, versao))
    if versao == 2:
        linhas = max(min(questoes, V2_LINHAS_MIN), linhas)
    if linhas > LINHAS_MAX:
        raise ValueError(
            f"{questoes} questões com {alternativas} alternativas não cabem na folha "
            f"(máximo {capacidade(alternativas, versao)})"
        )
    colunas = math.ceil(questoes / linhas)
    lc = largura_coluna(alternativas)
    espaco = V2_ESPACO if versao == 2 else ESPACO
    largura_bloco = colunas * lc + (colunas - 1) * espaco
    if versao == 2:
        x_inicio = V2_GRADE_X + (V2_GRADE_L - largura_bloco) / 2
    else:
        x_inicio = GRADE_FIM - largura_bloco
    y_inicio = grade_y(linhas)
    # O QR ocupa o espaço livre à esquerda da grade, sem aumentar a altura do bloco.
    livre = x_inicio - 2 * FOLGA_DIVISORIA - QR_X
    qr_lado = QR_LADO if versao == 2 else max(QR_LADO, min(QR_MAX, livre, _faixa(altura(linhas))))

    bolhas: list[Bolha] = []
    rotulos: list[Rotulo] = []
    for i in range(questoes):
        c, r = divmod(i, linhas)
        x_coluna = x_inicio + c * (lc + espaco)
        y = y_inicio + r * LINHA + LINHA / 2
        rotulos.append(Rotulo(i + 1, x_coluna, y))
        for j in range(alternativas):
            bolhas.append(Bolha(i + 1, j, x_coluna + ROTULO + j * PASSO + PASSO / 2, y))
    return LayoutFolha(
        questoes, alternativas, colunas, linhas, altura(linhas), tuple(bolhas), tuple(rotulos), x_inicio, qr_lado,
        V2_QR_X if versao == 2 else QR_X, versao,
    )


def para_pagina(x: float, y: float) -> tuple[float, float]:
    """Converte do referencial dos marcadores para coordenadas na página A4 (mm)."""
    return x + DESLOCAMENTO_PAGINA[0], y + DESLOCAMENTO_PAGINA[1]
