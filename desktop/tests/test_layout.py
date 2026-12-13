# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
import pytest

from hamming.core import layout as L


@pytest.mark.parametrize("a,esperado", [(2, 90), (3, 90), (4, 90), (5, 90), (6, 60)])
def test_capacidade(a, esperado):
    assert L.capacidade(a) == esperado


@pytest.mark.parametrize("q,a", [(1, 2), (5, 5), (16, 5), (26, 5), (90, 5), (90, 2), (60, 6), (37, 3), (28, 6), (4, 6)])
def test_tudo_dentro_da_grade_e_sem_sobreposicao(q, a):
    lay = L.layout(q, a)
    r = L.DIAMETRO / 2
    g = lay.grade
    for b in lay.bolhas:
        assert g.x <= b.x - r and b.x + r <= g.x + g.largura
        assert g.y <= b.y - r and b.y + r <= g.y + g.altura
    centros = {(round(b.x, 6), round(b.y, 6)) for b in lay.bolhas}
    assert len(centros) == q * a
    for rot in lay.rotulos:
        assert g.x <= rot.x
    # a grade não encosta no QR nem nos marcadores da direita
    assert lay.qr.x + lay.qr.largura < lay.divisoria_x < g.x
    assert L.QR_LADO <= lay.qr.largura <= L.QR_MAX
    assert lay.qr.altura <= max(L.QR_LADO, lay.linhas * L.LINHA)  # o QR não aumenta o bloco
    assert lay.qr.x >= L.MARCADOR_LADO / 2
    assert lay.qr.y >= L.MARCADOR_LADO / 2 and lay.qr.y + lay.qr.altura < lay.rodape.y
    assert g.x + g.largura <= L.QUADRO_LARGURA - L.MARCADOR_LADO / 2
    assert g.y >= L.MARCADOR_LADO / 2
    assert g.y + g.altura < lay.rodape.y


def test_bloco_o_mais_baixo_possivel():
    lay = L.layout(16, 5)  # 3 colunas de 6
    assert (lay.colunas, lay.linhas) == (3, 6)
    assert lay.altura == pytest.approx(L.MARGEM + max(L.QR_LADO, 6 * L.LINHA) + L.BASE)
    pequeno = L.layout(3, 5)  # poucas linhas: espalhadas em 3 colunas, altura do QR
    assert (pequeno.colunas, pequeno.linhas) == (3, 1)
    assert pequeno.altura == L.MARGEM + L.QR_LADO + L.BASE
    assert (L.layout(4, 5).colunas, L.layout(4, 5).linhas) == (2, 2)


@pytest.mark.parametrize("q,a,colunas", [(10, 5, 3), (45, 5, 3), (28, 6, 2), (60, 6, 2), (90, 2, 3), (2, 6, 2)])
def test_duas_ou_tres_colunas(q, a, colunas):
    assert L.layout(q, a).colunas == colunas


def test_qr_cresce_com_o_espaco_livre():
    assert L.layout(28, 6).qr.largura == L.QR_MAX  # 2 colunas e 14 linhas: espaço de sobra
    assert L.layout(45, 5).qr.largura > L.QR_LADO  # 3 colunas: um pouco maior
    assert L.layout(10, 5).qr.largura == L.QR_LADO  # bloco baixo: o QR limita a altura


@pytest.mark.parametrize("q", [3, 16, 40, 90])
def test_qr_e_grade_centralizados_na_faixa(q):
    lay = L.layout(q, 5)
    meio = (L.MARGEM + lay.altura - L.BASE) / 2
    assert lay.qr.y + lay.qr.altura / 2 == pytest.approx(meio)
    assert lay.grade.y + lay.grade.altura / 2 == pytest.approx(meio)


def test_ordem_por_coluna():
    lay = L.layout(30, 5)  # 3 colunas de 10
    assert (lay.colunas, lay.linhas) == (3, 10)
    assert lay.bolha(10, 0).x == lay.bolha(1, 0).x
    assert lay.bolha(11, 0).x > lay.bolha(10, 0).x
    assert lay.bolha(11, 0).y == lay.bolha(1, 0).y


@pytest.mark.parametrize("q,a", [(91, 5), (61, 6), (91, 2)])
def test_acima_da_capacidade(q, a):
    with pytest.raises(ValueError):
        L.layout(q, a)


@pytest.mark.parametrize("q", [1, 16, 90])
def test_marcadores_dentro_da_pagina_a4(q):
    meio = L.MARCADOR_LADO / 2
    for x, y in L.layout(q, 5).marcadores:
        px, py = L.para_pagina(x, y)
        assert 5 <= px - meio and px + meio <= 205
        assert 40 <= py - meio and py + meio <= 280  # abaixo do cabeçalho, acima do rodapé da página


@pytest.mark.parametrize("q", [1, 16, 90])
def test_rodape_entre_grade_e_marcadores(q):
    from hamming.core.marca import RODAPE_FOLHA

    lay = L.layout(q, 5)
    rod = lay.rodape
    assert rod.y + rod.altura <= lay.altura + L.MARCADOR_LADO / 2
    # termina antes do marcador inferior direito, com folga
    assert rod.x + rod.largura <= L.QUADRO_LARGURA - L.MARCADOR_LADO / 2 - 5
    # cabe o texto em 6 pt (~0,55 × 2,1 mm por caractere)
    assert len(RODAPE_FOLHA) * 0.55 * L.RODAPE_TAMANHO_PT * 0.3528 < rod.largura
    assert RODAPE_FOLHA == "Gerado por Hamming © Hugo Leal"
