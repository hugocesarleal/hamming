import pytest

from gerador_provas.core import layout as L


@pytest.mark.parametrize("a,esperado", [(2, 125), (3, 100), (4, 75), (5, 75), (6, 50)])
def test_capacidade(a, esperado):
    assert L.capacidade(a) == esperado


@pytest.mark.parametrize("q,a", [(1, 2), (25, 5), (26, 5), (75, 5), (125, 2), (50, 6), (37, 3)])
def test_tudo_dentro_da_grade_e_sem_sobreposicao(q, a):
    lay = L.layout(q, a)
    r = L.DIAMETRO / 2
    g = L.REGIAO_GRADE
    for b in lay.bolhas:
        assert g.x <= b.x - r and b.x + r <= g.x + g.largura
        assert g.y <= b.y - r and b.y + r <= g.y + g.altura
    centros = {(round(b.x, 6), round(b.y, 6)) for b in lay.bolhas}
    assert len(centros) == q * a
    for rot in lay.rotulos:
        assert g.x <= rot.x


def test_ordem_por_coluna():
    lay = L.layout(30, 5)  # 2 colunas de 15
    assert (lay.colunas, lay.linhas) == (2, 15)
    assert lay.bolha(15, 0).x == lay.bolha(1, 0).x
    assert lay.bolha(16, 0).x > lay.bolha(15, 0).x
    assert lay.bolha(16, 0).y == lay.bolha(1, 0).y


def test_grade_nao_invade_cabecalho():
    for regiao in (L.REGIAO_QR, L.REGIAO_NOME, L.REGIAO_INFO):
        assert regiao.y + regiao.altura <= L.REGIAO_GRADE.y


def test_marcadores_dentro_da_pagina_a4():
    meio = L.MARCADOR_LADO / 2
    for x, y in L.MARCADORES:
        px, py = L.para_pagina(x, y)
        assert 5 <= px - meio and px + meio <= 205
        assert 5 <= py - meio and py + meio <= 292
